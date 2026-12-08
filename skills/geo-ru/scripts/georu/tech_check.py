"""Блок B: кодировка, статусы, canonical, SSR, скорость, заголовки."""

from __future__ import annotations

import statistics
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from georu.encoding import b1_page_score
from georu.models import Block, Finding, Page
from georu.score import make_check

HTML_SPEC = "https://html.spec.whatwg.org/multipage/semantics.html#charset"
CLEAN_PARAM = "https://yandex.ru/support/webmaster/ru/robot-workings/clean-param.md"


def _html_pages(pages: list[Page]) -> list[Page]:
    return [page for page in pages if page.status == 200 and "html" in page.headers.get("content-type", "text/html")]


def _security_header_gap(pages: list[Page]) -> tuple[float, str]:
    """Полный заголовок стоит 0,12. CSP только в report-only — половина этого."""
    full = 0.12
    checked = ("strict-transport-security", "x-content-type-options", "x-frame-options", "referrer-policy")
    gap = 0.0
    missing: list[str] = []
    report_only = False
    for page in pages[:1]:
        headers = page.headers
        enforcing = headers.get("content-security-policy", "")
        for header in checked:
            if header in headers:
                continue
            if header == "x-frame-options" and "frame-ancestors" in enforcing:
                continue
            gap += full
            missing.append(header)
        if enforcing:
            continue
        if "content-security-policy-report-only" in headers:
            gap += full / 2
            report_only = True
        else:
            gap += full
            missing.append("content-security-policy")
    parts: list[str] = []
    if missing:
        parts.append("На ответе не хватает заголовков: %s." % ", ".join(missing))
    if report_only:
        parts.append(
            "Content-Security-Policy задан только в режиме report-only. "
            "Переключение на исполняемый заголовок Content-Security-Policy (enforcing) даёт оставшийся балл."
        )
    if not parts:
        parts.append("Заголовки безопасности на месте.")
    return gap, " ".join(parts)


