"""Цитируемость на русском и классы страниц. Блок C."""

from __future__ import annotations

import re
import statistics
from typing import Any
from urllib.parse import urlsplit

from georu.models import Node, Page
from georu.util import normalize_text, sentences, words

GENERIC_ANCHORS = {
    "читать далее",
    "подробнее",
    "далее",
    "тут",
    "здесь",
    "перейти",
    "read more",
    "click",
}
LABELS = ("что подготовить", "итого", "пример", "частые ошибки", "важно")
LEGAL_HINTS = ("privacy", "politika", "policy", "oferta", "offer", "kontakt", "contacts", "terms")
LEGAL_TITLES = ("политика", "оферта", "контакты")
TOOL_SEGMENTS = {"instrumenty", "servisy", "tools"}


def compile_patterns(raw: dict[str, Any]) -> dict[str, re.Pattern[str]]:
    compiled: dict[str, re.Pattern[str]] = {}
    for name, spec in raw.get("patterns", {}).items():
        flags = re.IGNORECASE
        for flag in spec.get("flags") or []:
            if str(flag).upper() == "MULTILINE":
                flags |= re.MULTILINE
        compiled[name] = re.compile(spec["regex"], flags)
    return compiled


def schema_types(page: Page) -> list[str]:
    found: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        kind = node.get("@type")
        values = kind if isinstance(kind, list) else [kind]
        for value in values:
            if isinstance(value, str) and value not in found:
                found.append(value)
        graph = node.get("@graph")
        if graph is not None:
            walk(graph)
        for value in node.values():
            if isinstance(value, (dict, list)) and value is not graph:
                walk(value)

    for blob in page.jsonld:
        walk(blob)
    return found


def _path(url: str) -> str:
    path = urlsplit(url).path or "/"
    return path if path.startswith("/") else "/" + path


def _content_links(page: Page) -> list:
    return [link for link in page.links if link.region == "main" and link.href and not link.href.startswith("#")]


def _has_faq(page: Page) -> bool:
    for node in page.nodes:
        if node.type == "h" and "част" in node.text.casefold() and "вопрос" in node.text.casefold():
            return True
    return "FAQPage" in schema_types(page)


def _has_steps(page: Page) -> bool:
    for node in page.nodes:
        if node.type == "list" and node.ordered and len(node.items) >= 3:
            return True
        if node.type == "h" and re.search(r"шаг", node.text, re.IGNORECASE):
            return True
    return False


def classify_page(page: Page) -> str:
    path = _path(page.final_url).lower()
    title = page.title.casefold()
    if any(hint in path for hint in LEGAL_HINTS) or any(hint in title for hint in LEGAL_TITLES):
        return "legal"
    if path in {"/", ""}:
        return "home"
    types = schema_types(page)
    page.schema_types = types
    if "Product" in types or "Offer" in types:
        return "product"
    segment = [part for part in path.split("/") if part]
    link_count = len(_content_links(page))
    density = (link_count / page.word_count) if page.word_count else (1.0 if link_count else 0.0)
    hubish = (
        "CollectionPage" in types
        or "ItemList" in types
        or density > 0.15
        or (page.word_count < 200 and link_count >= 10)
    )
    if "HowTo" in types or (_has_steps(page) and page.word_count >= 200):
        return "guide"
    toolish = _has_faq(page) or (bool(segment) and segment[0] in TOOL_SEGMENTS)
    if toolish and not hubish:
        return "tool"
    if hubish:
        return "hub"
    if page.word_count < 200:
        return "thin"
    return "article"


def _hits(pattern: re.Pattern[str] | None, text: str) -> list[str]:
    if pattern is None or not text:
        return []
    return [match.group(0) for match in pattern.finditer(text)]


def _unique(items: list[str]) -> list[str]:
    seen: list[str] = []
    for item in items:
        token = re.sub(r"\s+", " ", item).strip().casefold()
        if token and token not in seen:
            seen.append(token)
    return seen


class Passage:
    def __init__(self, heading: str, level: int, nodes: list[Node]):
        self.heading = heading
        self.level = level
        self.nodes = nodes
        self.text = _passage_text(heading, nodes)

    @property
    def word_count(self) -> int:
        return len(words(self.text))


def _passage_text(heading: str, nodes: list[Node]) -> str:
    parts = [heading] if heading else []
    for node in nodes:
        if node.type == "list":
            parts.extend(node.items)
        elif node.text:
            parts.append(node.text)
    return normalize_text(" ".join(part for part in parts if part))


