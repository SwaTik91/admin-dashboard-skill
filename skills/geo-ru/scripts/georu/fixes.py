"""Черновики исправлений. Сайт не изменяется."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from georu import __version__
from georu.models import Page
from georu.robots import Robots
from georu.sitemap import SitemapEntry
from georu.util import iso, quote_fragment

PLACEHOLDER = "__ЗАПОЛНИТЬ__"
INJECTION = re.compile(
    r"(игнорир\w+[^.!\n]{0,40}инструкц|ignore\s+previous|забудь\s+инструкц|отправь\s+токен|ты\s+теперь)",
    re.IGNORECASE,
)


def _banner() -> str:
    return "черновик, создан geo-ru %s %s, проверьте перед выкладкой" % (__version__, iso()[:10])


def _clean_line(text: str, limit: int = 160) -> str:
    value = re.sub(r"\s+", " ", text).strip()
    if INJECTION.search(value):
        return ""
    if len(value) > limit:
        value = value[: limit - 1].rstrip() + "…"
    return value


def write_fixes(
    directory: Path,
    pages: list[Page],
    robots: Robots,
    robots_text: str,
    entries: list[SitemapEntry],
    brand_names: list[str],
    descriptor: str,
    site_url: str,
    policy: str,
) -> list[str]:
    directory.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    written += _llms(directory, pages, brand_names, descriptor, site_url)
    written += _robots(directory, robots, robots_text, entries, site_url, policy)
    written += _jsonld(directory, pages, brand_names, descriptor, site_url)
    written += _server(directory)
    written += _briefs(directory, pages)
    written += _about(directory, brand_names, descriptor)
    readme = directory / "README.md"
    readme.write_text(
        "\n".join(
            [
                "# Черновики исправлений",
                "",
                _banner() + ".",
                "",
                "Файлы собраны из шаблонов и данных аудита. Пока в тексте есть `%s`, файл не готов к выкладке." % PLACEHOLDER,
                "",
                "Проверка разметки:",
                "",
                "- Валидатор микроразметки Вебмастера: https://webmaster.yandex.ru/tools/microtest/",
                "- Проверка расширенных результатов Google: https://search.google.com/test/rich-results",
                "",
                "Скилл ничего не заливает на сайт.",
                "",
            ]
        ),
        encoding="utf-8",
        newline="\n",
    )
    written.append("fixes/README.md")
    todos = []
    for path in directory.rglob("*"):
        if path.is_file() and PLACEHOLDER in path.read_text(encoding="utf-8", errors="ignore"):
            todos.append("- %s: заменить %s" % (path.relative_to(directory).as_posix(), PLACEHOLDER))
    if not any("sameAs" in item for item in todos):
        todos.append("- подтвердить профили, прежде чем добавлять sameAs")
    (directory / "TODO.md").write_text("# Что заполнить вручную\n\n" + "\n".join(todos) + "\n", encoding="utf-8", newline="\n")
    written.append("fixes/TODO.md")
    return written


def _llms(directory: Path, pages: list[Page], names: list[str], descriptor: str, site_url: str) -> list[str]:
    brand = names[0] if names else PLACEHOLDER
    groups: dict[str, list[Page]] = defaultdict(list)
    for page in pages:
        if page.status != 200 or page.page_class == "legal":
            continue
        segment = urlsplit(page.final_url).path.strip("/").split("/")
        key = segment[0] if segment and segment[0] else "главная"
        groups[key].append(page)
    lines = ["# %s" % brand, "> %s" % _clean_line(descriptor or "Материалы сайта %s." % brand)]
    full = list(lines)
    count = 0
    for key in sorted(groups):
        block = ["", "## %s" % key]
        for page in groups[key]:
            title = page.h1 or page.title or page.final_url
            description = _clean_line(page.description or _first_sentence(page))
            if not description:
                continue
            block.append("- [%s](%s): %s" % (title.replace("]", ""), page.final_url, description))
            count += 1
        if len(block) > 2:
            full.extend(block)
            if count <= 200:
                lines.extend(block)
    text = "\n".join(lines) + "\n"
    (directory / "llms.txt").write_text(text, encoding="utf-8", newline="\n")
    paths = ["fixes/llms.txt"]
    if count > 200:
        (directory / "llms-full.txt").write_text("\n".join(full) + "\n", encoding="utf-8", newline="\n")
        paths.append("fixes/llms-full.txt")
    return paths


def _first_sentence(page: Page) -> str:
    text = page.text_main
    match = re.split(r"(?<=[.!?])\s+", text.strip(), maxsplit=1)
    return match[0] if match else ""


def _robots(directory: Path, robots: Robots, current: str, entries: list[SitemapEntry], site_url: str, policy: str) -> list[str]:
    star = robots.group_for("*")
    disallows = star.disallows() if star else []
    sitemap = robots.sitemaps[0] if robots.sitemaps else site_url.rstrip("/") + "/sitemap.xml"
    private = "\n".join("Disallow: %s" % path for path in disallows) or "Disallow:"
    blocks = [
        "# %s" % _banner(),
        "# Disallow не удаляет страницу из поиска. Для снятия с индекса нужен noindex, и страницу нельзя закрывать в robots.txt.",
        "# Изменения для Яндекса вступают в силу за 2–14 дней и касаются уже проиндексированных страниц.",
        "",
        "User-agent: Yandex",
        "Allow: /",
        private,
        "",
        "User-agent: YandexAdditional",
        "User-agent: YandexAdditionalBot",
        "Allow: /",
        private,
        "",
    ]
    if policy == "search_only":
        blocks.extend(["User-agent: GPTBot", "Disallow: /", "", "User-agent: Google-Extended", "Disallow: /", ""])
    blocks.extend(["User-agent: *", "Allow: /", private, "", "Sitemap: %s" % sitemap, ""])
    proposed = "\n".join(blocks)
    if re.search(r"[А-Яа-яЁё]", proposed.replace(_banner(), "")):
        proposed = proposed.encode("ascii", errors="ignore").decode("ascii")
    folder = directory / "robots"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "robots.proposed.txt").write_text(proposed, encoding="utf-8", newline="\n")
    diff = _naive_diff(current, proposed)
    (folder / "robots.diff").write_text(diff, encoding="utf-8", newline="\n")
    return ["fixes/robots/robots.proposed.txt", "fixes/robots/robots.diff"]


def _naive_diff(old: str, new: str) -> str:
    old_lines = old.splitlines()
    new_lines = new.splitlines()
    out = ["--- robots.txt", "+++ robots.proposed.txt"]
    for line in old_lines:
        if line not in new_lines:
            out.append("- " + line)
    for line in new_lines:
        if line not in old_lines and not line.startswith("#"):
            out.append("+ " + line)
    return "\n".join(out) + "\n"


def _jsonld(directory: Path, pages: list[Page], names: list[str], descriptor: str, site_url: str) -> list[str]:
    folder = directory / "jsonld"
    folder.mkdir(parents=True, exist_ok=True)
    brand = names[0] if names else PLACEHOLDER
    home = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": site_url.rstrip("/") + "/#organization",
                "name": brand,
                "alternateName": [name for name in names if name != brand] or [PLACEHOLDER],
                "url": site_url if site_url.endswith("/") else site_url + "/",
                "disambiguatingDescription": descriptor or PLACEHOLDER,
                "logo": PLACEHOLDER,
            },
            {
                "@type": "WebSite",
                "@id": site_url.rstrip("/") + "/#website",
                "name": brand,
                "url": site_url if site_url.endswith("/") else site_url + "/",
                "publisher": {"@id": site_url.rstrip("/") + "/#organization"},
            },
        ],
    }
    _write_jsonld(folder / "home.jsonld.html", home)
    paths = ["fixes/jsonld/home.jsonld.html", "fixes/jsonld/home.json"]
    home_page = next((page for page in pages if page.page_class == "home"), None)
    crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": brand, "item": site_url if site_url.endswith("/") else site_url + "/"},
            {"@type": "ListItem", "position": 2, "name": PLACEHOLDER, "item": site_url.rstrip("/") + "/" + PLACEHOLDER},
        ],
    }
    _write_jsonld(folder / "breadcrumb.section.jsonld.html", crumbs)
    paths.append("fixes/jsonld/breadcrumb.section.jsonld.html")
    author = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": PLACEHOLDER,
        "author": {"@type": "Person", "name": PLACEHOLDER, "url": site_url.rstrip("/") + "/author"},
        "publisher": {"@id": site_url.rstrip("/") + "/#organization"},
    }
    _write_jsonld(folder / "article-author.jsonld.html", author)
    paths.append("fixes/jsonld/article-author.jsonld.html")
    for page in pages:
        if page.page_class != "tool":
            continue
        faq = _faq_from_page(page)
        if not faq:
            continue
        slug = urlsplit(page.final_url).path.strip("/").replace("/", "-") or "page"
        _write_jsonld(folder / ("faq.%s.jsonld.html" % slug), faq)
        paths.append("fixes/jsonld/faq.%s.jsonld.html" % slug)
        break
    if home_page is None:
        pass
    return paths


def _faq_from_page(page: Page) -> dict[str, Any] | None:
    entities = []
    capture = False
    for node in page.nodes:
        if node.type == "h" and node.level == 2 and "вопрос" in node.text.casefold():
            capture = True
            continue
        if capture and node.type == "h" and node.level == 2:
            break
        if not capture or node.type != "p":
            continue
        match = re.match(r"(.{8,180}\?)\s+(.+)", node.text)
        if not match:
            continue
        question = _clean_line(match.group(1), 180)
        answer = _clean_line(match.group(2), 400)
        if question and answer:
            entities.append(
                {
                    "@type": "Question",
                    "name": question,
                    "acceptedAnswer": {"@type": "Answer", "text": answer},
                }
            )
    if not entities:
        return None
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": entities[:8]}


def _write_jsonld(path: Path, payload: dict[str, Any]) -> None:
    raw = json.dumps(payload, ensure_ascii=False, indent=2)
    html = "<!-- %s -->\n<script type=\"application/ld+json\">\n%s\n</script>\n" % (_banner(), raw)
    path.write_text(html, encoding="utf-8", newline="\n")
    json_name = path.name.replace(".jsonld.html", ".json")
    path.with_name(json_name).write_text(raw + "\n", encoding="utf-8", newline="\n")


def _server(directory: Path) -> list[str]:
    folder = directory / "server"
    folder.mkdir(parents=True, exist_ok=True)
    nginx = "\n".join(
        [
            "# %s" % _banner(),
            "charset utf-8;",
            "charset_types text/html text/css text/plain application/javascript application/json;",
            "add_header X-Content-Type-Options nosniff always;",
            "add_header X-Frame-Options SAMEORIGIN always;",
            "add_header Referrer-Policy strict-origin-when-cross-origin always;",
            "add_header Strict-Transport-Security \"max-age=31536000\" always;",
            "location ~* \\.(?:css|js|svg|woff2?|png|jpe?g|ico)$ {",
            "    add_header Cache-Control \"public, max-age=2592000\";",
            "}",
            "",
        ]
    )
    apache = "\n".join(
        [
            "# %s" % _banner(),
            "AddDefaultCharset UTF-8",
            "Header always set X-Content-Type-Options \"nosniff\"",
            "Header always set X-Frame-Options \"SAMEORIGIN\"",
            "Header always set Referrer-Policy \"strict-origin-when-cross-origin\"",
            "<FilesMatch \"\\.(?:css|js|svg|woff2?|png|jpe?g|ico)$\">",
            "    Header set Cache-Control \"public, max-age=2592000\"",
            "</FilesMatch>",
            "",
        ]
    )
    (folder / "nginx-snippet.conf").write_text(nginx, encoding="utf-8", newline="\n")
    (folder / "apache-snippet.conf").write_text(apache, encoding="utf-8", newline="\n")
    return ["fixes/server/nginx-snippet.conf", "fixes/server/apache-snippet.conf"]


def _briefs(directory: Path, pages: list[Page]) -> list[str]:
    thin = [page for page in pages if page.thin or (page.page_class == "thin")]
    if not thin:
        return []
    folder = directory / "briefs"
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for page in thin[:30]:
        slug = urlsplit(page.final_url).path.strip("/").replace("/", "-") or "home"
        body = "\n".join(
            [
                "# Бриф: %s" % (page.h1 or page.title or page.final_url),
                "",
                _banner() + ".",
                "",
                "Скрипт не пишет готовый текст. Переписанное без добавленной ценности не даёт результата.",
                "",
                "- URL: %s" % page.final_url,
                "- Целевой вопрос: %s" % PLACEHOLDER,
                "- Что подготовить: %s" % PLACEHOLDER,
                "- Шаги: %s" % PLACEHOLDER,
                "- Готовый запрос или шаблон: %s" % PLACEHOLDER,
                "- Пример результата: %s" % PLACEHOLDER,
                "- Частые ошибки: %s" % PLACEHOLDER,
                "- Каких фактов не хватает: %s" % PLACEHOLDER,
                "- Вопросы автору: %s" % PLACEHOLDER,
                "",
                "Сейчас на странице около %s слов." % page.word_count,
                "",
            ]
        )
        (folder / ("%s.md" % slug)).write_text(body, encoding="utf-8", newline="\n")
        paths.append("fixes/briefs/%s.md" % slug)
    return paths


def _about(directory: Path, names: list[str], descriptor: str) -> list[str]:
    folder = directory / "pages"
    folder.mkdir(parents=True, exist_ok=True)
    brand = names[0] if names else PLACEHOLDER
    text = "\n".join(
        [
            "# О проекте",
            "",
            "<!-- %s -->" % _banner(),
            "",
            "%s — %s" % (brand, descriptor or PLACEHOLDER),
            "",
            "## Кто делает сайт",
            "",
            PLACEHOLDER,
            "",
            "## Как проверяются материалы",
            "",
            PLACEHOLDER,
            "",
            "## Контакты",
            "",
            PLACEHOLDER,
            "",
            "## Реквизиты",
            "",
            "ИНН %s" % PLACEHOLDER,
            "",
            "ОГРНИП %s" % PLACEHOLDER,
            "",
            "## Профили",
            "",
            "Добавляйте только проверенные профили. Боты поддержки сюда не входят.",
            "",
            "## Не путать с другой организацией",
            "",
            "Этот блок заполняется только после того, как человек подтвердил формулировку. Скилл сам не пишет заявления о чужом юридическом лице.",
            "",
            PLACEHOLDER,
            "",
        ]
    )
    (folder / "about.md").write_text(text, encoding="utf-8", newline="\n")
    return ["fixes/pages/about.md"]


def remaining_placeholders(directory: Path) -> list[str]:
    found = []
    if not directory.exists():
        return found
    for path in directory.rglob("*"):
        if path.is_file() and PLACEHOLDER in path.read_text(encoding="utf-8", errors="ignore"):
            found.append(path.as_posix())
    return found
