"""Блоки F и G: площадки и коллизия имени.

Скрипт не ходит в поисковые системы. Wikidata и MediaWiki — единственные
внешние справочники, и только если сеть разрешена.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any
from urllib.parse import quote, urlsplit

from georu.models import Block, Finding, Page
from georu.net import FetchResult, fetch
from georu.score import make_check

BOT_SUFFIX = re.compile(r"(?:^|[_\-])bot$", re.IGNORECASE)
TRANSLIT = {
    "a": "а",
    "b": "б",
    "c": "к",
    "d": "д",
    "e": "е",
    "f": "ф",
    "g": "г",
    "h": "х",
    "i": "и",
    "j": "дж",
    "k": "к",
    "l": "л",
    "m": "м",
    "n": "н",
    "o": "о",
    "p": "п",
    "q": "к",
    "r": "р",
    "s": "с",
    "t": "т",
    "u": "у",
    "v": "в",
    "w": "в",
    "x": "кс",
    "y": "й",
    "z": "з",
}
COMPANY_QIDS = {"Q4830453", "Q43229", "Q783794", "Q891723", "Q6881511", "Q1616075"}


def detect_brand_names(pages: list[Page], configured: list[str]) -> list[str]:
    names = [name.strip() for name in configured if name and name.strip()]
    suffixes: Counter[str] = Counter()
    for page in pages:
        for sep in (" — ", " – ", " | ", " - "):
            if sep in page.title:
                tail = page.title.split(sep)[-1].strip()
                if 2 <= len(tail) <= 48:
                    suffixes[tail] += 1
    if suffixes:
        brand, count = suffixes.most_common(1)[0]
        if count >= 2:
            names.append(brand)
    for page in pages:
        if page.page_class == "home" and page.h1:
            names.append(page.h1.strip())
        if page.og.get("site_name"):
            names.append(page.og["site_name"].strip())
    unique: list[str] = []
    for name in names:
        if name and name not in unique:
            unique.append(name)
    return unique


def name_variants(names: list[str]) -> list[str]:
    variants: list[str] = []
    for name in names:
        variants.extend([name, name.replace(" ", ""), name.replace(" ", "-"), name.replace("-", " ")])
        folded = name.casefold()
        if folded.endswith(" ai"):
            variants.append(name[:-3] + "AI")
            variants.append(name[:-3].strip() + " AI")
        translit = []
        for char in name.casefold():
            translit.append(TRANSLIT.get(char, char))
        cyr = "".join(translit).replace("аи", "ай")
        if re.search(r"[а-я]", cyr):
            variants.append(cyr)
    unique: list[str] = []
    for item in variants:
        cleaned = re.sub(r"\s+", " ", item).strip()
        if cleaned and cleaned not in unique:
            unique.append(cleaned)
    return unique[:8]


def norm_name(value: str) -> str:
    return re.sub(r"[^a-zа-я0-9]+", "", value.casefold().replace("ё", "е"))


def names_close(left: str, right: str) -> bool:
    a = norm_name(left)
    b = norm_name(right)
    if not a or not b:
        return False
    if a == b:
        return True
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    if shorter in longer and len(shorter) / len(longer) >= 0.75:
        return True
    return False


def classify_link(href: str, text: str) -> str:
    """channel, bot или ignore."""
    if not href or href.startswith("#") or href.startswith("javascript:"):
        return "ignore"
    path = urlsplit(href).path.rstrip("/").split("/")[-1]
    if BOT_SUFFIX.search(path) or path.casefold().endswith("bot"):
        return "bot"
    if "бот" in text.casefold() and "канал" not in text.casefold():
        return "bot"
    return "channel"


def platform_of(href: str, platforms: list[dict[str, Any]]) -> str | None:
    host = (urlsplit(href).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    for platform in platforms:
        for domain in platform.get("domains") or []:
            if host == domain or host.endswith("." + domain):
                return platform["id"]
    return None


def onsite_profiles(pages: list[Page], platforms: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for page in pages:
        for link in page.links:
            kind = classify_link(link.href, link.text)
            if kind == "ignore":
                continue
            platform = platform_of(link.href, platforms)
            if not platform:
                continue
            slot = found.setdefault(platform, {"urls": [], "bots": [], "level": "L0"})
            if kind == "bot":
                if link.href not in slot["bots"]:
                    slot["bots"].append(link.href)
            elif link.href not in slot["urls"]:
                slot["urls"].append(link.href)
                slot["level"] = "L0"
    return found


def f_scores(profiles: dict[str, dict[str, Any]], platforms: list[dict[str, Any]], site_type: str, evidence_profiles: list[dict[str, Any]]) -> tuple[float | None, float | None, str]:
    relevant = []
    for platform in platforms:
        relevance = (platform.get("relevance_by_site_type") or {}).get(site_type, platform.get("relevance", 0))
        if relevance:
            relevant.append(platform["id"])
    if not relevant:
        return None, None, "для типа сайта нет релевантных площадок"
    levels = {"L0": 0.25, "L1": 0.5, "L2": 0.75, "L3": 1.0}
    values = []
    verified = 0
    for platform_id in relevant:
        slot = profiles.get(platform_id)
        evidence = [item for item in evidence_profiles if item.get("platform") == platform_id]
        if evidence:
            level = evidence[0].get("level") or "L1"
            values.append(levels.get(level, 0.5))
            verified += 1
        elif slot and slot.get("urls"):
            values.append(0.25)
            verified += 1
        elif slot and slot.get("bots") and not slot.get("urls"):
            values.append(0.0)
            verified += 1
        # иначе площадка unverified и в среднее не входит
    if not values:
        return None, 0.0, "профили по сайту не подтверждены"
    return sum(values) / len(values), verified / len(relevant), "проверено площадок: %s из %s" % (verified, len(relevant))


def collision_from_entities(names: list[str], entities: list[dict[str, Any]], owner_hosts: set[str]) -> str:
    strong = False
    weak = False
    for entity in entities:
        label = str(entity.get("label") or "")
        if not any(names_close(label, name) for name in names):
            continue
        website = str(entity.get("website") or "")
        host = (urlsplit(website).hostname or "").lower()
        owns_site = host in owner_hosts or (host.startswith("www.") and host[4:] in owner_hosts)
        company = bool(entity.get("company"))
        ticker = bool(entity.get("ticker"))
        if not company and not ticker:
            continue
        if ticker or (website and not owns_site):
            strong = True
        else:
            weak = True
    if strong:
        return "strong"
    if weak:
        return "weak"
    return "none"


def serp_collision(results: list[dict[str, str]], owner_hosts: set[str]) -> str | None:
    if not results:
        return None
    top = results[:10]
    def host(url: str) -> str:
        return (urlsplit(url).hostname or "").lower().removeprefix("www.")

    owners = [item for item in top if host(item.get("url", "")) in owner_hosts]
    others = [item for item in top[:3] if host(item.get("url", "")) not in owner_hosts and host(item.get("url", ""))]
    if others and not owners:
        return "strong"
    if others:
        return "weak"
    return "none"


def g2_score(pages: list[Page], names: list[str], descriptor: str) -> float:
    home = next((page for page in pages if page.page_class == "home"), pages[0] if pages else None)
    qualifier = 0.0
    if home is not None:
        fields = [home.title, home.h1, home.og.get("site_name", "")]
        hits = 0
        for field in fields:
            if not field:
                continue
            extra = field
            for name in names:
                extra = re.sub(re.escape(name), "", extra, flags=re.IGNORECASE)
            extra = extra.strip(" —|-–")
            if descriptor and descriptor.casefold() in field.casefold():
                hits += 1
            elif len(extra) >= 8:
                hits += 1
        qualifier = hits / 3
    has_disambiguation = False
    for page in pages:
        raw = json.dumps(page.jsonld, ensure_ascii=False)
        if "disambiguatingDescription" in raw or "alternateName" in raw:
            has_disambiguation = True
    about = any("о проекте" in (page.title + page.h1).casefold() or "about" in page.final_url.lower() for page in pages)
    same = any("sameAs" in json.dumps(page.jsonld, ensure_ascii=False) for page in pages)
    return 0.30 * qualifier + 0.25 * (1 if has_disambiguation else 0) + 0.25 * (1 if about else 0) + 0.20 * (1 if same else 0)


def build_brand_blocks(
    pages: list[Page],
    platforms: list[dict[str, Any]],
    weights: dict[str, Any],
    site_type: str,
    names: list[str],
    descriptor: str,
    entities: list[dict[str, Any]] | None,
    evidence: dict[str, Any],
    owner_hosts: set[str],
) -> tuple[Block, Block]:
    profiles = onsite_profiles(pages, platforms)
    bots = [url for slot in profiles.values() for url in slot.get("bots", [])]
    f1, f1_conf, f1_summary = f_scores(profiles, platforms, site_type, evidence.get("profiles") or [])
    mentions = evidence.get("mentions") or []
    domains = set()
    for item in mentions:
        host = (urlsplit(str(item.get("url") or "")).hostname or "").lower()
        if host:
            domains.add(host.removeprefix("www."))
    if not mentions:
        f3 = None
    elif len(domains) == 0:
        f3 = 0.0
    elif len(domains) <= 2:
        f3 = 0.4
    elif len(domains) <= 5:
        f3 = 0.7
    else:
        f3 = 1.0
    if entities is None:
        f4 = None
    else:
        own = [entity for entity in entities if any(names_close(str(entity.get("label") or ""), name) for name in names)]
        f4 = 1.0 if own else 0.0
    f5_status = "na" if site_type not in {"shop", "local", "company"} else "unverified"
    fw = weights["checks"]["F"]
    f_findings = []
    if bots:
        f_findings.append(
            Finding(
                code="GR-F-BOT",
                block="F",
                check="F1",
                title="Ссылки ведут на ботов поддержки, а не на канал",
                detail="Не засчитываются как присутствие бренда: %s." % ", ".join(bots[:6]),
                why="Бот поддержки — не канал и не сообщество. Канал в Telegram, Дзене или MAX проверяется отдельно.",
                source="https://telegram.org/",
                effort="M",
                severity="low",
            )
        )
    if f1 is None:
        f_findings.append(
            Finding(
                code="GR-F-UNVERIFIED",
                block="F",
                check="F1",
                title="Площадки не удалось подтвердить автоматически",
                detail="Оценка предварительная: большинство площадок не проверялось. Непроверенное не ставится в ноль.",
                why="Капча, вход и JS не обходятся. Агент кладёт находки в evidence/.",
                source="https://github.com/SwaTik91/sharon-skills",
                effort="M",
                severity="info",
            )
        )
    f_checks = [
        make_check("F1", float(fw["F1"]), f1, f1_summary, f_findings, status=None if f1 is not None else "unverified"),
        make_check("F2", float(fw["F2"]), 0.0 if f1 == 0 else (0.5 if f1 else None), "двусторонние связи по подтверждённым профилям", status=None if f1 is not None else "unverified"),
        make_check("F3", float(fw["F3"]), f3, "сторонние упоминания", status=None if f3 is not None else "unverified"),
        make_check("F4", float(fw["F4"]), f4, "Wikidata или справочная запись", status=None if f4 is not None else "unverified"),
        make_check("F5", float(fw["F5"]), None, "репутация для этого типа сайта не считается", status=f5_status),
    ]
    block_f = Block("F", "Присутствие бренда на площадках рунета", float(weights["blocks"]["F"]), f_checks)
    level = "unverified"
    if entities is not None:
        level = collision_from_entities(names, entities, owner_hosts)
    serp = serp_collision(evidence.get("serp") or [], owner_hosts)
    if serp == "strong":
        level = "strong"
    elif serp == "weak" and level == "none":
        level = "weak"
    g1_map = {"none": 1.0, "weak": 0.7, "strong": 0.3}
    g1 = None if level == "unverified" else g1_map[level]
    g2 = g2_score(pages, names, descriptor) if pages else 0.0
    g3 = None
    if evidence.get("serp"):
        owners = 0
        for item in (evidence.get("serp") or [])[:10]:
            host = (urlsplit(str(item.get("url") or "")).hostname or "").lower().removeprefix("www.")
            if host in owner_hosts:
                owners += 1
        g3 = owners / max(1, min(10, len(evidence.get("serp") or [])))
    g_findings = []
    if level == "strong":
        g_findings.append(
            Finding(
                code="GR-G1",
                block="G",
                check="G1",
                title="Сильная коллизия названия с другой сущностью",
                detail="Найдена близкая сущность с собственным сайтом или биржевым тикером. Поисковые системы и ИИ могут перепутать бренды.",
                why="Одинаковое имя без уточнителя смешивает источники в ответах.",
                source="https://www.wikidata.org/wiki/Wikidata:Data_access",
                effort="M",
                fix="fixes/jsonld/home.jsonld.html",
            )
        )
    elif level == "none":
        g_findings.append(
            Finding(
                code="GR-G1-NONE",
                block="G",
                check="G1",
                title="В Wikidata нет близкой организации с тем же именем",
                detail="Это не проверка выдачи. Запросы для агента лежат в brand-queries.md.",
                why="Коллизия может быть видна в поиске и отсутствовать в Wikidata.",
                source="https://www.wikidata.org/wiki/Wikidata:Data_access",
                effort="S",
                severity="info",
            )
        )
    gw = weights["checks"]["G"]
    g_checks = [
        make_check("G1", float(gw["G1"]), g1, "уровень коллизии: %s" % level, g_findings, status=None if g1 is not None else "unverified"),
        make_check("G2", float(gw["G2"]), g2, "меры разведения на сайте"),
        make_check("G3", float(gw["G3"]), g3, "доля своих доменов в топ-10", status=None if g3 is not None else "unverified"),
    ]
    block_g = Block("G", "Коллизия имени и однозначность сущности", float(weights["blocks"]["G"]), g_checks)
    return block_f, block_g


def fetch_wikidata(names: list[str], allowlist: set[str], user_agent: str) -> list[dict[str, Any]]:
    entities: list[dict[str, Any]] = []
    seen: set[str] = set()
    for name in name_variants(names)[:6]:
        url = (
            "https://www.wikidata.org/w/api.php?action=wbsearchentities&format=json&language=ru&uselang=ru&type=item&limit=5&search="
            + quote(name)
        )
        result = fetch(url, host_allowlist=allowlist, user_agent=user_agent)
        if result.error or result.status != 200:
            continue
        try:
            payload = json.loads(result.body.decode("utf-8", errors="replace"))
        except json.JSONDecodeError:
            continue
        for item in payload.get("search") or []:
            qid = item.get("id")
            if not qid or qid in seen:
                continue
            seen.add(qid)
            entities.append(
                {
                    "id": qid,
                    "label": item.get("label") or "",
                    "description": item.get("description") or "",
                    "company": _looks_company(item.get("description") or ""),
                    "ticker": _ticker(item.get("description") or ""),
                    "website": "",
                }
            )
    # Уточняем тип и сайт у двух ближайших, чтобы не путать аэропорт с компанией.
    for entity in entities[:4]:
        if not any(names_close(entity["label"], name) for name in names):
            continue
        detail = fetch(
            "https://www.wikidata.org/wiki/Special:EntityData/%s.json" % entity["id"],
            host_allowlist=allowlist,
            user_agent=user_agent,
        )
        if detail.error or detail.status != 200:
            continue
        parsed = _entity_details(detail, entity["id"])
        entity.update(parsed)
    return entities


def _looks_company(description: str) -> bool:
    text = description.casefold()
    keys = ("compan", "business", "enterprise", "компан", "организац", "стартап", "бренд")
    return any(key in text for key in keys)


def _ticker(description: str) -> str:
    match = re.search(r"\b[A-Z]{2,5}\b", description)
    if "NASDAQ" in description.upper() or "тикер" in description.casefold():
        return match.group(0) if match else "ticker"
    return ""


def _entity_details(result: FetchResult, qid: str) -> dict[str, Any]:
    try:
        payload = json.loads(result.body.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return {}
    entity = (payload.get("entities") or {}).get(qid) or {}
    claims = entity.get("claims") or {}
    company = False
    for claim in claims.get("P31") or []:
        value = (((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value") or {}).get("id")
        if value in COMPANY_QIDS:
            company = True
    website = ""
    for claim in claims.get("P856") or []:
        website = ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value") or ""
        if website:
            break
    ticker = ""
    for claim in claims.get("P249") or []:
        ticker = str(((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value") or "")
        if ticker:
            break
    return {"company": company, "website": website, "ticker": ticker}


def brand_queries(names: list[str], descriptor: str) -> str:
    lines = ["# Запросы для агента", "", "Выполните их своими средствами и положите первые 10 результатов в `evidence/brand.json`.", ""]
    for name in names[:4]:
        lines.append("- «%s»" % name)
        if descriptor:
            lines.append("- %s %s" % (name, descriptor))
        lines.append("- %s отзывы" % name)
        lines.append("- %s сайт" % name)
    lines.append("")
    lines.append("Формат результата: `{ \"serp\": [{\"query\": \"...\", \"url\": \"https://...\", \"title\": \"...\", \"quote\": \"...\"}] }`.")
    lines.append("Цитата должна встречаться на странице дословно. Скрипт не открывает поисковые системы сам.")
    return "\n".join(lines) + "\n"