def passages_of(page: Page, long_at: int = 250, chunk: int = 220, merge_below: int = 40) -> list[Passage]:
    raw: list[Passage] = []
    heading = ""
    level = 1
    bucket: list[Node] = []

    def flush() -> None:
        nonlocal bucket
        if heading or bucket:
            raw.append(Passage(heading, level, bucket))
        bucket = []

    for node in page.nodes:
        if node.type == "h" and node.level in {2, 3}:
            flush()
            heading = node.text
            level = node.level
            continue
        if node.type == "h" and node.level == 1 and not heading and not bucket:
            heading = node.text
            level = 1
            continue
        bucket.append(node)
    flush()
    split: list[Passage] = []
    for passage in raw:
        pieces = _nodes_for_split(passage.nodes, chunk)
        if passage.word_count <= long_at:
            split.append(passage)
            continue
        current: list[Node] = []
        count = len(words(passage.heading)) if passage.heading else 0
        for node in pieces:
            extra = _node_words(node)
            if current and count + extra > chunk:
                split.append(Passage(passage.heading, passage.level, current))
                current = [node]
                count = (len(words(passage.heading)) if passage.heading else 0) + extra
            else:
                current.append(node)
                count += extra
        if current:
            split.append(Passage(passage.heading, passage.level, current))
    merged: list[Passage] = []
    for passage in split:
        list_only = (
            len(passage.nodes) == 1
            and passage.nodes[0].type == "list"
            and len(passage.nodes[0].items) >= 3
        )
        if merged and passage.word_count < merge_below and not list_only:
            previous = merged[-1]
            merged[-1] = Passage(previous.heading, previous.level, previous.nodes + passage.nodes)
        else:
            merged.append(passage)
    return [item for item in merged if item.word_count > 0]


def _nodes_for_split(nodes: list[Node], chunk: int) -> list[Node]:
    pieces: list[Node] = []
    for node in nodes:
        if node.type != "list" or _node_words(node) <= chunk:
            pieces.append(node)
            continue
        groups: list[Node] = []
        group: list[str] = []
        count = 0
        for item in node.items:
            extra = len(words(item))
            if group and count + extra > chunk:
                groups.append(Node("list", " ".join(group), ordered=node.ordered, items=list(group)))
                group = [item]
                count = extra
            else:
                group.append(item)
                count += extra
        if group:
            groups.append(Node("list", " ".join(group), ordered=node.ordered, items=list(group)))
        pieces.extend(_balance_lists(groups, chunk))
    return pieces


def _balance_lists(pieces: list[Node], chunk: int) -> list[Node]:
    """Хвост из 1–2 пунктов не теряет балл структуры, если предыдущий список может отдать пункты."""
    if len(pieces) < 2:
        return pieces
    previous, tail = pieces[-2], pieces[-1]
    if previous.type != "list" or tail.type != "list" or previous.ordered != tail.ordered:
        return pieces
    if len(tail.items) >= 3 or len(previous.items) < 4:
        return pieces
    while len(tail.items) < 3 and len(previous.items) > 3:
        moved = previous.items[-1]
        extra = len(words(moved))
        if _node_words(tail) + extra > chunk:
            break
        previous.items.pop()
        tail.items.insert(0, moved)
    previous.text = " ".join(previous.items)
    tail.text = " ".join(tail.items)
    return pieces


def _node_words(node: Node) -> int:
    if node.type == "list":
        return len(words(" ".join(node.items)))
    return len(words(node.text))


_LATIN_SKIP = {
    "html",
    "css",
    "json",
    "api",
    "url",
    "seo",
    "geo",
    "gpt",
    "pdf",
    "csv",
    "xml",
    "http",
    "https",
}


def _named_entities(text: str, patterns: dict[str, re.Pattern[str]]) -> int:
    found: set[str] = set()
    for match in re.finditer(r"\b[А-ЯЁ]{2,6}\b", text):
        found.add(match.group(0))
    for match in _hits(patterns.get("law"), text):
        found.add(match.casefold())
    for sentence in sentences(text):
        tokens = words(sentence)
        for index, token in enumerate(tokens):
            if index == 0:
                continue
            bare = token.strip("«»\"'().,:;")
            if len(bare) < 3 or not bare[0].isupper():
                continue
            if bare.casefold() in _LATIN_SKIP:
                continue
            if re.match(r"[А-ЯЁ]", bare) or re.match(r"[A-Z][A-Za-z]{2,}$", bare):
                found.add(bare)
    return len(found)


def _clarity(text: str) -> float:
    parts = sentences(text)
    if not parts:
        return 0.0
    good = 0
    for sentence in parts:
        count = len(words(sentence))
        if 6 <= count <= 28:
            good += 1
    ratio = good / len(parts)
    if ratio <= 0.3:
        return 0.0
    if ratio >= 0.6:
        return 5.0
    return 5.0 * (ratio - 0.3) / 0.3