def build_tech_block(pages: list[Page], weights: dict[str, Any], favicon_ok: bool | None) -> Block:
    check_w = weights["checks"]["B"]
    html_pages = _html_pages(pages)
    b1_scores = []
    missing_charset = 0
    conflicts = 0
    mojibake = 0
    mixed = 0
    for page in html_pages:
        score, codes = b1_page_score(page.encoding, page.headers.get("content-type"))
        b1_scores.append(score)
        if "no_header_charset" in codes:
            missing_charset += 1
        if "charset_conflict" in codes:
            conflicts += 1
        if "mojibake" in codes:
            mojibake += 1
        if "mixed_script" in codes:
            mixed += 1
    b1 = sum(b1_scores) / len(b1_scores) if b1_scores else 0.0
    b1_findings: list[Finding] = []
    if missing_charset:
        b1_findings.append(
            Finding(
                code="GR-B1-02",
                block="B",
                check="B1",
                title="Сервер не указывает charset в Content-Type",
                detail="Content-Type без charset на %s из %s HTML-ответов. Мета-тег в документе при этом может быть, и браузер прочитает страницу."
                % (missing_charset, len(html_pages)),
                why="Клиент, который берёт кодировку только из заголовка, может показать кракозябры.",
                source=HTML_SPEC,
                effort="S",
                severity="medium",
                fix="fixes/server/nginx-snippet.conf",
                evidence=[
                    {"url": page.final_url, "header": page.headers.get("content-type", "")}
                    for page in html_pages[:3]
                    if not page.encoding.get("header_charset")
                ],
            )
        )
    if conflicts:
        b1_findings.append(
            Finding(
                code="GR-B1-CONFLICT",
                block="B",
                check="B1",
                title="Charset заголовка и meta не совпадают",
                detail="Расхождение на %s страницах." % conflicts,
                why="Противоречивая кодировка ломает текст для части клиентов.",
                source=HTML_SPEC,
                effort="S",
                severity="high",
            )
        )
    if mojibake:
        b1_findings.append(
            Finding(
                code="GR-B1-MOJIBAKE",
                block="B",
                check="B1",
                title="В тексте есть признаки кракозябр",
                detail="Страниц с шаблоном кракозябр: %s." % mojibake,
                why="Такой текст нельзя цитировать и нельзя сопоставить с запросом.",
                source=HTML_SPEC,
                effort="M",
                severity="high",
            )
        )

    redirects = [page for page in pages if len(page.chain) > 1 or (page.chain and page.chain[0].get("status") not in (200, None) and page.status == 200)]
    # chain includes every hop. A direct 200 has one hop.
    redirect_pages = [page for page in pages if len(page.chain) > 1]
    failed = [page for page in pages if page.error or page.status not in {200, 301, 302, 304}]
    b2 = 1.0
    b2_findings: list[Finding] = []
    if pages:
        b2 = max(0.0, 1.0 - (len(redirect_pages) + len([page for page in pages if page.status not in {200}])) / len(pages))
    if redirect_pages:
        sample = redirect_pages[0]
        b2_findings.append(
            Finding(
                code="GR-B2-REDIRECT",
                block="B",
                check="B2",
                title="Часть URL из обхода отвечает редиректом, а не 200",
                detail="%s URL делают переход. Пример: %s → %s."
                % (len(redirect_pages), sample.requested_url, sample.final_url),
                why="Адрес в sitemap должен сразу отдавать 200. Лишний переход путает canonical.",
                source="https://yandex.ru/support/webmaster/ru/controlling-robot/robots-txt.md",
                effort="S",
                severity="medium",
                evidence=[{"url": sample.requested_url, "final": sample.final_url}],
            )
        )

    mismatches = []
    for page in html_pages:
        if not page.canonical:
            mismatches.append(page)
            continue
        if page.canonical != page.final_url and page.canonical != page.requested_url:
            mismatches.append(page)
        elif page.requested_url != page.final_url and page.canonical == page.requested_url:
            mismatches.append(page)
    b3 = 1.0 if not html_pages else max(0.0, 1.0 - len(mismatches) / len(html_pages))
    b3_findings = []
    if mismatches:
        sample = mismatches[0]
        b3_findings.append(
            Finding(
                code="GR-B3-CANONICAL",
                block="B",
                check="B3",
                title="Canonical не совпадает с адресом, который отвечает 200",
                detail="Таких страниц: %s. Пример: запрос %s, ответ %s, canonical %s."
                % (len(mismatches), sample.requested_url, sample.final_url, sample.canonical),
                why="Адрес в sitemap и canonical должны совпадать байт в байт, включая слэш, и указывать на страницу без лишнего редиректа.",
                source="https://yandex.ru/support/webmaster/ru/yandex-indexing/canonical.md",
                effort="S",
                evidence=[{"url": sample.requested_url, "canonical": sample.canonical or "", "final": sample.final_url}],
            )
        )

    thin_html = [page for page in html_pages if page.word_count < 40 or page.spa_shell]
    b4 = 1.0 if not html_pages else max(0.0, 1.0 - len(thin_html) / len(html_pages))
    b4_findings = []
    if any(page.spa_shell for page in html_pages):
        b4_findings.append(
            Finding(
                code="GR-B4-SPA",
                block="B",
                check="B4",
                title="Похоже на пустую оболочку без текста в HTML",
                detail="В исходном HTML мало текста. Рендеринг JavaScript скилл не выполняет.",
                why="Робот без исполнения JS может не увидеть основной текст.",
                source="https://developers.google.com/search/docs/fundamentals/ai-optimization-guide",
                effort="L",
                severity="high",
            )
        )

    times = sorted(page.elapsed for page in html_pages if page.elapsed)
    b5 = 0.7 if times else 0.5
    if times:
        median = statistics.median(times)
        if median < 0.8:
            b5 = 1.0
        elif median < 1.8:
            b5 = 0.7
        else:
            b5 = 0.4
    header_gap, header_detail = _security_header_gap(html_pages[:1] or pages[:1])
    cert_bad = [page for page in pages if page.cert_days_left is not None and page.cert_days_left < 14]
    b6 = 1.0
    b6_findings = []
    if pages and str(pages[0].final_url).startswith("https"):
        b6 -= min(0.7, header_gap)
    if cert_bad:
        b6 = min(b6, 0.4)
    if header_gap:
        b6_findings.append(
            Finding(
                code="GR-B6-HEADERS",
                block="B",
                check="B6",
                title="Нет части заголовков безопасности",
                detail=header_detail,
                why="Прямая связь с видимостью в ИИ не доказана. Заголовки нужны для доверия к ответу.",
                source="https://developer.mozilla.org/docs/Web/HTTP/Headers",
                effort="S",
                fix="fixes/server/nginx-snippet.conf",
            )
        )
    titles = [page.title for page in html_pages if page.title]
    unique_titles = len(set(titles)) == len(titles) if titles else False
    lang_ok = sum(1 for page in html_pages if page.lang.startswith("ru"))
    viewport_ok = sum(1 for page in html_pages if page.viewport)
    og_ok = sum(1 for page in html_pages if page.og.get("image", "").startswith("http"))
    b7_parts = []
    if html_pages:
        b7_parts = [
            viewport_ok / len(html_pages),
            lang_ok / len(html_pages),
            1.0 if unique_titles else 0.4,
            og_ok / len(html_pages),
            1.0 if favicon_ok else (0.4 if favicon_ok is False else 0.7),
        ]
    b7 = sum(b7_parts) / len(b7_parts) if b7_parts else 0.5
    b7_findings = []
    if html_pages and og_ok == 0:
        b7_findings.append(
            Finding(
                code="GR-B7-OG",
                block="B",
                check="B7",
                title="Нет абсолютного og:image",
                detail="Ни на одной проверенной странице нет og:image с абсолютным URL.",
                why="Картинка превью помогает сниппету. Это не гарантия цитирования.",
                source="https://ogp.me/",
                effort="S",
                severity="low",
            )
        )
    param_names: dict[str, int] = {}
    for page in pages:
        for link in page.links:
            query = urlsplit(link.href).query
            for key, _value in parse_qsl(query, keep_blank_values=True):
                if key.startswith("utm_") or key in {"sort", "page", "ysclid", "yclid"}:
                    param_names[key] = param_names.get(key, 0) + 1
    b8 = 1.0 if not param_names else 0.6
    b8_findings = []
    if param_names:
        b8_findings.append(
            Finding(
                code="GR-B8-PARAMS",
                block="B",
                check="B8",
                title="Во внутренних ссылках есть параметры, которые могут плодить дубли",
                detail="Параметры: %s. Для Яндекса лучше Clean-param, чем Disallow." % ", ".join(sorted(param_names)),
                why="Disallow не убирает адрес из поиска и может спрятать noindex.",
                source=CLEAN_PARAM,
                effort="S",
                fix="fixes/robots/robots.proposed.txt",
            )
        )
    checks = [
        make_check("B1", float(check_w["B1"]), b1, "кодировка", b1_findings),
        make_check("B2", float(check_w["B2"]), b2, "статусы и редиректы, ошибок %s" % len(failed), b2_findings),
        make_check("B3", float(check_w["B3"]), b3, "canonical", b3_findings),
        make_check("B4", float(check_w["B4"]), b4, "текст в исходном HTML", b4_findings),
        make_check("B5", float(check_w["B5"]), b5, "время ответа с машины запуска, медиана %.2f с" % (statistics.median(times) if times else 0)),
        make_check("B6", float(check_w["B6"]), max(0.0, b6), "транспорт и заголовки", b6_findings),
        make_check("B7", float(check_w["B7"]), b7, "мобильность и метаданные", b7_findings),
        make_check("B8", float(check_w["B8"]), b8, "параметры", b8_findings),
    ]
    return Block("B", "Техническая база и кодировки", float(weights["blocks"]["B"]), checks)
