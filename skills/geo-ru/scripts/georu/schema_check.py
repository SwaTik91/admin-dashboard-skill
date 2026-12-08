"""Проверки schema.org. HowTo не штрафуется за сам тип."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from georu.cite import schema_types
from georu.htmlparse import visible_norm
from georu.models import Finding, Page
from georu.util import normalize_text

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")
STEP_NAME = re.compile(r"^(шаг|этап|пункт)\s*\d+$", re.IGNORECASE)
PLACEHOLDER_HOSTS = {"example.com", "example.org", "example.net", "todo", "localhost"}


def flatten(node: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []

    def walk(value: Any) -> None:
        if isinstance(value, list):
            for item in value:
                walk(item)
            return
        if not isinstance(value, dict):
            return
        if "@graph" in value:
            walk(value["@graph"])
        if "@type" in value:
            found.append(value)
        for key, item in value.items():
            if key == "@graph":
                continue
            if isinstance(item, (dict, list)):
                walk(item)

    walk(node)
    return found


def nodes_of(page: Page) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for blob in page.jsonld:
        items.extend(flatten(blob))
    return items


def types_of(node: dict[str, Any]) -> list[str]:
    kind = node.get("@type")
    values = kind if isinstance(kind, list) else [kind]
    return [value for value in values if isinstance(value, str)]


def _abs(url: str) -> bool:
    return url.startswith("http://") or url.startswith("https://")


def expected_types(page_class: str) -> list[str]:
    table = {
        "guide": ["HowTo", "BreadcrumbList"],
        "article": ["Article", "BreadcrumbList"],
        "tool": ["Article", "BreadcrumbList"],
        "hub": ["CollectionPage", "BreadcrumbList"],
        "home": ["Organization", "WebSite"],
        "product": ["Product"],
    }
    return table.get(page_class, [])


def coverage_score(page: Page) -> tuple[float, list[str]]:
    have = set(schema_types(page))
    if page.page_class == "guide" and "Article" in have and "HowTo" not in have:
        have.add("HowTo")
    if page.page_class == "hub" and "ItemList" in have:
        have.add("CollectionPage")
    if page.page_class == "tool" and "SoftwareApplication" in have:
        have.add("Article")
    need = expected_types(page.page_class)
    if not need:
        return 1.0, []
    missing = [item for item in need if item not in have]
    # FAQPage ожидается у tool только если на странице есть блок вопросов.
    return (len(need) - len(missing)) / len(need), missing


def validate_nodes(page: Page) -> tuple[float, list[str], list[Finding]]:
    nodes = nodes_of(page)
    if not nodes and not page.jsonld_errors:
        return 1.0, [], []
    problems: list[str] = []
    findings: list[Finding] = []
    ids: list[str] = []
    points = 0
    total = 0
    for node in nodes:
        total += 1
        ok = True
        if "@context" not in node and "@type" in node:
            # контекст может быть на родителе; отсутствие на вложенном узле не ошибка
            pass
        kinds = types_of(node)
        if not kinds:
            ok = False
            problems.append("нет @type")
        if "Article" in kinds or "BlogPosting" in kinds:
            for field in ("headline", "datePublished", "author"):
                if not node.get(field):
                    ok = False
                    problems.append("Article без %s" % field)
        if "HowToStep" in kinds:
            if not node.get("name") or not node.get("text"):
                ok = False
                problems.append("HowToStep без name или text")
            elif STEP_NAME.match(normalize_text(str(node.get("name", ""))).strip()):
                problems.append("имя шага «%s»" % node.get("name"))
                findings.append(
                    Finding(
                        code="GR-E2-STEP-NAME",
                        block="E",
                        check="E2",
                        title="Имя шага HowTo не описывает действие",
                        detail="Шаг назван «%s». Имя должно кратко описывать действие, а не только номер." % node.get("name"),
                        why="Пустое имя шага хуже читается машиной. Сам тип HowTo при этом не считается ошибкой.",
                        source="https://developers.google.com/search/docs/appearance/structured-data/how-to",
                        effort="S",
                        severity="low",
                        evidence=[{"url": page.final_url, "quote": str(node.get("name"))}],
                        untrusted=True,
                    )
                )
        for field in ("datePublished", "dateModified"):
            value = node.get(field)
            if isinstance(value, str) and value and not ISO_DATE.match(value):
                ok = False
                problems.append("дата %s не в ISO 8601" % field)
        for field in ("url", "item"):
            value = node.get(field)
            if isinstance(value, str) and value and not _abs(value) and not value.startswith("/"):
                ok = False
                problems.append("URL не абсолютный")
            if isinstance(value, dict) and isinstance(value.get("@id") or value.get("url"), str):
                pass
        same = node.get("sameAs")
        values = same if isinstance(same, list) else ([same] if same else [])
        for item in values:
            if not isinstance(item, str):
                continue
            host = (urlsplit(item).hostname or item).lower()
            if host in PLACEHOLDER_HOSTS or "TODO" in item:
                ok = False
                problems.append("sameAs-заглушка")
        if isinstance(node.get("@id"), str):
            ids.append(node["@id"])
        if ok:
            points += 1
    if page.jsonld_errors:
        problems.append("JSON-LD не разбирается")
        total += len(page.jsonld_errors)
    if len(ids) != len(set(ids)):
        problems.append("повторяется @id")
    score = 1.0 if total == 0 else points / total
    return score, problems, findings


def content_match(page: Page) -> tuple[float, list[Finding]]:
    visible = visible_norm(page)
    findings: list[Finding] = []
    checked = 0
    matched = 0
    visible_steps = 0
    for node in page.nodes:
        if node.type == "list" and node.ordered:
            visible_steps = max(visible_steps, len(node.items))
    markup_steps = 0
    for node in nodes_of(page):
        kinds = types_of(node)
        if "HowToStep" in kinds:
            markup_steps += 1
            checked += 1
            text = normalize_text(str(node.get("text") or "")).casefold()
            probe = text[:80]
            if probe and probe in visible:
                matched += 1
            else:
                findings.append(
                    Finding(
                        code="GR-E3-STEP",
                        block="E",
                        check="E3",
                        title="Шаг HowTo не найден в видимом тексте",
                        detail="Текст шага не совпадает с видимым текстом страницы.",
                        why="Структурированные данные должны совпадать с тем, что видит человек.",
                        source="https://developers.google.com/search/docs/fundamentals/ai-optimization-guide",
                        effort="M",
                        severity="medium",
                        evidence=[{"url": page.final_url, "quote": str(node.get("text") or "")[:180]}],
                        untrusted=True,
                    )
                )
        if "Question" in kinds:
            checked += 1
            name = normalize_text(str(node.get("name") or "")).casefold()
            if name and name in visible:
                matched += 1
    if markup_steps and visible_steps and markup_steps != visible_steps:
        findings.append(
            Finding(
                code="GR-E3-STEP-COUNT",
                block="E",
                check="E3",
                title="Число шагов HowTo не совпадает с видимым списком",
                detail="В разметке %s шагов, в видимом нумерованном списке %s." % (markup_steps, visible_steps),
                why="Расхождение шагов ломает машинный разбор последовательности.",
                source="https://developers.google.com/search/docs/appearance/structured-data/how-to",
                effort="M",
                severity="medium",
                evidence=[{"url": page.final_url}],
            )
        )
        if checked:
            matched = max(0, matched - 1)
    if checked == 0:
        return 1.0, findings
    return matched / checked, findings


def breadcrumb_ok(page: Page) -> tuple[float, list[str]]:
    crumbs = [node for node in nodes_of(page) if "BreadcrumbList" in types_of(node)]
    if not crumbs:
        return 0.0, ["нет BreadcrumbList"]
    host = (urlsplit(page.final_url).hostname or "").lower()
    problems: list[str] = []
    for crumb in crumbs:
        elements = crumb.get("itemListElement") or []
        if not isinstance(elements, list) or not elements:
            problems.append("пустая цепочка")
            continue
        for element in elements:
            if not isinstance(element, dict):
                problems.append("элемент не объект")
                continue
            if "name" not in element:
                problems.append("нет name")
            position = element.get("position")
            if isinstance(position, bool) or not isinstance(position, (int, float)):
                problems.append("position не число")
            url = element.get("item") or element.get("url")
            if isinstance(url, dict):
                url = url.get("@id") or url.get("url")
            if isinstance(url, str) and url.startswith("http"):
                if (urlsplit(url).hostname or "").lower() not in {host, "www." + host}:
                    problems.append("домен крошки не совпадает")
    return (0.0 if problems else 1.0), problems