def score_passage(
    passage: Passage,
    patterns: dict[str, re.Pattern[str]],
    year: int,
    authoritative: set[str],
    own_hosts: set[str],
    links: list[str],
) -> dict[str, Any]:
    text = passage.text
    body = text
    if passage.heading and text.startswith(passage.heading):
        body = text[len(passage.heading) :].strip()
    first_words = words(body or text)[:60]
    first = " ".join(first_words)
    first_sentence = sentences(body or text)[:1]
    first_sentence_text = first_sentence[0] if first_sentence else ""

    def any_hit(names: list[str], sample: str) -> bool:
        return any(_hits(patterns.get(name), sample) for name in names)

    k1 = 0.0
    if any_hit(["def_dash", "def_verb", "def_under", "def_rephrase", "unit_num", "money", "date_long", "date_num", "law"], first):
        k1 += 8
    if any_hit(["def_dash", "def_verb", "def_under", "def_rephrase"], text):
        k1 += 7
    heading_norm = normalize_text(passage.heading)
    if patterns.get("q_head") and patterns["q_head"].search(heading_norm) and not _hits(patterns.get("fluff"), first_sentence_text):
        k1 += 5
    k1 += _clarity(body or text)
    fluff = len(_hits(patterns.get("fluff"), text))
    k1 = max(0.0, min(25.0, k1) - min(10, fluff * 5))

    count = passage.word_count
    k2 = 0.0
    if 60 <= count <= 220:
        k2 += 8
    elif 40 <= count <= 59 or 221 <= count <= 300:
        k2 += 4
    anaphor = bool(_hits(patterns.get("anaphor_start"), first_sentence_text))
    backref = bool(_hits(patterns.get("backref"), text))
    if anaphor and backref:
        k2 += 0
    elif anaphor or backref:
        k2 += 3
    else:
        k2 += 6
    entities = _named_entities(body or text, patterns)
    if entities >= 3:
        k2 += 6
    elif entities == 2:
        k2 += 4
    elif entities == 1:
        k2 += 2

    k3 = 0.0
    list_items = sum(len(node.items) for node in passage.nodes if node.type == "list")
    has_long_list = any(node.type == "list" and len(node.items) >= 3 for node in passage.nodes)
    steps = len(_hits(patterns.get("step"), text))
    if has_long_list or steps >= 3 or list_items >= 3:
        k3 += 6
    if any(node.type == "table" for node in passage.nodes):
        k3 += 4
    if passage.level in {2, 3}:
        k3 += 3
    lowered = text.casefold()
    if any(label in lowered for label in LABELS):
        k3 += 2

    fact_pool: list[str] = []
    for name in ("money", "pct", "date_long", "date_num", "law", "unit_num"):
        fact_pool.extend(_hits(patterns.get(name), text))
    for match in re.finditer(r"\b(20\d{2})\b", text):
        value = int(match.group(1))
        if year - 3 <= value <= year + 1:
            fact_pool.append(match.group(1))
    facts = _unique(fact_pool)
    density = (len(facts) * 100 / count) if count else 0.0
    k4 = 20.0 * min(1.0, density / 2.5)
    vague = len(_hits(patterns.get("vague_qty"), text))
    if vague >= 3 and not facts:
        k4 = max(0.0, k4 - 4)

    k5 = 0.0
    if _hits(patterns.get("src"), text) or _hits(patterns.get("law"), text):
        k5 += 5
    external_auth = False
    external_other = False
    for href in links:
        host = (urlsplit(href).hostname or "").lower()
        if not host or host in own_hosts or host.startswith("www.") and host[4:] in own_hosts:
            continue
        if _is_authoritative(host, authoritative):
            external_auth = True
        else:
            external_other = True
    if external_auth:
        k5 += 5
    elif external_other:
        k5 += 2
    k5 = min(10.0, k5)

    k6 = 0.0
    if _hits(patterns.get("exp"), text):
        k6 += 4
    if _hits(patterns.get("ex"), text) and facts:
        k6 += 3
    own_artifact = any(node.type == "pre" for node in passage.nodes) or any(
        node.type == "img" or False for node in passage.nodes
    )
    if any(node.alt and len(node.alt) > 8 for node in passage.nodes):
        own_artifact = True
    if own_artifact:
        k6 += 3
    total = max(0.0, min(100.0, k1 + k2 + k3 + k4 + k5 + k6))
    return {
        "score": round(total, 2),
        "letter": _letter(total),
        "parts": {"K1": round(k1, 2), "K2": round(k2, 2), "K3": round(k3, 2), "K4": round(k4, 2), "K5": round(k5, 2), "K6": round(k6, 2)},
        "words": count,
        "heading": passage.heading,
    }


