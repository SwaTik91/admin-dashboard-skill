"""Блок A: robots, боты, sitemap, Алиса AI, IndexNow, llms.txt."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.parse import urljoin, urlsplit

from georu.models import Block, Finding, Page
from georu.robots import Group, Robots, allowed_for_bot, parse_robots
from georu.score import make_check
from georu.sitemap import SitemapEntry

YANDEX_ROBOTS = "https://yandex.ru/support/webmaster/ru/robot-workings/check-yandex-robots.md"
ROBOTS_HELP = "https://yandex.ru/support/webmaster/ru/controlling-robot/robots-txt.md"
ALICE_HELP = "https://yandex.ru/support/webmaster/ru/adding-site/indexing-prohibition.md#alice"


def _disallows(group: Group | None) -> list[str]:
    if group is None:
        return []
    return group.disallows()


def analyze_a2(robots: Robots, bots: list[dict[str, Any]]) -> tuple[float, list[Finding]]:
    findings: list[Finding] = []
    star = robots.group_for("*")
    yandex = robots.group_for("Yandex")
    star_paths = _disallows(star)
    if yandex is not None and star is not None:
        missing = [path for path in star_paths if path not in _disallows(yandex)]
        if missing:
            findings.append(
                Finding(
                    code="A2-YANDEX-GROUP-SHADOWS-STAR",
                    block="A",
                    check="A2",
                    title="Группа Yandex не повторяет Disallow из группы *",
                    detail="Не перенесены пути: %s." % ", ".join(missing),
                    why="Если есть группа Yandex, правила * для роботов Яндекса не применяются.",
                    source="https://yandex.ru/support/webmaster/ru/robot-workings/user-agent.md",
                    effort="S",
                    severity="high",
                )
            )
    for bot in bots:
        if bot.get("fallback") != "yandex_then_star":
            continue
        exact = robots.group_for(bot["name"])
        if exact is None or yandex is None:
            continue
        missing = [path for path in _disallows(yandex) if path not in _disallows(exact)]
        if missing:
            findings.append(
                Finding(
                    code="A2-SPECIFIC-SHADOWS-YANDEX",
                    block="A",
                    check="A2",
                    title="Группа %s не повторяет правила Yandex" % bot["name"],
                    detail="Не перенесены пути: %s." % ", ".join(missing),
                    why="Точная группа робота отменяет и Yandex, и *.",
                    source=YANDEX_ROBOTS,
                    effort="S",
                    severity="high",
                )
            )
            break
    additional = robots.group_for("YandexAdditional") or robots.group_for("YandexAdditionalBot")
    if star_paths and additional is None:
        findings.append(
            Finding(
                code="A2-ADDITIONAL-IGNORES-STAR",
                block="A",
                check="A2",
                title="Закрытые в * разделы не закрыты для YandexAdditional",
                detail="YandexAdditional не читает группу *. Закрыты только в *: %s." % ", ".join(star_paths),
                why="Показ в Алисе AI закрывается отдельной группой YandexAdditional или YandexAdditionalBot.",
                source=YANDEX_ROBOTS,
                effort="S",
                severity="low",
            )
        )
    if yandex is None and star_paths:
        findings.append(
            Finding(
                code="A2-LATENT-RISK",
                block="A",
                check="A2",
                title="Группы Yandex нет: новое правило без копии Disallow откроет закрытые разделы",
                detail="Сейчас закрыто только в *: %s. Это предупреждение, сайт из-за этого не сломан." % ", ".join(star_paths),
                why="Появление группы Yandex отменит *. Закрытые пути нужно скопировать в неё сразу.",
                source="https://yandex.ru/support/webmaster/ru/robot-workings/user-agent.md",
                effort="S",
                severity="info",
            )
        )
    severe = [item.severity for item in findings]
    if "high" in severe or "critical" in severe:
        score = 0.4
    elif "medium" in severe:
        score = 0.7
    elif "low" in severe:
        score = 0.9
    else:
        score = 1.0
    return score, findings


def _sample_paths(entries: list[SitemapEntry], limit: int = 8) -> list[str]:
    paths: list[str] = []
    for entry in entries:
        path = urlsplit(entry.loc).path or "/"
        if path not in paths:
            paths.append(path)
        if len(paths) >= limit:
            break
    if "/" not in paths:
        paths.insert(0, "/")
    return paths


def score_a3(robots: Robots, bots: list[dict[str, Any]], entries: list[SitemapEntry], policy: str) -> tuple[float, str, list[Finding]]:
    private = _disallows(robots.group_for("*"))
    public_paths = _sample_paths(entries)
    scored: list[tuple[float, float]] = []
    notes: list[str] = []
    for bot in bots:
        if not bot.get("in_score", True):
            continue
        purpose = bot.get("purpose")
        if purpose == "user_fetch":
            notes.append("%s: robots.txt может не ограничивать запросы пользователя" % bot["name"])
            continue
        if purpose == "training" and policy == "visible":
            continue
        if purpose == "favicon":
            continue
        importance = float(bot.get("importance") or 1)
        if purpose == "training" and policy == "search_only":
            allowed, _how = allowed_for_bot(robots, bot, "/")
            part = 1.0 if not allowed else 0.0
            scored.append((importance, part))
            continue
        if purpose not in {"search", "answer"}:
            continue
        public_ok = 0
        for path in public_paths:
            allowed, _how = allowed_for_bot(robots, bot, path)
            public_ok += 1 if allowed else 0
        public_score = public_ok / len(public_paths) if public_paths else 1.0
        if private:
            closed = 0
            for path in private:
                allowed, _how = allowed_for_bot(robots, bot, path if path.startswith("/") else "/" + path)
                closed += 0 if allowed else 1
            private_score = closed / len(private)
        else:
            private_score = 1.0
        part = 0.7 * public_score + 0.3 * private_score
        scored.append((importance, part))
    if not scored:
        return 1.0, "нет ботов в расчёте политики %s" % policy, []
    total = sum(weight for weight, _part in scored)
    score = sum(weight * part for weight, part in scored) / total
    summary = "политика %s, соответствие %.0f%%" % (policy, score * 100)
    if notes:
        summary += ". " + " ".join(notes)
    return score, summary, []


def alice_status(robots: Robots, entries: list[SitemapEntry]) -> tuple[str, float]:
    bot = {"name": "YandexAdditional", "fallback": "exact_only"}
    paths = _sample_paths(entries, 20)
    blocked = []
    for path in paths:
        allowed, _how = allowed_for_bot(robots, bot, path)
        if not allowed:
            blocked.append(path)
    if not paths:
        return "allowed", 1.0
    if len(blocked) == len(paths):
        return "blocked_all", 0.0
    if blocked:
        return "partially_blocked", 0.5
    return "allowed", 1.0


def a1_score(status: int, content_type: str, body: bytes, robots: Robots) -> tuple[float, list[Finding]]:
    findings: list[Finding] = []
    points = 0.0
    checks = 0
    def add(ok: bool) -> None:
        nonlocal points, checks
        checks += 1
        points += 1 if ok else 0

    add(status == 200)
    add("text/plain" in (content_type or "").lower() or status != 200)
    text = body.decode("utf-8", errors="replace")
    add(True)  # UTF-8: файл читается; кириллица проверяется отдельно
    add(len(body) <= 500 * 1024)
    if len(body) > 500 * 1024:
        findings.append(
            Finding(
                code="GR-A1-SIZE",
                block="A",
                check="A1",
                title="robots.txt больше 500 КБ",
                detail="Размер %s байт. Яндекс считает такой файл недействительным, сайт открытым." % len(body),
                why="Требование к robots.txt: не больше 500 КБ.",
                source=ROBOTS_HELP,
                effort="M",
                severity="high",
            )
        )
    add(not robots.has_cyrillic)
    if robots.has_cyrillic:
        findings.append(
            Finding(
                code="GR-A1-CYR",
                block="A",
                check="A1",
                title="В robots.txt есть кириллица",
                detail="Яндекс запрещает литеральную кириллицу в файле. Домены записывайте в Punycode.",
                why="Файл, не прошедший требования, не ограничивает обход.",
                source=ROBOTS_HELP,
                effort="S",
                severity="medium",
            )
        )
    add(not robots.errors)
    add(bool(robots.sitemaps))
    if status != 200:
        findings.append(
            Finding(
                code="GR-A1-STATUS",
                block="A",
                check="A1",
                title="robots.txt не отдаётся с кодом 200",
                detail="Код ответа %s. Для Яндекса сайт в этом случае считается открытым." % status,
                why="Файл должен отвечать 200 или редиректом на файл с 200.",
                source=ROBOTS_HELP,
                effort="S",
                severity="high",
            )
        )
    score = points / checks if checks else 0.0
    return score, findings


def build_access_block(
    *,
    robots_status: int,
    robots_type: str,
    robots_body: bytes,
    robots: Robots,
    bots: list[dict[str, Any]],
    entries: list[SitemapEntry],
    weights: dict[str, Any],
    policy: str,
    llms_status: int | None,
    indexnow: "IndexNowAssessment",
    sitemap_notes: list[str],
    orphan_count: int,
    missing_inbound: int,
) -> Block:
    check_w = weights["checks"]["A"]
    a1, a1_findings = a1_score(robots_status, robots_type, robots_body, robots)
    a2, a2_findings = analyze_a2(robots, bots)
    a3, a3_summary, a3_findings = score_a3(robots, bots, entries, policy)
    a4 = 1.0
    a4_findings: list[Finding] = []
    if not entries:
        a4 = 0.0
        a4_findings.append(
            Finding(
                code="GR-A4-MISSING",
                block="A",
                check="A4",
                title="Sitemap не найден или пуст",
                detail="Нет URL в sitemap.",
                why="Без sitemap обход и покрытие хуже.",
                source="https://www.sitemaps.org/protocol.html",
                effort="M",
                severity="medium",
            )
        )
    else:
        missing_lastmod = sum(1 for entry in entries if not entry.lastmod)
        if missing_lastmod:
            a4 -= 0.25
        if sitemap_notes:
            a4 -= 0.25
            a4_findings.append(
                Finding(
                    code="GR-A4-PROTOCOL",
                    block="A",
                    check="A4",
                    title="Sitemap расходится с протоколом или списком страниц",
                    detail="; ".join(sitemap_notes[:8]),
                    why="Протокол sitemap ограничивает размер файла и просит lastmod.",
                    source="https://www.sitemaps.org/protocol.html",
                    effort="M",
                )
            )
        if orphan_count or missing_inbound:
            a4 -= 0.15
    a4 = max(0.0, a4)
    state, a5_score = alice_status(robots, entries)
    a5_findings = []
    if state != "allowed":
        a5_findings.append(
            Finding(
                code="GR-A5-ALICE",
                block="A",
                check="A5",
                title="Показ в Алисе AI ограничен robots.txt",
                detail="Статус: %s. Изменение вступает в силу за 2–14 дней и касается уже проиндексированных страниц." % state,
                why="YandexAdditional закрывает показ в ответах Алисы AI.",
                source=ALICE_HELP,
                effort="S",
            )
        )
    a6 = indexnow.score
    a6_findings = list(indexnow.findings)
    a7 = 1.0 if llms_status == 200 else 0.0
    a7_findings = []
    if llms_status != 200:
        a7_findings.append(
            Finding(
                code="A7",
                block="A",
                check="A7",
                title="Нет файла llms.txt",
                detail="Запрос /llms.txt вернул %s. Это необязательный файл. Google пишет, что он не нужен, данных об учёте его Яндексом нет."
                % (llms_status if llms_status is not None else "нет ответа"),
                why="Файл помогает части агентов найти карту сайта. На поиск Яндекса он не заявлен как сигнал.",
                source="https://developers.google.com/search/docs/fundamentals/ai-optimization-guide",
                effort="S",
                severity="low",
                fix="fixes/llms.txt",
            )
        )
    a8 = make_check(
        "A8",
        float(check_w["A8"]),
        None,
        "Проверка WAF по User-Agent выключена. Включите allow_ua_probe только для своего сайта.",
        status="unverified",
    )
    checks = [
        make_check("A1", float(check_w["A1"]), a1, "формат robots.txt", a1_findings),
        make_check("A2", float(check_w["A2"]), a2, "группы Яндекса", a2_findings),
        make_check("A3", float(check_w["A3"]), a3, a3_summary, a3_findings),
        make_check("A4", float(check_w["A4"]), a4, "sitemap: %s URL" % len(entries), a4_findings),
        make_check("A5", float(check_w["A5"]), a5_score, "Алиса AI: %s" % state, a5_findings),
        make_check("A6", float(check_w["A6"]), a6, indexnow.summary, a6_findings, status=indexnow.status),
        make_check("A7", float(check_w["A7"]), a7, "llms.txt", a7_findings),
        a8,
    ]
    return Block("A", "Доступ ботов и политика индексации", float(weights["blocks"]["A"]), checks)


INDEXNOW_HELP = "https://yandex.ru/support/webmaster/ru/indexing-options/index-now.md"
_KEY = re.compile(r"^[A-Za-z0-9]{32,128}$")
_ABS_FILE = re.compile(r"https?://[^\s\"'<>]+/[A-Za-z0-9]{32,128}\.txt", re.IGNORECASE)
_REL_FILE = re.compile(r"(?<![:\w])/[A-Za-z0-9]{32,128}\.txt", re.IGNORECASE)
_KEY_LOCATION = re.compile(r"keyLocation=([^\s&\"'<>]+)", re.IGNORECASE)
_META = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
_META_CONTENT = re.compile(r"\bcontent\s*=\s*[\"']([^\"']+)[\"']", re.IGNORECASE)
_TOKEN = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]{32,128}(?![A-Za-z0-9])")
_MAX_PROBES = 5


@dataclass
class IndexNowAssessment:
    score: float | None
    summary: str
    findings: list[Finding] = field(default_factory=list)
    status: str | None = None


def assess_indexnow(
    origin: str,
    *,
    robots_text: str = "",
    llms_text: str = "",
    pages: list[Page] | None = None,
    cli_key: str = "",
    fetch: Callable[[str], Any] | None = None,
) -> IndexNowAssessment:
    """Ключ IndexNow — файл /<ключ>.txt в корне. Без ключа проверка не штрафует."""
    probes = _indexnow_probes(origin, robots_text, llms_text, pages or [], cli_key)
    if not probes or fetch is None:
        return _indexnow_unknown()
    verified = False
    rejected = False
    for url, expected in probes:
        result = fetch(url)
        if getattr(result, "error", None):
            continue
        if _indexnow_file_ok(result, expected):
            verified = True
            break
        rejected = True
    if verified:
        return IndexNowAssessment(1.0, "IndexNow: файл ключа подтверждён")
    if rejected:
        return IndexNowAssessment(
            0.0,
            "IndexNow: файл ключа не подтверждён",
            [
                Finding(
                    code="GR-A6-INDEXNOW",
                    block="A",
                    check="A6",
                    title="Ключ IndexNow не подтверждён",
                    detail="Ключ найден, но файл в корне не ответил 200 text/plain с тем же ключом. Скилл ничего не отправляет в IndexNow.",
                    why="IndexNow сообщает об изменившихся URL, но не гарантирует индексацию.",
                    source=INDEXNOW_HELP,
                    effort="S",
                    severity="low",
                )
            ],
        )
    return _indexnow_unknown()


def _indexnow_unknown() -> IndexNowAssessment:
    return IndexNowAssessment(
        None,
        "IndexNow: не удалось проверить автоматически",
        [
            Finding(
                code="GR-A6-INDEXNOW",
                block="A",
                check="A6",
                title="IndexNow не удалось проверить автоматически",
                detail="не удалось проверить автоматически. Ключ не найден в robots.txt, llms.txt, meta или подсказках. Можно передать --indexnow-key. Скилл ничего не отправляет в IndexNow.",
                why="Без ключа корень не перебирается. Отсутствие слова indexnow в HTML само по себе не штраф.",
                source=INDEXNOW_HELP,
                effort="S",
                severity="info",
            )
        ],
        status="unverified",
    )


def _indexnow_probes(
    origin: str,
    robots_text: str,
    llms_text: str,
    pages: list[Page],
    cli_key: str,
) -> list[tuple[str, str | None]]:
    texts = [robots_text or "", llms_text or ""]
    texts.extend(page.html or "" for page in pages)
    found: list[tuple[str, str | None]] = []
    key = (cli_key or "").strip()
    if _KEY.match(key):
        found.append((_key_url(origin, key), key))
    for text in texts:
        found.extend(_hints_from_text(origin, text))
    unique: list[tuple[str, str | None]] = []
    seen: set[str] = set()
    for url, expected in found:
        if not url or not _same_site(origin, url) or url in seen:
            continue
        seen.add(url)
        unique.append((url, expected))
        if len(unique) >= _MAX_PROBES:
            break
    return unique


def _hints_from_text(origin: str, text: str) -> list[tuple[str, str | None]]:
    hints: list[tuple[str, str | None]] = []
    if not text:
        return hints
    for raw in _ABS_FILE.findall(text):
        hints.append((raw, _key_from_url(raw)))
    for raw in _REL_FILE.findall(text):
        url = urljoin(_root(origin), raw)
        hints.append((url, _key_from_url(url)))
    for raw in _KEY_LOCATION.findall(text):
        url = urljoin(_root(origin), raw)
        hints.append((url, _key_from_url(url)))
    for line in text.splitlines():
        if "indexnow" not in line.casefold():
            continue
        for token in _TOKEN.findall(line):
            if _KEY.match(token):
                hints.append((_key_url(origin, token), token))
    for tag in _META.findall(text):
        if "indexnow" not in tag.casefold():
            continue
        content = _META_CONTENT.search(tag)
        if not content:
            continue
        value = content.group(1).strip()
        if _KEY.match(value):
            hints.append((_key_url(origin, value), value))
        elif value.startswith(("http://", "https://", "/")):
            url = urljoin(_root(origin), value)
            hints.append((url, _key_from_url(url)))
    return hints


def _indexnow_file_ok(result: Any, expected: str | None) -> bool:
    if int(getattr(result, "status", 0) or 0) != 200:
        return False
    headers = {str(key).lower(): str(value) for key, value in (getattr(result, "headers", {}) or {}).items()}
    if "text/plain" not in headers.get("content-type", "").lower():
        return False
    body = (getattr(result, "body", b"") or b"").decode("utf-8", errors="replace").lstrip("\ufeff").strip()
    line = body.splitlines()[0].strip() if body else ""
    if expected:
        return line == expected
    return bool(_KEY.match(line))


def _root(origin: str) -> str:
    parts = urlsplit(origin)
    return "%s://%s/" % (parts.scheme or "https", parts.netloc)


def _key_url(origin: str, key: str) -> str:
    return urljoin(_root(origin), key + ".txt")


def _key_from_url(url: str) -> str | None:
    name = urlsplit(url).path.rsplit("/", 1)[-1]
    if name.lower().endswith(".txt"):
        stem = name[:-4]
        if _KEY.match(stem):
            return stem
    return None


def _same_site(origin: str, url: str) -> bool:
    origin_host = (urlsplit(origin).hostname or "").lower().removeprefix("www.")
    host = (urlsplit(url).hostname or "").lower().removeprefix("www.")
    return bool(origin_host) and origin_host == host
