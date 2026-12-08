"""Полный и короткий аудит. Скрипт читает сайт и пишет отчёт, сайт не меняет."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from georu import USER_AGENT
from georu.access_check import assess_indexnow, build_access_block
from georu.brand import brand_queries, build_brand_blocks, detect_brand_names, fetch_wikidata
from georu.cite import aggregate_cite, classify_page, compile_patterns, schema_types, score_page
from georu.eeat import build_eeat_block
from georu.encoding import decode_bytes
from georu.fixes import remaining_placeholders, write_fixes
from georu.htmlparse import parse_html
from georu.models import Block, Finding, Page
from georu.net import FetchResult, fetch, is_public_ip
from georu.report import render
from georu.robots import parse_robots, path_allowed
from georu.schema_check import breadcrumb_ok, content_match, coverage_score, validate_nodes
from georu.score import attach_points, index_value, make_check, platform_readiness, score_block
from georu.sitemap import SitemapEntry, SitemapFile, expand_entries, parse_sitemap
from georu.tech_check import build_tech_block
from georu.util import host_of, iso, load_yaml, site_hosts, stamp, utc_now, write_json

Transport = Callable[..., FetchResult]
WIKI_HOSTS = {"www.wikidata.org", "wikidata.org", "ru.wikipedia.org", "en.wikipedia.org"}


def load_rules() -> dict[str, Any]:
    domains = load_yaml("authoritative_domains.yaml")
    authoritative = set(domains.get("domains") or [])
    authoritative.update(domains.get("suffixes") or [])
    return {
        "weights": load_yaml("weights.yaml"),
        "bots": load_yaml("bots.yaml")["bots"],
        "patterns_raw": load_yaml("ru_patterns.yaml"),
        "platforms": load_yaml("platforms.yaml")["platforms"],
        "authoritative": authoritative,
        "allowlist": load_yaml("ru_patterns.yaml").get("allowlist") or [],
    }


def run(
    url: str,
    *,
    mode: str = "audit",
    out: Path | None = None,
    rate: float = 1.0,
    offline: bool = False,
    transport: Transport | None = None,
    allow_private: bool = False,
    skip_outbound: bool = False,
    hard_cap: int | None = None,
    budget_minutes: float | None = None,
    policy: str | None = None,
    site_type: str = "guides",
    profile: str = "yandex-first",
    brand_names: list[str] | None = None,
    brand_descriptor: str = "",
    evidence: dict[str, Any] | None = None,
    resume: bool = False,
    indexnow_key: str = "",
) -> Path:
    rules = load_rules()
    weights = rules["weights"]
    started = utc_now()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    if urlsplit(url).path in {"", "/"} and not url.endswith("/"):
        url += "/"
    host = host_of(url)
    directory = out or Path("geo-ru-report") / host / stamp(started)
    directory.mkdir(parents=True, exist_ok=True)
    cache = directory / "cache"
    cache.mkdir(exist_ok=True)
    (cache / ".gitignore").write_text("*\n", encoding="utf-8")
    log_path = directory / "run.log"
    hosts = site_hosts(url)
    policy = policy or "visible"
    cap = hard_cap if hard_cap is not None else int(weights.get("crawl", {}).get("hard_cap_urls", 10000))
    budget = budget_minutes if budget_minutes is not None else float(weights.get("crawl", {}).get("budget_minutes", 30))
    deadline = time.monotonic() + budget * 60
    fetcher = _Fetcher(hosts, rate, allow_private, transport, cache, log_path, offline, resume)

    robots_result = fetcher.get(_join(url, "/robots.txt"))
    robots_body = robots_result.body or b""
    robots_text = decode_bytes(robots_body, robots_result.headers.get("content-type")).get("text") or ""
    robots = parse_robots(robots_text if robots_result.status == 200 else "")
    sitemap_urls = list(robots.sitemaps) or [_join(url, "/sitemap.xml"), _join(url, "/sitemap_index.xml")]
    entries, sitemap_notes = _collect_sitemaps(fetcher, sitemap_urls, hosts)
    if len(entries) > 2000:
        sitemap_notes.append("URL больше 2000: %s" % len(entries))
    entries = entries[:cap]
    selected = _select(entries, url, mode)
    if time.monotonic() > deadline and mode == "audit":
        selected = _select(entries, url, "quick")
        sitemap_notes.append("бюджет времени исчерпан, взята расслоённая выборка")

    pages: list[Page] = []
    skipped: list[dict[str, str]] = []
    star = robots.group_for("*")
    for entry in selected:
        path = urlsplit(entry.loc).path or "/"
        if star is not None and not path_allowed(star, path):
            skipped.append({"url": entry.loc, "reason": "blocked_by_robots"})
            continue
        if time.monotonic() > deadline and pages:
            skipped.append({"url": entry.loc, "reason": "budget"})
            continue
        result = fetcher.get(entry.loc)
        if result.error:
            skipped.append({"url": entry.loc, "reason": result.error})
            continue
        page = parse_html(
            entry.loc,
            result.final_url,
            result.status,
            result.headers,
            result.body,
            result.chain,
            result.error,
            result.elapsed,
            rules["allowlist"],
            result.cert_days_left,
        )
        page.page_class = classify_page(page)
        page.schema_types = schema_types(page)
        pages.append(page)

    missing_probe = _join(url, "/geo-ru-missing-%s" % host.replace(".", "")[:12])
    probe = fetcher.get(missing_probe)
    llms = fetcher.get(_join(url, "/llms.txt"))
    llms_text = decode_bytes(llms.body or b"", llms.headers.get("content-type")).get("text") or ""
    indexnow = assess_indexnow(
        url,
        robots_text=robots_text if robots_result.status == 200 else "",
        llms_text=llms_text if llms.status == 200 else "",
        pages=pages,
        cli_key=indexnow_key,
        fetch=fetcher.get,
    )
    favicon = fetcher.get(_join(url, "/favicon.ico"), method="HEAD")
    favicon_ok = favicon.status == 200

    patterns = compile_patterns(rules["patterns_raw"])
    descriptions: set[str] = set()
    cite_rows = []
    year = started.year
    for page in pages:
        if page.description:
            # уникальность описания считается по уже виденным, поэтому проверяем до добавления
            pass
        row = score_page(page, patterns, year, rules["authoritative"], hosts, weights, descriptions)
        if page.description:
            descriptions.add(page.description.strip())
        page.page_class = row["class"]
        page.cite_score = row["score"]
        page.thin = bool(row.get("thin"))
        cite_rows.append(row)

    cite_value, _cite_conf = aggregate_cite(cite_rows)
    thin_pages = [page for page in pages if page.thin]
    cite_findings = []
    if thin_pages:
        cite_findings.append(
            Finding(
                code="GR-C-THIN",
                block="C",
                check="C",
                title="Тонкие страницы ограничивают цитируемость",
                detail="Страниц короче 200 слов вне хабов: %s. Их балл ограничен 45. Хабы и главная считаются по рубрике хаба и не получают ноль."
                % len(thin_pages),
                why="Короткий текст редко отвечает на вопрос сам по себе. Это не приговор хабам.",
                source="https://yandex.ru/support/webmaster/ru/epos.md",
                effort="L",
                fix="fixes/briefs/",
            )
        )
    cite_score = None if cite_value is None else cite_value / 100.0
    block_c = Block(
        "C",
        "Цитируемость на русском",
        float(weights["blocks"]["C"]),
        [make_check("C", 100, cite_score, "страниц в блоке: %s" % sum(1 for row in cite_rows if row.get("score") is not None), cite_findings)],
    )

    linked = {link.href.rstrip("/") for page in pages for link in page.links if link.region == "main"}
    sitemap_set = {entry.loc.rstrip("/") for entry in entries}
    home_links = {link.href.rstrip("/") for page in pages if page.page_class == "home" for link in page.links}
    orphans = [url for url in home_links if url.startswith("http") and host_of(url) in hosts and url not in sitemap_set]
    missing_inbound = [entry.loc for entry in entries if entry.loc.rstrip("/") not in linked and entry.loc.rstrip("/") != url.rstrip("/")]
    if not any(entry.lastmod for entry in entries) and entries:
        sitemap_notes.append("нет lastmod")
    if orphans:
        sitemap_notes.append("ссылки с главной вне sitemap: %s" % len(orphans))
    if missing_inbound and len(pages) >= len(entries):
        sitemap_notes.append("URL sitemap без входящих ссылок в выборке: %s" % len(missing_inbound[:50]))

    block_a = build_access_block(
        robots_status=robots_result.status,
        robots_type=robots_result.headers.get("content-type", ""),
        robots_body=robots_body,
        robots=robots,
        bots=rules["bots"],
        entries=entries,
        weights=weights,
        policy=policy,
        llms_status=llms.status,
        indexnow=indexnow,
        sitemap_notes=sitemap_notes,
        orphan_count=len(orphans),
        missing_inbound=len(missing_inbound),
    )
    block_b = build_tech_block(pages, weights, favicon_ok)
    if probe.status not in {404, 410} and not probe.error:
        block_b.checks[1].findings.append(
            Finding(
                code="GR-B2-404",
                block="B",
                check="B2",
                title="Несуществующий адрес не отвечает 404",
                detail="Проверочный URL %s ответил %s." % (missing_probe, probe.status or probe.error),
                why="Мягкая 200-страница на несуществующем адресе плодит дубли.",
                source="https://yandex.ru/support/webmaster/ru/yandex-indexing/site-indexing.md",
                effort="S",
            )
        )
    block_e = _schema_block(pages, weights)
    block_d = build_eeat_block(pages, weights, patterns, (evidence or {}).get("eeat") or [], year)
    entities = None
    if not skip_outbound and not offline:
        try:
            entities = fetch_wikidata(detect_brand_names(pages, brand_names or []), WIKI_HOSTS, USER_AGENT)
        except Exception:
            entities = None
    names = detect_brand_names(pages, brand_names or [])
    block_f, block_g = build_brand_blocks(
        pages,
        rules["platforms"],
        weights,
        site_type,
        names,
        brand_descriptor,
        entities,
        evidence or {},
        {host.removeprefix("www.") for host in hosts},
    )
    block_h = _empty_h(weights)
    blocks = [block_a, block_b, block_c, block_d, block_e, block_f, block_g, block_h]
    for block in blocks:
        score_block(block)
        attach_points(block)
    covered = len(pages)
    discovered = len(entries) or covered
    coverage = {
        "urls_discovered": discovered,
        "urls_fetched": covered,
        "urls_skipped": len(skipped) + max(0, discovered - len(selected)),
        "skipped": skipped,
        "sampled": mode == "quick" or len(selected) < len(entries),
        "selection": len(selected),
    }
    index = index_value(blocks)
    platforms = platform_readiness(blocks, weights.get("platforms") or {}, str(weights.get("label") or "start"))
    render(
        directory,
        site=url,
        profile=profile,
        policy=policy,
        site_type=site_type,
        mode=mode,
        offline=offline,
        blocks=blocks,
        index=index,
        platforms=platforms,
        pages=pages,
        coverage=coverage,
        started_at=iso(started),
        weights_note=str(weights.get("note") or "стартовые веса"),
    )
    (directory / "brand-queries.md").write_text(brand_queries(names, brand_descriptor), encoding="utf-8", newline="\n")
    if mode == "audit":
        write_fixes(directory / "fixes", pages, robots, robots_text, entries, names, brand_descriptor, url, policy)
        left = remaining_placeholders(directory / "fixes")
        (directory / "fixes" / "placeholders.txt").write_text("\n".join(left) + "\n", encoding="utf-8", newline="\n")
    _write_probes(directory, pages, names)
    write_json(
        directory / "crawl.json",
        {"host": host, "fetched": covered, "skipped": skipped, "public_ip_helper": is_public_ip("8.8.8.8")},
    )
    return directory


def _schema_block(pages: list[Page], weights: dict[str, Any]) -> Block:
    check_w = weights["checks"]["E"]
    coverages = []
    valids = []
    matches = []
    crumbs = []
    findings: list[Finding] = []
    seen: set[str] = set()
    for page in pages:
        if page.status != 200:
            continue
        score, missing = coverage_score(page)
        coverages.append(score)
        if missing and page.page_class in {"home", "guide", "tool", "article", "hub"}:
            code = "GR-E1-" + page.page_class
            if code not in seen:
                seen.add(code)
                findings.append(
                    Finding(
                        code="GR-E1",
                        block="E",
                        check="E1",
                        title="Не хватает ожидаемой разметки",
                        detail="На странице класса %s нет: %s. Пример: %s." % (page.page_class, ", ".join(missing), page.final_url),
                        why="Тип разметки помогает разобрать страницу. HowTo для гайда не считается устаревшим.",
                        source="https://yandex.ru/support/webmaster/ru/supported-schemas/navigation-links.md",
                        effort="M",
                        fix="fixes/jsonld/home.jsonld.html" if page.page_class == "home" else "fixes/jsonld/",
                        evidence=[{"url": page.final_url}],
                    )
                )
        valid, _problems, valid_findings = validate_nodes(page)
        valids.append(valid)
        for item in valid_findings:
            if item.code not in seen:
                seen.add(item.code)
                findings.append(item)
        matched, match_findings = content_match(page)
        matches.append(matched)
        for item in match_findings:
            if item.code not in seen:
                seen.add(item.code)
                findings.append(item)
        crumb, _problems = breadcrumb_ok(page)
        if page.page_class != "legal":
            crumbs.append(crumb)
    home = next((page for page in pages if page.page_class == "home"), None)
    home_types = set(home.schema_types if home else [])
    e4 = 0.0
    if "Organization" in home_types:
        e4 += 0.35
    if "WebSite" in home_types:
        e4 += 0.25
    author_brand = any(item.code == "GR-E4-AUTHOR" for item in [])  # заполнится из D, здесь смотрим разметку
    brand_author = False
    for page in pages:
        for blob in page.jsonld:
            if "Person" in str(blob) and home and home.h1 and home.h1 in str(blob):
                brand_author = True
    if not brand_author:
        e4 += 0.4
    else:
        findings.append(
            Finding(
                code="GR-E4",
                block="E",
                check="E4",
                title="Автор оформлен как бренд",
                detail="В Article или HowTo автор — название сайта, а не человек со страницей.",
                why="Связка Organization и Person должна разделять бренд и автора.",
                source="https://yandex.ru/support/webmaster/ru/epos.md",
                effort="M",
                fix="fixes/jsonld/article-author.jsonld.html",
            )
        )
    if home and "Organization" not in home_types:
        findings.append(
            Finding(
                code="GR-E1-HOME",
                block="E",
                check="E1",
                title="На главной нет Organization и WebSite",
                detail="В JSON-LD главной не найдены связанные Organization и WebSite с @id.",
                why="Без этой связки сущность сайта хуже различается среди тёзок.",
                source="https://schema.org/Organization",
                effort="S",
                fix="fixes/jsonld/home.jsonld.html",
                evidence=[{"url": home.final_url}],
            )
        )
    e5_findings = []
    if crumbs and sum(crumbs) / len(crumbs) < 0.5:
        e5_findings.append(
            Finding(
                code="GR-E5",
                block="E",
                check="E5",
                title="Нет корректных хлебных крошек BreadcrumbList",
                detail="Яндекс ждёт JSON-LD с name, url и числовым position. Домен должен совпадать с доменом страницы.",
                why="Нечисловой position ломает цепочку.",
                source="https://yandex.ru/support/webmaster/ru/supported-schemas/navigation-links.md",
                effort="S",
                fix="fixes/jsonld/breadcrumb.section.jsonld.html",
            )
        )
    def avg(values: list[float]) -> float:
        return sum(values) / len(values) if values else 0.0

    e1_findings = [item for item in findings if item.check == "E1"]
    e2_findings = [item for item in findings if item.check == "E2"]
    e3_findings = [item for item in findings if item.check == "E3"]
    e4_findings = [item for item in findings if item.check == "E4"]
    checks = [
        make_check("E1", float(check_w["E1"]), avg(coverages), "покрытие типами", e1_findings),
        make_check("E2", float(check_w["E2"]), avg(valids) if valids else 1.0, "корректность JSON-LD", e2_findings),
        make_check("E3", float(check_w["E3"]), avg(matches) if matches else 1.0, "совпадение с видимым текстом", e3_findings),
        make_check("E4", float(check_w["E4"]), e4, "сущности главной и автор", e4_findings),
        make_check("E5", float(check_w["E5"]), avg(crumbs) if crumbs else 0.0, "хлебные крошки", e5_findings),
    ]
    return Block("E", "Разметка schema.org", float(weights["blocks"]["E"]), checks)


def _empty_h(weights: dict[str, Any]) -> Block:
    check_w = weights["checks"]["H"]
    note = "Нет выгрузки Вебмастера и Вордстата. Блок не входит в индекс."
    checks = [
        make_check(key, float(check_w[key]), None, note, status="unverified")
        for key in ("H1", "H2", "H3", "H4")
    ]
    return Block("H", "Сигналы Вебмастера и Вордстата", float(weights["blocks"]["H"]), checks)


def _write_probes(directory: Path, pages: list[Page], names: list[str]) -> None:
    import csv

    queries: list[str] = []
    for page in pages:
        for node in page.nodes:
            if node.type == "h" and "?" in node.text and node.text not in queries:
                queries.append(node.text.strip())
        if len(queries) >= 12:
            break
    for name in names[:2]:
        queries.append(name)
    queries = queries[:24]
    path = directory / "probes.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["query", "intent", "platform", "ai_answer_shown", "site_cited", "organic_position", "notes"])
        for query in queries:
            intent = "question" if "?" in query else "brand"
            for platform in ("yandex", "google", "chatgpt", "perplexity"):
                writer.writerow([query, intent, platform, "", "", "", ""])


def _select(entries: list[SitemapEntry], home: str, mode: str) -> list[SitemapEntry]:
    if not entries:
        return [SitemapEntry(home)]
    if mode != "quick":
        have = {entry.loc.rstrip("/") for entry in entries}
        if home.rstrip("/") not in have:
            return [SitemapEntry(home)] + entries
        return entries
    buckets: dict[str, list[SitemapEntry]] = {}
    for entry in entries:
        parts = [part for part in urlsplit(entry.loc).path.split("/") if part]
        key = parts[0] if parts else "home"
        buckets.setdefault(key, []).append(entry)
    chosen: list[SitemapEntry] = []
    seen: set[str] = set()
    while len(chosen) < 8:
        moved = False
        for key in sorted(buckets):
            if not buckets[key]:
                continue
            item = buckets[key].pop(0)
            if item.loc not in seen:
                chosen.append(item)
                seen.add(item.loc)
                moved = True
            if len(chosen) >= 8:
                break
        if not moved:
            break
    if home.rstrip("/") not in {item.loc.rstrip("/") for item in chosen}:
        chosen.insert(0, SitemapEntry(home))
    return chosen[:8]


def _collect_sitemaps(fetcher: "_Fetcher", urls: list[str], hosts: set[str]) -> tuple[list[SitemapEntry], list[str]]:
    notes: list[str] = []
    files: list[SitemapFile] = []
    seen: set[str] = set()

    def loader(target: str) -> SitemapFile:
        if host_of(target) not in hosts and host_of(target) not in {item.removeprefix("www.") for item in hosts}:
            file = SitemapFile(target, "urlset")
            file.errors.append("off_host")
            return file
        result = fetcher.get(target)
        if result.error or result.status != 200:
            file = SitemapFile(target, "urlset")
            file.errors.append(result.error or "status %s" % result.status)
            return file
        return parse_sitemap(result.body, target)

    for url in urls:
        if url in seen:
            continue
        seen.add(url)
        parsed = loader(url)
        if parsed.errors and not parsed.entries and not parsed.children:
            notes.extend(parsed.errors)
            continue
        files.append(parsed)
        if parsed.entries or parsed.children:
            break
    entries, extra = expand_entries(files, loader)
    notes.extend(extra)
    unique: list[SitemapEntry] = []
    seen_loc: set[str] = set()
    for entry in entries:
        if entry.loc in seen_loc:
            continue
        seen_loc.add(entry.loc)
        unique.append(entry)
    return unique, notes


def _join(base: str, path: str) -> str:
    parts = urlsplit(base)
    return "%s://%s%s" % (parts.scheme, parts.netloc, path)


class _Fetcher:
    def __init__(self, hosts, rate, allow_private, transport, cache: Path, log_path: Path, offline: bool, resume: bool):
        self.hosts = {host.lower() for host in hosts}
        self.rate = rate
        self.allow_private = allow_private
        self.transport = transport
        self.cache = cache
        self.log_path = log_path
        self.offline = offline
        self.resume = resume
        self._last = 0.0

    def get(self, url: str, method: str = "GET") -> FetchResult:
        key = _cache_key(url, method)
        meta_path = self.cache / (key + ".json")
        body_path = self.cache / (key + ".body")
        if self.resume and meta_path.exists() and body_path.exists():
            import json

            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            return FetchResult(
                url,
                meta.get("final_url", url),
                int(meta.get("status") or 0),
                meta.get("headers") or {},
                body_path.read_bytes(),
                float(meta.get("elapsed") or 0),
                meta.get("chain") or [],
                meta.get("error"),
                meta.get("cert_days_left"),
            )
        if self.offline:
            return FetchResult(url, url, 0, {}, b"", 0.0, [], "offline_miss")
        if self.rate > 0 and self._last:
            delay = (1.0 / self.rate) - (time.monotonic() - self._last)
            if delay > 0:
                time.sleep(delay)
        self._last = time.monotonic()
        if self.transport:
            result = self.transport(url, method=method)
        else:
            result = fetch(url, method=method, allow_private=self.allow_private, host_allowlist=self.hosts, user_agent=USER_AGENT)
        meta = {
            "final_url": result.final_url,
            "status": result.status,
            "headers": result.headers,
            "elapsed": result.elapsed,
            "chain": result.chain,
            "error": result.error,
            "cert_days_left": result.cert_days_left,
        }
        write_json(meta_path, meta)
        body_path.write_bytes(result.body or b"")
        with self.log_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(
                "%s %s %s %s %.0fms %s\n"
                % (iso(), method, result.status or result.error, url, (result.elapsed or 0) * 1000, len(result.body or b""))
            )
        return result


def _cache_key(url: str, method: str) -> str:
    import hashlib

    return hashlib.sha256(("%s %s" % (method, url)).encode("utf-8")).hexdigest()[:24]
