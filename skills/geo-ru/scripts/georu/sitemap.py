"""Разбор sitemap: URL, индексы, gzip, запрет DTD и внешних сущностей."""

from __future__ import annotations

import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass, field

MAX_URLS = 50000
MAX_BYTES = 50 * 1024 * 1024
MAX_GZIP_RATIO = 100
MAX_INDEX_DEPTH = 3


@dataclass
class SitemapEntry:
    loc: str
    lastmod: str = ""


@dataclass
class SitemapFile:
    url: str
    kind: str
    entries: list[SitemapEntry] = field(default_factory=list)
    children: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def gunzip_limited(data: bytes, limit: int = MAX_BYTES) -> bytes:
    try:
        decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
        out = decompressor.decompress(data, limit + 1)
    except zlib.error as exc:
        raise ValueError("gzip_bomb") from exc
    if len(out) > limit or decompressor.unconsumed_tail:
        raise ValueError("too_large")
    if data and len(out) > MAX_GZIP_RATIO * max(len(data), 1):
        raise ValueError("gzip_bomb")
    return out


def _unsafe_xml(text: str) -> str | None:
    lowered = text.lower()
    if "<!doctype" in lowered or "<!entity" in lowered or "<!element" in lowered:
        return "dtd_or_entity"
    return None


def parse_sitemap(payload: bytes, url: str = "", gzip_name: bool = False) -> SitemapFile:
    result = SitemapFile(url=url, kind="urlset")
    raw = payload
    name = url.lower()
    if gzip_name or name.endswith(".gz") or payload[:2] == b"\x1f\x8b":
        try:
            raw = gunzip_limited(payload)
        except ValueError as exc:
            result.errors.append(str(exc))
            return result
    if len(raw) > MAX_BYTES:
        result.errors.append("too_large")
        result.warnings.append("файл sitemap больше 50 МБ")
        return result
    if name.endswith(".txt") or (b"<" not in raw[:200] and b"http" in raw[:20]):
        result.kind = "text"
        for line in raw.decode("utf-8", errors="replace").splitlines():
            item = line.strip()
            if item:
                result.entries.append(SitemapEntry(item))
        _limit(result)
        return result
    text = raw.decode("utf-8", errors="replace")
    unsafe = _unsafe_xml(text)
    if unsafe:
        result.errors.append(unsafe)
        return result
    if raw.startswith(b"\xef\xbb\xbf"):
        text = raw.decode("utf-8-sig", errors="replace")
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        result.errors.append("xml_parse")
        return result
    tag = root.tag.rsplit("}", 1)[-1]
    if tag == "sitemapindex":
        result.kind = "index"
        for node in root:
            if node.tag.rsplit("}", 1)[-1] != "sitemap":
                continue
            loc = _child_text(node, "loc")
            if loc:
                result.children.append(loc)
        return result
    for node in root:
        if node.tag.rsplit("}", 1)[-1] != "url":
            continue
        loc = _child_text(node, "loc")
        if not loc:
            continue
        result.entries.append(SitemapEntry(loc, _child_text(node, "lastmod")))
    _limit(result)
    return result


def _child_text(node: ET.Element, name: str) -> str:
    for child in node:
        if child.tag.rsplit("}", 1)[-1] == name and child.text:
            return child.text.strip()
    return ""


def _limit(result: SitemapFile) -> None:
    if len(result.entries) > MAX_URLS:
        result.warnings.append("в одном файле больше 50 000 URL, это нарушение протокола sitemap")
        result.entries = result.entries[:MAX_URLS]


def expand_entries(root_files: list[SitemapFile], loader, depth: int = 1) -> tuple[list[SitemapEntry], list[str]]:
    """Рекурсивно раскрывает индексы. loader(url) -> SitemapFile."""
    found: list[SitemapEntry] = []
    notes: list[str] = []
    seen: set[str] = set()

    def walk(file: SitemapFile, level: int) -> None:
        notes.extend(file.errors)
        notes.extend(file.warnings)
        if file.kind == "index":
            if level >= MAX_INDEX_DEPTH:
                notes.append("глубина индекса sitemap больше 3: %s" % file.url)
                return
            for child in file.children:
                if child in seen:
                    continue
                seen.add(child)
                try:
                    nested = loader(child)
                except Exception as exc:  # noqa: BLE001 — граница загрузчика, ошибка становится пометкой
                    notes.append("не прочитан %s: %s" % (child, exc))
                    continue
                walk(nested, level + 1)
            return
        found.extend(file.entries)

    for file in root_files:
        walk(file, depth)
    return found, notes
