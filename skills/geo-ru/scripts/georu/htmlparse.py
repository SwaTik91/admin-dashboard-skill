"""Разбор HTML стандартным парсером: текст, ссылки, JSON-LD, заголовки."""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin

from georu.encoding import decode_bytes
from georu.models import LinkInfo, Node, Page
from georu.util import word_count

SKIP_TAGS = {"script", "style", "svg", "noscript", "template"}
REGION_TAGS = {"nav", "footer", "aside", "form"}
BLOCK_TAGS = {
    "address",
    "article",
    "blockquote",
    "div",
    "dl",
    "figcaption",
    "figure",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hr",
    "li",
    "main",
    "p",
    "pre",
    "section",
    "table",
    "tr",
    "ul",
    "ol",
    "dd",
    "dt",
}
HEADING = {"h1", "h2", "h3", "h4", "h5", "h6"}
SPA_SHELL = re.compile(
    r"<div[^>]+id=[\"'](?:root|app|__next)[\"'][^>]*>\s*</div>",
    re.IGNORECASE,
)


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.region: list[str] = []
        self.title_parts: list[str] = []
        self.in_title = False
        self.metas: list[dict[str, str]] = []
        self.raw_links: list[dict[str, str]] = []
        self.images: list[dict[str, str]] = []
        self.times: list[str] = []
        self.jsonld_raw: list[str] = []
        self._jsonld: list[str] | None = None
        self.lang = ""
        self.events: list[tuple] = []
        self._anchor: list[str] | None = None
        self._anchor_href = ""
        self._anchor_region = "main"
        self.prompt_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr = {key.lower(): (value or "") for key, value in attrs}
        if tag == "html":
            self.lang = attr.get("lang", "")
        if tag == "meta":
            self.metas.append(attr)
        if tag == "link":
            self.raw_links.append(attr)
        if tag == "img":
            self.images.append({"src": attr.get("src", ""), "alt": attr.get("alt", "")})
        if tag == "time":
            self.times.append(attr.get("datetime", ""))
        if tag == "title":
            self.in_title = True
        if tag == "script" and "ld+json" in attr.get("type", "").lower():
            self._jsonld = []
            return
        if tag in SKIP_TAGS:
            self.skip += 1
            return
        if self.skip or self._jsonld is not None or self.in_title:
            return
        if attr.get("role", "").lower() == "navigation":
            self.region.append("nav")
        if tag in REGION_TAGS:
            self.region.append(tag)
        if tag == "a":
            self._anchor = []
            self._anchor_href = attr.get("href", "")
            if "footer" in self.region:
                self._anchor_region = "footer"
            elif "nav" in self.region:
                self._anchor_region = "nav"
            else:
                self._anchor_region = "main"
        classes = attr.get("class", "").split()
        if self.prompt_depth:
            if tag == "br":
                self.events.append(("data", "\n", bool(self.region)))
            elif tag not in {"img", "hr", "wbr", "input"}:
                self.prompt_depth += 1
            return
        if "prompt" in classes:
            self.events.append(("start", "pre", bool(self.region)))
            self.prompt_depth = 1
            return
        if tag == "br":
            self.events.append(("data", "\n", bool(self.region)))
            return
        if tag in BLOCK_TAGS or tag in HEADING:
            self.events.append(("start", tag, bool(self.region)))

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._jsonld is not None and tag == "script":
            self.jsonld_raw.append("".join(self._jsonld))
            self._jsonld = None
            return
        if tag in SKIP_TAGS and self.skip:
            self.skip -= 1
            return
        if tag == "title":
            self.in_title = False
            return
        if self.skip or self._jsonld is not None:
            return
        if tag == "a" and self._anchor is not None:
            text = re.sub(r"\s+", " ", "".join(self._anchor)).strip()
            self.events.append(("link", self._anchor_href, text, self._anchor_region))
            self._anchor = None
        if self.prompt_depth:
            self.prompt_depth -= 1
            if self.prompt_depth == 0:
                self.events.append(("end", "pre", bool(self.region)))
            return
        if tag in BLOCK_TAGS or tag in HEADING:
            self.events.append(("end", tag, bool(self.region)))
        if self.region and tag in REGION_TAGS and self.region[-1] == tag:
            self.region.pop()
        elif self.region and tag == "div" and self.region[-1] == "nav":
            self.region.pop()

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in {"img", "meta", "link", "br"}:
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self._jsonld is not None:
            self._jsonld.append(data)
            return
        if self.in_title:
            self.title_parts.append(data)
            return
        if self.skip:
            return
        if self._anchor is not None:
            self._anchor.append(data)
        self.events.append(("data", data, bool(self.region)))


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _nodes_from_events(events: list[tuple]) -> tuple[list[Node], str, list[LinkInfo]]:
    nodes: list[Node] = []
    footer_parts: list[str] = []
    links: list[LinkInfo] = []
    buf: list[str] = []
    heading: tuple[int, list[str]] | None = None
    list_stack: list[dict[str, Any]] = []
    in_pre = False
    pre_buf: list[str] = []

    def flush(region: bool) -> None:
        text = _clean("".join(buf))
        buf.clear()
        if not text:
            return
        if region:
            footer_parts.append(text)
            return
        if list_stack:
            list_stack[-1]["buf"].append(text)
            return
        nodes.append(Node("p", text))

    for event in events:
        kind = event[0]
        if kind == "link":
            links.append(LinkInfo(event[1], event[2], event[3] or "main"))
            continue
        if kind == "data":
            data, region = event[1], event[2]
            if in_pre:
                pre_buf.append(data)
            elif heading is not None:
                heading[1].append(data)
            elif list_stack:
                list_stack[-1]["buf"].append(data)
            else:
                buf.append(data)
            continue
        tag = event[1]
        region = event[2]
        if kind == "start":
            if tag in HEADING:
                flush(region)
                heading = (int(tag[1]), [])
                continue
            if tag == "pre":
                flush(region)
                in_pre = True
                pre_buf = []
                continue
            if tag in {"ul", "ol"}:
                flush(region)
                list_stack.append({"ordered": tag == "ol", "items": [], "buf": [], "region": region})
                continue
            if tag == "li" and list_stack and list_stack[-1]["buf"]:
                item = _clean("".join(list_stack[-1]["buf"]))
                list_stack[-1]["buf"] = []
                if item:
                    list_stack[-1]["items"].append(item)
                continue
            flush(region)
            continue
        if tag in HEADING and heading is not None:
            text = _clean("".join(heading[1]))
            heading = None
            if text and not region:
                nodes.append(Node("h", text, level=int(tag[1])))
            elif text and region:
                footer_parts.append(text)
            continue
        if tag == "pre":
            text = _clean("".join(pre_buf))
            in_pre = False
            pre_buf = []
            if text and not region:
                nodes.append(Node("pre", text))
            continue
        if tag == "li" and list_stack:
            item = _clean("".join(list_stack[-1]["buf"]))
            list_stack[-1]["buf"] = []
            if item:
                list_stack[-1]["items"].append(item)
            continue
        if tag in {"ul", "ol"} and list_stack:
            current = list_stack.pop()
            tail = _clean("".join(current["buf"]))
            if tail:
                current["items"].append(tail)
            if current["region"]:
                footer_parts.extend(current["items"])
            elif current["items"]:
                nodes.append(Node("list", " ".join(current["items"]), ordered=current["ordered"], items=list(current["items"])))
            continue
        flush(region)
    if in_pre:
        text = _clean("".join(pre_buf))
        if text:
            nodes.append(Node("pre", text))
    flush(False)
    return nodes, _clean(" ".join(footer_parts)), links


