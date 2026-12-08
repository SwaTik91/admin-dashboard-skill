"""Минимальный разбор YAML для файлов data/*.yaml.

Поддерживается подмножество: отступы пробелами, словари, списки,
скаляры, комментарии, одинарные и двойные кавычки. Якоря, теги и
многострочные блоки не используются в данных скилла.
"""

from __future__ import annotations

import re
from typing import Any


def loads(text: str) -> Any:
    lines: list[tuple[int, str]] = []
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        content = _strip_comment(raw.strip())
        if not content:
            continue
        lines.append((indent, content))
    if not lines:
        return None
    value, index = _parse_block(lines, 0, lines[0][0])
    if index != len(lines):
        raise ValueError("лишние строки YAML на позиции %s" % index)
    return value


def _strip_comment(line: str) -> str:
    out: list[str] = []
    quote: str | None = None
    i = 0
    while i < len(line):
        char = line[i]
        if quote:
            out.append(char)
            if char == quote:
                if quote == "'" and i + 1 < len(line) and line[i + 1] == "'":
                    out.append("'")
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if char in ("'", '"'):
            quote = char
            out.append(char)
        elif char == "#":
            break
        else:
            out.append(char)
        i += 1
    return "".join(out).rstrip()


def _parse_block(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[Any, int]:
    if index >= len(lines):
        return None, index
    if lines[index][0] != indent:
        return None, index
    if lines[index][1].startswith("- "):
        return _parse_list(lines, index, indent)
    return _parse_map(lines, index, indent)


def _parse_list(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[list[Any], int]:
    items: list[Any] = []
    while index < len(lines) and lines[index][0] == indent and lines[index][1].startswith("- "):
        payload = lines[index][1][2:].strip()
        index += 1
        if payload == "":
            child, index = _parse_block(lines, index, _next_indent(lines, index, indent))
            items.append(child)
            continue
        key, sep, rest = _split_key(payload)
        if sep and rest == "":
            node: dict[str, Any] = {}
            child_indent = _next_indent(lines, index, indent)
            if index < len(lines) and lines[index][0] > indent:
                child, index = _parse_block(lines, index, child_indent)
                node[key] = child
            else:
                node[key] = None
            items.append(node)
            continue
        if sep and rest != "":
            node = {key: _scalar(rest)}
            if index < len(lines) and lines[index][0] > indent:
                extra, index = _parse_map(lines, index, lines[index][0])
                if isinstance(extra, dict):
                    node.update(extra)
            items.append(node)
            continue
        items.append(_scalar(payload))
    return items, index


def _parse_map(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[dict[str, Any], int]:
    mapping: dict[str, Any] = {}
    while index < len(lines) and lines[index][0] == indent and not lines[index][1].startswith("- "):
        key, sep, rest = _split_key(lines[index][1])
        if not sep:
            raise ValueError("ожидался ключ YAML: %s" % lines[index][1])
        index += 1
        if rest == "":
            if index < len(lines) and lines[index][0] > indent:
                child, index = _parse_block(lines, index, lines[index][0])
                mapping[key] = child
            else:
                mapping[key] = None
        else:
            mapping[key] = _scalar(rest)
    return mapping, index


def _next_indent(lines: list[tuple[int, str]], index: int, indent: int) -> int:
    if index < len(lines) and lines[index][0] > indent:
        return lines[index][0]
    return indent + 2


def _split_key(text: str) -> tuple[str, bool, str]:
    if text.startswith(("'", '"')):
        return text, False, ""
    in_quote: str | None = None
    for i, char in enumerate(text):
        if in_quote:
            if char == in_quote:
                in_quote = None
            continue
        if char in ("'", '"'):
            in_quote = char
            continue
        if char == ":":
            rest = text[i + 1 :].strip()
            return text[:i].strip(), True, rest
    return text, False, ""


def _scalar(text: str) -> Any:
    value = text.strip()
    if value in ("", "null", "Null", "NULL", "~"):
        return None
    if value in ("true", "True", "TRUE"):
        return True
    if value in ("false", "False", "FALSE"):
        return False
    if len(value) >= 2 and value[0] == "'" and value[-1] == "'":
        return value[1:-1].replace("''", "'")
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        body = value[1:-1]
        body = body.replace(r"\\", "\x00")
        body = (
            body.replace(r"\n", "\n")
            .replace(r"\t", "\t")
            .replace(r"\"", '"')
            .replace("\x00", "\\")
        )
        return body
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    if re.fullmatch(r"-?\d+\.\d+", value):
        return float(value)
    return value