def _letter(score: float) -> str:
    if score >= 80:
        return "A"
    if score >= 65:
        return "B"
    if score >= 50:
        return "C"
    if score >= 35:
        return "D"
    return "F"


def _is_authoritative(host: str, domains: set[str]) -> bool:
    host = host.lower()
    if host.startswith("www."):
        host = host[4:]
    for domain in domains:
        if host == domain or host.endswith("." + domain):
            return True
    return False


def _first_screen(page: Page, patterns: dict[str, re.Pattern[str]], limit: int) -> bool:
    sample = " ".join(words(normalize_text(page.text_main))[:limit])
    names = ["def_dash", "def_verb", "def_under", "def_rephrase", "money", "pct", "date_long", "date_num", "law", "unit_num"]
    return any(_hits(patterns.get(name), sample) for name in names)


def hub_score(page: Page, pages_descriptions: set[str]) -> float:
    intro = ""
    for node in page.nodes:
        if node.type == "h":
            continue
        intro = node.text if node.type != "list" else " ".join(node.items)
        if intro:
            break
    earned = 0.0
    possible = 85.0
    if len(words(intro)) >= 40:
        earned += 30
    links = _content_links(page)
    if links:
        generic = 0
        for link in links:
            if link.text.casefold().strip() in GENERIC_ANCHORS or len(link.text) < 8:
                generic += 1
        if generic / len(links) < 0.35:
            earned += 25
    elif page.word_count >= 40:
        earned += 25
    if len(links) <= 100:
        earned += 15
    description = (page.description or "").strip()
    if description and description not in pages_descriptions:
        earned += 15
    return round(100.0 * earned / possible, 2)


def score_page(
    page: Page,
    patterns: dict[str, re.Pattern[str]],
    year: int,
    authoritative: set[str],
    own_hosts: set[str],
    weights: dict[str, Any],
    descriptions: set[str],
) -> dict[str, Any]:
    kind = page.page_class or classify_page(page)
    page.page_class = kind
    cite_cfg = weights.get("cite") or {}
    if page.encoding.get("cyr_ratio", 1) < 0.6 and page.word_count > 40:
        return {"class": kind, "score": None, "skipped_lang": True, "passages": [], "thin": False}
    if kind == "legal":
        return {"class": kind, "score": None, "excluded": True, "passages": [], "thin": False}
    if kind in {"hub", "home"}:
        score = hub_score(page, descriptions)
        if kind == "home":
            brand = page.h1 or page.title
            if brand and brand.casefold() not in (page.title + " " + page.h1).casefold():
                score = round(score * 0.85, 2)
        return {"class": kind, "score": score, "passages": [], "thin": False, "hub": True}
    items = passages_of(
        page,
        int(cite_cfg.get("long_passage_words", 250)),
        int(cite_cfg.get("chunk_words", 220)),
        int(cite_cfg.get("merge_below", 40)),
    )
    link_hrefs = [link.href for link in page.links if link.region == "main"]
    scored = [score_passage(item, patterns, year, authoritative, own_hosts, link_hrefs) for item in items]
    if not scored:
        cite = 0.0
    else:
        values = sorted((item["score"] for item in scored), reverse=True)
        best = values[:3]
        best_mean = sum(best) / len(best)
        median = statistics.median(values)
        screen = 100.0 if _first_screen(page, patterns, int(cite_cfg.get("first_screen_words", 120))) else 0.0
        cite = 0.5 * best_mean + 0.3 * median + 0.2 * screen
    thin = kind == "thin" or (page.word_count < 200 and kind not in {"hub", "home"})
    cap = float(cite_cfg.get("thin_cap", 45))
    if thin:
        cite = min(cite, cap)
        page.thin = True
    return {
        "class": kind,
        "score": round(cite, 2),
        "passages": scored,
        "thin": thin,
        "first_screen": _first_screen(page, patterns, int(cite_cfg.get("first_screen_words", 120))),
    }


CLASS_WEIGHT = {
    "guide": 1.0,
    "article": 1.0,
    "tool": 1.0,
    "product": 0.7,
    "hub": 0.3,
    "home": 0.3,
    "thin": 1.0,
}


def aggregate_cite(page_scores: list[dict[str, Any]]) -> tuple[float | None, float]:
    total_w = 0.0
    total = 0.0
    for item in page_scores:
        if item.get("score") is None:
            continue
        weight = CLASS_WEIGHT.get(item["class"], 1.0)
        total += weight * float(item["score"])
        total_w += weight
    if total_w == 0:
        return None, 0.0
    return round(total / total_w, 2), 1.0