def _meta_map(metas: list[dict[str, str]]) -> dict[str, str]:
    found: dict[str, str] = {}
    for meta in metas:
        key = (meta.get("name") or meta.get("property") or meta.get("http-equiv") or "").lower()
        if key:
            found[key] = meta.get("content", "")
        if meta.get("charset") and "charset" not in found:
            found["charset"] = meta["charset"]
    return found


def _node_text(nodes: list[Node]) -> str:
    parts: list[str] = []
    for node in nodes:
        if node.type == "list":
            parts.append(" ".join(node.items))
        elif node.text:
            parts.append(node.text)
    return _clean(" ".join(parts))


def parse_html(
    requested_url: str,
    final_url: str,
    status: int,
    headers: dict[str, str],
    body: bytes,
    chain: list | None = None,
    error: str | None = None,
    elapsed: float = 0.0,
    allowlist: list[str] | None = None,
    cert_days: int | None = None,
) -> Page:
    content_type = headers.get("content-type", "")
    info = decode_bytes(body, content_type, allowlist)
    html = info["text"]
    collector = _Collector()
    try:
        collector.feed(html)
        collector.close()
    except Exception:
        pass
    nodes, footer, links = _nodes_from_events(collector.events)
    meta = _meta_map(collector.metas)
    canonical = None
    icons: list[str] = []
    for link in collector.raw_links:
        rel = " ".join(link.get("rel", "").lower().split())
        href = link.get("href", "")
        if href and "canonical" in rel.split():
            canonical = urljoin(final_url or requested_url, href)
        if href and ("icon" in rel or "apple-touch-icon" in rel):
            icons.append(urljoin(final_url or requested_url, href))
    base = final_url or requested_url
    absolute: list[LinkInfo] = []
    for link in links:
        href = link.href.strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            absolute.append(LinkInfo(href, link.text, link.region))
        else:
            absolute.append(LinkInfo(urljoin(base, href), link.text, link.region))
    og = {key[3:]: value for key, value in meta.items() if key.startswith("og:")}
    jsonld: list[Any] = []
    errors: list[str] = []
    for raw in collector.jsonld_raw:
        snippet = raw.strip()
        if not snippet:
            continue
        try:
            jsonld.append(json.loads(snippet))
        except json.JSONDecodeError:
            errors.append("jsonld_parse")
    main_text = _node_text(nodes)
    h1 = next((node.text for node in nodes if node.type == "h" and node.level == 1), "")
    return Page(
        requested_url=requested_url,
        final_url=final_url or requested_url,
        status=status,
        headers={key.lower(): value for key, value in headers.items()},
        chain=list(chain or []),
        error=error,
        elapsed=elapsed,
        body=body,
        encoding=info,
        html=html,
        title=_clean("".join(collector.title_parts)),
        description=meta.get("description", ""),
        canonical=canonical,
        robots_meta=meta.get("robots"),
        x_robots=headers.get("x-robots-tag") or headers.get("X-Robots-Tag"),
        viewport=meta.get("viewport"),
        lang=(collector.lang or "").lower(),
        og=og,
        icons=icons,
        jsonld=jsonld,
        jsonld_errors=errors,
        nodes=nodes,
        footer_text=footer,
        links=absolute,
        images=[
            {"src": urljoin(base, image["src"]) if image.get("src") else "", "alt": image.get("alt", "")}
            for image in collector.images
        ],
        times=[item for item in collector.times if item],
        text_main=main_text,
        text_visible=_clean(main_text + " " + footer),
        word_count=word_count(main_text),
        spa_shell=bool(SPA_SHELL.search(html)) and word_count(main_text) < 200,
        h1=h1,
        cert_days_left=cert_days,
    )


def visible_norm(page: Page) -> str:
    from georu.util import normalize_text

    return normalize_text(page.text_visible).casefold()
