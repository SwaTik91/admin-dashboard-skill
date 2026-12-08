"""Байты, затем кодировка, затем текст. Проверка B1."""

from __future__ import annotations

import re
from typing import Any

MOJIBAKE = (
    re.compile(r"(?:Ð.|Ñ.){3,}"),
    re.compile(r"(?:Р[°-ё]|С[Ђ-џ]){3,}"),
    re.compile("\ufffd{2,}"),
)
META_CHARSET = re.compile(
    rb"<meta[^>]{0,200}?charset\s*=\s*[\"']?\s*([A-Za-z0-9._\-]+)",
    re.IGNORECASE,
)
META_HTTP = re.compile(
    rb"<meta[^>]{0,240}?http-equiv\s*=\s*[\"']content-type[\"'][^>]{0,200}?charset\s*=\s*([A-Za-z0-9._\-]+)",
    re.IGNORECASE,
)
CONTENT_TYPE_CHARSET = re.compile(r"charset\s*=\s*\"?([^\"';\s]+)", re.IGNORECASE)
MIXED_SCRIPT = re.compile(r"\b(?=\w*[а-я])(?=\w*[a-z])\w+", re.IGNORECASE)
CYR_COMMON = set("оеаинтсрвлк")
LEGACY = ("cp1251", "koi8-r", "cp866")


def charset_from_header(content_type: str | None) -> str | None:
    if not content_type:
        return None
    match = CONTENT_TYPE_CHARSET.search(content_type)
    if not match:
        return None
    return match.group(1).strip().lower()


def _bom(data: bytes) -> str | None:
    if data.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    return None


def _meta(data: bytes) -> tuple[str | None, int | None]:
    window = data[:4096]
    for pattern in (META_CHARSET, META_HTTP):
        match = pattern.search(window)
        if match:
            name = match.group(1).decode("ascii", errors="ignore").lower()
            return name or None, match.start()
    return None, None


def _strict(data: bytes, encoding: str) -> str | None:
    try:
        return data.decode(encoding)
    except (LookupError, UnicodeError):
        return None


def _cyr_ratio(text: str) -> float:
    letters = [char for char in text.lower() if char.isalpha()]
    if not letters:
        return 0.0
    cyr = [char for char in letters if ("а" <= char <= "я") or char == "ё"]
    return len(cyr) / len(letters)


def _freq_score(text: str) -> float:
    letters = [char for char in text.lower() if ("а" <= char <= "я") or char == "ё"]
    if not letters:
        return 0.0
    common = sum(1 for char in letters if char in CYR_COMMON)
    return common / len(letters)


def _legacy_candidate(data: bytes) -> tuple[str | None, str | None]:
    best_name = None
    best_text = None
    best_score = -1.0
    for name in LEGACY:
        text = _strict(data, name)
        if text is None:
            continue
        ratio = _cyr_ratio(text)
        if ratio < 0.85:
            continue
        score = _freq_score(text)
        if score > best_score:
            best_name = name
            best_text = text
            best_score = score
    return best_name, best_text


def _repair(text: str) -> str | None:
    for source in ("latin-1", "cp1252", "cp1251"):
        try:
            repaired = text.encode(source).decode("utf-8")
        except (UnicodeError, LookupError):
            continue
        if not any(pattern.search(repaired) for pattern in MOJIBAKE):
            if _cyr_ratio(repaired) >= 0.5 or "больничн" in repaired.lower():
                return source
    return None


def decode_bytes(data: bytes, content_type: str | None, allowlist: list[str] | None = None) -> dict[str, Any]:
    """Строгий порядок из раздела 5.2 спецификации."""
    header_charset = charset_from_header(content_type)
    meta_charset, meta_pos = _meta(data)
    bom = _bom(data)
    notes: list[str] = []
    header_failed = False
    text: str | None = None
    chosen = ""

    if bom:
        text = _strict(data, bom)
        chosen = bom
    elif header_charset:
        text = _strict(data, header_charset)
        if text is None:
            header_failed = True
            notes.append("header_charset_failed")
        else:
            chosen = header_charset
    elif meta_charset:
        text = _strict(data, meta_charset)
        if text is not None:
            chosen = meta_charset

    if text is None:
        utf8 = _strict(data, "utf-8")
        if utf8 is not None:
            text = utf8
            chosen = "utf-8"
        else:
            legacy_name, legacy_text = _legacy_candidate(data)
            if legacy_text is not None and legacy_name is not None:
                text = legacy_text
                chosen = legacy_name
            else:
                text = data.decode("utf-8", errors="replace")
                chosen = "encoding_uncertain"
                notes.append("encoding_uncertain")

    mojibake = [pattern.pattern for pattern in MOJIBAKE if pattern.search(text)]
    repaired_as = None
    if mojibake:
        repaired_as = _repair(text)
        if repaired_as:
            notes.append("repaired:" + repaired_as)

    mixed = _mixed_words(text, allowlist or [])
    meta_late = meta_pos is not None and meta_pos > 1024
    header_has = bool(header_charset)
    contradict = bool(
        header_charset
        and meta_charset
        and header_charset.replace("utf-8-sig", "utf-8") != meta_charset.replace("utf-8-sig", "utf-8")
        and not header_failed
    )
    strict_utf8 = _strict(data, "utf-8") is not None or chosen in ("utf-8", "utf-8-sig")
    return {
        "text": text,
        "encoding": chosen,
        "header_charset": header_charset,
        "meta_charset": meta_charset,
        "meta_pos": meta_pos,
        "meta_late": meta_late,
        "header_failed": header_failed,
        "contradict": contradict,
        "mojibake": mojibake,
        "repaired_as": repaired_as,
        "mixed_script": mixed[:20],
        "strict_utf8": strict_utf8,
        "uncertain": chosen == "encoding_uncertain",
        "notes": notes,
        "cyr_ratio": round(_cyr_ratio(text), 4),
    }


def _mixed_words(text: str, allowlist: list[str]) -> list[str]:
    allowed = {item.casefold() for item in allowlist}
    found: list[str] = []
    for match in MIXED_SCRIPT.finditer(text):
        word = match.group(0)
        if word.casefold() in allowed:
            continue
        if word not in found:
            found.append(word)
    return found


def b1_page_score(info: dict[str, Any], content_type: str | None) -> tuple[float, list[str]]:
    """100 баллов B1 для одной страницы text/html. Возвращает долю 0..1 и коды."""
    is_html = content_type is None or "html" in content_type.lower() or content_type.lower().startswith("text/")
    if not is_html:
        return 1.0, []
    points = 0
    codes: list[str] = []
    if info.get("header_charset"):
        points += 25
    else:
        codes.append("no_header_charset")
    if not info.get("contradict") and not info.get("header_failed"):
        points += 15
    else:
        codes.append("charset_conflict")
    if info.get("meta_charset") and not info.get("meta_late"):
        points += 10
    elif info.get("meta_charset") and info.get("meta_late"):
        codes.append("meta_charset_late")
    else:
        codes.append("no_meta_charset")
    if info.get("strict_utf8") and not info.get("uncertain"):
        points += 20
    else:
        codes.append("utf8_failed")
    if not info.get("mojibake"):
        points += 20
    else:
        codes.append("mojibake")
    if not info.get("mixed_script"):
        points += 10
    else:
        codes.append("mixed_script")
    return points / 100.0, codes
