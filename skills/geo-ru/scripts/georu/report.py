"""Сборка report.md и report.json. Индекс — оценка готовности, не видимость."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from georu import RULES_VERSION, __version__
from georu.models import Block, Finding, Page
from georu.util import effort_cost, fmt_score, iso, write_json


def render(
    directory: Path,
    *,
    site: str,
    profile: str,
    policy: str,
    site_type: str,
    mode: str,
    offline: bool,
    blocks: list[Block],
    index: dict[str, Any],
    platforms: list[dict[str, Any]],
    pages: list[Page],
    coverage: dict[str, Any],
    started_at: str,
    weights_note: str,
) -> tuple[Path, Path]:
    findings = _sorted_findings(blocks)
    payload = {
        "schema_version": "1.0",
        "tool": {"name": "geo-ru", "version": __version__, "rules_version": RULES_VERSION},
        "site": {"url": site, "profile": profile, "policy": policy, "site_type": site_type},
        "run": {"started_at": started_at, "finished_at": iso(), "mode": mode, "offline": offline},
        "weights_note": weights_note,
        "coverage": coverage,
        "index": index,
        "blocks": [
            {
                "id": block.id,
                "name": block.name,
                "weight": block.weight,
                "score": None if block.score is None else round(block.score, 2),
                "confidence": round(block.confidence, 3),
                "included": block.included,
                "note": block.note,
                "checks": [check.as_dict() for check in block.checks],
            }
            for block in blocks
        ],
        "platforms": platforms,
        "findings": [item.as_dict() for item in findings],
        "unverified": [
            {"check": check.id, "reason": check.summary}
            for block in blocks
            for check in block.checks
            if check.status == "unverified"
        ],
        "pages": [
            {
                "url": page.final_url,
                "requested_url": page.requested_url,
                "class": page.page_class,
                "words": page.word_count,
                "cite": page.cite_score,
                "thin": page.thin,
                "schema_types": page.schema_types,
                "status": page.status,
            }
            for page in pages
        ],
    }
    json_path = directory / "report.json"
    write_json(json_path, payload)
    write_json(directory / "findings.json", payload["findings"])
    _pages_csv(directory / "pages.csv", pages, findings)
    md_path = directory / "report.md"
    md_path.write_text(
        _markdown(site, profile, policy, site_type, blocks, index, platforms, pages, coverage, started_at, weights_note, findings),
        encoding="utf-8",
        newline="\n",
    )
    return md_path, json_path


def _sorted_findings(blocks: list[Block]) -> list[Finding]:
    items: list[Finding] = []
    for block in blocks:
        items.extend(block.findings)
    rank = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
    return sorted(items, key=lambda item: (-item.points_at_stake, rank.get(item.severity, 5), item.code))


def _pages_csv(path: Path, pages: list[Page], findings: list[Finding]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["url", "class", "words", "cite", "thin", "schema_types", "status", "top_finding"])
        for page in pages:
            related = [item.code for item in findings if any(evidence.get("url") == page.final_url for evidence in item.evidence)]
            writer.writerow(
                [
                    page.final_url,
                    page.page_class,
                    page.word_count,
                    "" if page.cite_score is None else page.cite_score,
                    "yes" if page.thin else "no",
                    " ".join(page.schema_types),
                    page.status,
                    related[0] if related else "",
                ]
            )


def _markdown(site, profile, policy, site_type, blocks, index, platforms, pages, coverage, started_at, weights_note, findings) -> str:
    value = index.get("value")
    head = [
        "# GEO-аудит %s" % site,
        "",
        "- Дата запуска: %s" % started_at,
        "- Скилл: geo-ru %s, правила %s" % (__version__, RULES_VERSION),
        "- Профиль: %s. Политика: %s. Тип сайта: %s." % (profile, policy, site_type),
        "- Покрытие: проверено %s из %s URL (%s пропущено)."
        % (coverage.get("urls_fetched", 0), coverage.get("urls_discovered", 0), coverage.get("urls_skipped", 0)),
        "- Веса: %s" % weights_note,
        "- Индекс — оценка готовности, не измерение видимости и не обещание попасть в ответы Алисы, ChatGPT или Perplexity.",
    ]
    if index.get("preliminary"):
        head.append("- Индекс предварительный: в расчёт вошло меньше 70 баллов веса.")
    if any(item.get("block") == "H" for item in index.get("excluded_blocks") or []):
        head.append("- Индекс рассчитан без блока H. Это обычный случай, если нет выгрузки Вебмастера.")
    lines = head + ["", "## Сводка", ""]
    if value is None:
        lines.append("Индекс GEO-RU: н/д.")
    else:
        lines.append(
            "Индекс GEO-RU: **%s** (%s), уверенность %s."
            % (fmt_score(value), index.get("label"), index.get("confidence"))
        )
    lines += ["", "| Блок | Оценка | Вес | Уверенность |", "| --- | ---: | ---: | ---: |"]
    for block in blocks:
        score = "н/д" if block.score is None else fmt_score(block.score)
        lines.append("| %s %s | %s | %s | %s |" % (block.id, block.name, score, int(block.weight), fmt_score(block.confidence * 100, 0) + " %"))
    top = [item for item in findings if item.severity in {"critical", "high", "medium"}][:3]
    quick = [item for item in findings if item.effort == "S" and item.severity != "info"][:3]
    lines += ["", "### Три главные находки", ""]
    lines += _finding_lines(top) or ["Существенных находок в этой выборке нет."]
    lines += ["", "### Три быстрые победы", ""]
    lines += _finding_lines(quick) or ["Быстрых правок с потерей баллов не видно."]
    lines += ["", "## Готовность по площадкам", "", "Это те же проверки с другими весами, а не отдельные измерения.", ""]
    lines.append("| Площадка | Готовность |")
    lines.append("| --- | ---: |")
    names = {"yandex": "Яндекс, Поиск и Алиса AI", "google": "Google", "chatgpt": "ChatGPT, поиск", "perplexity": "Perplexity"}
    for row in platforms:
        ready = "н/д" if row.get("readiness") is None else fmt_score(row["readiness"])
        lines.append("| %s | %s |" % (names.get(row["id"], row["id"]), ready))
    for block in blocks:
        lines += ["", "## Блок %s. %s" % (block.id, block.name), ""]
        if block.score is None:
            lines.append("Оценка: н/д. Уверенность %s." % fmt_score(block.confidence * 100, 0))
        else:
            lines.append("Оценка: %s. Уверенность %s." % (fmt_score(block.score), fmt_score(block.confidence * 100, 0) + " %"))
        lines += ["", "| Проверка | Статус | Балл |", "| --- | --- | ---: |"]
        for check in block.checks:
            lines.append("| %s | %s | %s |" % (check.id, check.status, fmt_score(check.score * 100, 0)))
            if check.summary:
                lines.append("")
                lines.append(check.summary)
                lines.append("")
    lines += ["", "## Находки по приоритету", ""]
    if not findings:
        lines.append("Находок нет.")
    for item in findings:
        lines += [
            "",
            "### %s %s · %s · +%s п." % (item.code, item.title, _severity_ru(item.severity), fmt_score(item.points_at_stake)),
            "",
            item.detail,
            "",
            item.why,
            "",
            "Источник: %s" % item.source,
        ]
        if item.fix:
            lines.append("")
            lines.append("Исправление: `%s`." % item.fix)
    lines += ["", "## План 7 / 30 / 90 дней", ""]
    buckets = {"7 дней": [], "30 дней": [], "90 дней": []}
    ordered = sorted(findings, key=lambda item: -(item.points_at_stake / effort_cost(item.effort)))
    for item in ordered:
        if item.severity == "info":
            continue
        if item.effort == "S":
            buckets["7 дней"].append(item)
        elif item.effort == "M":
            buckets["30 дней"].append(item)
        else:
            buckets["90 дней"].append(item)
    for title, items in buckets.items():
        lines.append("### %s" % title)
        lines.append("")
        if not items:
            lines.append("Пусто.")
        for item in items[:8]:
            lines.append("- %s — %s" % (item.code, item.title))
        lines.append("")
    skipped = coverage.get("skipped") or []
    lines += [
        "## Ограничения",
        "",
        "Скилл не измеряет показы, Share of Voice и реальное цитирование. Блок H без выгрузки владельца в индекс не входит.",
        "Полевые Core Web Vitals не снимаются. JavaScript не исполняется. Поисковые системы скриптом не опрашиваются.",
        "Индекс при одинаковом снимке должен совпадать, кроме полей времени.",
        "",
        "## Приложение",
        "",
        "Страниц в таблице: %s." % len(pages),
        "",
    ]
    if skipped:
        lines.append("Пропущенные URL:")
        lines.append("")
        for item in skipped[:30]:
            lines.append("- %s — %s" % (item.get("url"), item.get("reason")))
        lines.append("")
    lines.append("Версия правил: %s." % RULES_VERSION)
    lines.append("")
    return "\n".join(lines)


def _finding_lines(items: list[Finding]) -> list[str]:
    return ["- %s — %s (+%s п.)" % (item.code, item.title, fmt_score(item.points_at_stake)) for item in items]


def _severity_ru(severity: str) -> str:
    return {
        "critical": "критическая",
        "high": "высокая",
        "medium": "средняя",
        "low": "низкая",
        "info": "справка",
    }.get(severity, severity)


def compare_reports(old: dict[str, Any], new: dict[str, Any]) -> str:
    old_index = (old.get("index") or {}).get("value")
    new_index = (new.get("index") or {}).get("value")
    lines = ["# Сравнение аудитов", ""]
    lines.append("- Было: %s" % old_index)
    lines.append("- Стало: %s" % new_index)
    if isinstance(old_index, (int, float)) and isinstance(new_index, (int, float)):
        lines.append("- Разница индекса: %s" % fmt_score(new_index - old_index))
    old_blocks = {item["id"]: item for item in old.get("blocks") or []}
    lines += ["", "| Блок | Было | Стало |", "| --- | ---: | ---: |"]
    for item in new.get("blocks") or []:
        before = (old_blocks.get(item["id"]) or {}).get("score")
        lines.append("| %s | %s | %s |" % (item["id"], before, item.get("score")))
    old_ids = {item.get("id") for item in old.get("findings") or []}
    new_ids = {item.get("id") for item in new.get("findings") or []}
    lines += ["", "## Новые находки", ""]
    for code in sorted(new_ids - old_ids):
        lines.append("- %s" % code)
    lines += ["", "## Снятые находки", ""]
    for code in sorted(old_ids - new_ids):
        lines.append("- %s" % code)
    lines.append("")
    return "\n".join(lines)
