"""Блок D: автоматическая часть ЭПОС. Суждение агента принимается только с цитатой."""

from __future__ import annotations

import re
from typing import Any

from georu.cite import compile_patterns
from georu.models import Block, Finding, Page
from georu.score import make_check
from georu.util import normalize_text, quote_fragment, word_count

INN = re.compile(r"ИНН\D{0,12}(\d{10}|\d{12})")
OGRN = re.compile(r"ОГРН\D{0,8}(\d{13})")
OGRNIP = re.compile(r"ОГРНИП\D{0,8}(\d{15})")
YEAR_IN_TEXT = re.compile(r"\b(20\d{2})\b")
DATE_NO_YEAR = re.compile(r"\b\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\b", re.IGNORECASE)
ABOUT_HINTS = ("об-проекте", "o-proekte", "about", "o-nas", "о проекте")
AUTHOR_HINTS = ("/author", "/avtor", "/authors", "об авторе")


def _shingles(text: str, size: int = 5) -> set[tuple[str, ...]]:
    tokens = [token.casefold() for token in re.findall(r"[а-яёa-z0-9]+", text.lower())]
    if len(tokens) < size:
        return set()
    return {tuple(tokens[index : index + size]) for index in range(len(tokens) - size + 1)}


def verify_quotes(page_by_url: dict[str, Page], evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Цитата должна дословно находиться в кэше. Иначе запись отбрасывается."""
    kept = []
    for item in evidence:
        url = str(item.get("url") or "")
        quote = normalize_text(str(item.get("quote") or ""))
        page = page_by_url.get(url)
        if page is None:
            for key, candidate in page_by_url.items():
                if key.rstrip("/") == url.rstrip("/"):
                    page = candidate
                    break
        if page is None or not quote:
            continue
        haystack = normalize_text(page.text_visible)
        if quote.casefold() in haystack.casefold():
            kept.append(
                {
                    "url": url,
                    "quote": quote_fragment(quote),
                    "verdict": item.get("verdict", "partial"),
                    "untrusted": True,
                }
            )
    return kept


def build_eeat_block(pages: list[Page], weights: dict[str, Any], patterns: dict, evidence: list[dict[str, Any]], year: int) -> Block:
    check_w = weights["checks"]["D"]
    html = [page for page in pages if page.status == 200 and page.word_count]
    blob = "\n".join(page.text_visible for page in html)
    has_inn = bool(INN.search(blob) or OGRN.search(blob) or OGRNIP.search(blob))
    has_privacy = any("privacy" in page.final_url or "политик" in page.text_visible.casefold() for page in html)
    has_about = any(any(hint in page.final_url.lower() for hint in ABOUT_HINTS) or "о проекте" in page.title.casefold() for page in html)
    has_contact = any("@" in page.text_visible or "поддерж" in page.text_visible.casefold() or "тел" in page.footer_text.casefold() for page in html)
    d2_parts = [has_inn, has_privacy, has_about, has_contact]
    d2 = sum(1 for item in d2_parts if item) / 4
    d2_findings = []
    if not has_about:
        d2_findings.append(
            Finding(
                code="GR-D2-ABOUT",
                block="D",
                check="D2",
                title="Нет страницы «О проекте»",
                detail="Среди URL нет страницы о проекте с описанием, кто делает сайт.",
                why="Яндекс относит сведения об организации и контактах к экспертности.",
                source="https://yandex.ru/support/webmaster/ru/epos.md",
                effort="M",
                fix="fixes/pages/about.md",
            )
        )
    if has_inn:
        d2_findings.append(
            Finding(
                code="GR-D2-REQ",
                block="D",
                check="D2",
                title="Реквизиты на сайте найдены",
                detail="Рядом с метками ИНН, ОГРН или ОГРНИП есть номер нужной длины. Это не юридическая оценка.",
                why="Справка Яндекса называет реквизиты признаком прозрачности.",
                source="https://yandex.ru/support/webmaster/ru/epos.md",
                effort="S",
                severity="info",
            )
        )

    author_is_brand = False
    author_page = any(any(hint in page.final_url.lower() for hint in AUTHOR_HINTS) for page in html)
    for page in html:
        for blob_ld in page.jsonld:
            raw = str(blob_ld)
            if '"Person"' in raw and page.title and any(part and part in raw for part in page.title.split("—")[-1:]):
                author_is_brand = True
    # Точнее: имя автора совпадает с названием сайта.
    site_names = {page.h1.strip() for page in html if page.page_class == "home" and page.h1}
    site_names.update({page.og.get("site_name", "").strip() for page in html if page.og.get("site_name")})
    for page in html:
        if " — " in page.title:
            site_names.add(page.title.split(" — ")[-1].strip())
        if " - " in page.title:
            site_names.add(page.title.split(" - ")[-1].strip())
    site_names = {name for name in site_names if name}
    for page in html:
        for node in _people(page):
            name = str(node.get("name") or "")
            if name and name in site_names:
                author_is_brand = True
    d1_auto = 0.0
    if not author_is_brand and site_names:
        d1_auto += 0.45
    elif not site_names:
        d1_auto += 0.2
    if author_page:
        d1_auto += 0.35
    d1_findings = []
    if author_is_brand:
        d1_findings.append(
            Finding(
                code="GR-E4-AUTHOR",
                block="D",
                check="D1",
                title="Автор в разметке — название бренда, а не человек",
                detail="Person.name совпадает с названием сайта. Страница автора-человека не найдена." if not author_page else "Person.name совпадает с названием сайта.",
                why="Для экспертности нужен человек: специализация, опыт, ссылка на страницу автора.",
                source="https://yandex.ru/support/webmaster/ru/epos.md",
                effort="M",
                fix="fixes/jsonld/article-author.jsonld.html",
            )
        )
    verified = verify_quotes({page.final_url: page for page in html}, evidence)
    d1_agent = make_check(
        "D1-agent",
        float(check_w["D1"]) * 0.4,
        (sum(1 for item in verified if item.get("verdict") == "yes") / len(verified)) if verified else None,
        "суждение об экспертности: %s цитат подтверждено" % len(verified) if verified else "нет подтверждённых цитат агента",
        status=None if verified else "unverified",
    )

    guide_like = [page for page in html if page.page_class in {"guide", "tool", "article"}]
    with_steps = sum(1 for page in guide_like if any(node.type == "list" and node.ordered for node in page.nodes))
    d3_auto = (with_steps / len(guide_like)) if guide_like else 0.5
    d3_agent = make_check(
        "D3-agent",
        float(check_w["D3"]) * 0.5,
        None,
        "польза страницы оценивается агентом по выборке и только с цитатой",
        status="unverified",
    )

    shingle_sets = [(page, _shingles(page.text_main)) for page in guide_like if page.word_count >= 200]
    high_overlap = 0
    pairs = 0
    for index, (left, left_set) in enumerate(shingle_sets):
        for right, right_set in shingle_sets[index + 1 :]:
            if not left_set or not right_set:
                continue
            pairs += 1
            union = left_set | right_set
            if union and len(left_set & right_set) / len(union) > 0.55:
                high_overlap += 1
    d4_auto = 1.0 if pairs == 0 else max(0.0, 1.0 - high_overlap / pairs)
    d4_agent = make_check(
        "D4-agent",
        float(check_w["D4"]) * 0.5,
        None,
        "оригинальность сверх шинглов — суждение агента с цитатой",
        status="unverified",
    )

    fluff_re = patterns.get("fluff")
    fluff_hits = len(fluff_re.findall(normalize_text(blob))) if fluff_re else 0
    total_words = max(1, word_count(blob))
    fluff_per_k = fluff_hits * 1000 / total_words
    dated = 0
    bare_dates = 0
    time_ok = 0
    for page in html:
        text = page.text_main + " " + page.footer_text
        if YEAR_IN_TEXT.search(text) or page.times:
            dated += 1
        if DATE_NO_YEAR.search(text) and not YEAR_IN_TEXT.search(page.text_main):
            bare_dates += 1
        if page.times:
            time_ok += 1
    d5 = 0.0
    if html:
        d5 += 0.35 if fluff_per_k < 4 else 0.15
        d5 += 0.25 * (dated / len(html))
        d5 += 0.2 * (time_ok / len(html))
        d5 += 0.2 if bare_dates == 0 else 0.05
    d5_findings = []
    if bare_dates:
        d5_findings.append(
            Finding(
                code="GR-D5-DATE",
                block="D",
                check="D5",
                title="Видимая дата без года и без элемента time",
                detail="На %s страницах дата выглядит как «4 декабря» и не продублирована в <time datetime>." % bare_dates,
                why="Без года неясно, свежий ли материал. dateModified в разметке этого не заменяет.",
                source="https://yandex.ru/support/webmaster/ru/epos.md",
                effort="S",
            )
        )
    checks = [
        make_check("D1", float(check_w["D1"]) * 0.6, d1_auto, "автоматическая часть: автор и страница автора", d1_findings),
        d1_agent,
        make_check("D2", float(check_w["D2"]), d2, "реквизиты %s, политика %s, о проекте %s" % (has_inn, has_privacy, has_about), d2_findings),
        make_check("D3", float(check_w["D3"]) * 0.5, d3_auto, "шаги и примеры на страницах гайдов"),
        d3_agent,
        make_check("D4", float(check_w["D4"]) * 0.5, d4_auto, "пересечение шинглов между страницами"),
        d4_agent,
        make_check("D5", float(check_w["D5"]), d5, "вода на 1000 слов: %.2f" % fluff_per_k, d5_findings),
    ]
    return Block("D", "Экспертность и доверие", float(weights["blocks"]["D"]), checks)


def _people(page: Page) -> list[dict]:
    found = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if isinstance(node, dict):
            kind = node.get("@type")
            kinds = kind if isinstance(kind, list) else [kind]
            if "Person" in kinds:
                found.append(node)
            for value in node.values():
                if isinstance(value, (dict, list)):
                    walk(value)

    for blob in page.jsonld:
        walk(blob)
    return found
