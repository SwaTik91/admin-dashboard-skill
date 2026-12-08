"""Общие функции без сети и без чтения окружения."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from georu.yamlutil import loads

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def load_yaml(name: str) -> Any:
    path = DATA / name
    return loads(path.read_text(encoding="utf-8"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def stamp(moment: datetime | None = None) -> str:
    current = moment or utc_now()
    return current.strftime("%Y-%m-%d-%H%M")


def iso(moment: datetime | None = None) -> str:
    current = moment or utc_now()
    return current.strftime("%Y-%m-%dT%H:%M:%SZ")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def fmt_score(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def host_of(url: str) -> str:
    parts = urlsplit(url)
    host = parts.hostname or ""
    if host.isascii():
        return host.lower()
    return host.encode("idna").decode("ascii").lower()


def same_site(left: str, right: str) -> bool:
    a = host_of(left) if "://" in left else left.lower()
    b = host_of(right) if "://" in right else right.lower()
    if a == b:
        return True
    return a == "www." + b or b == "www." + a


def site_hosts(url: str) -> set[str]:
    host = host_of(url)
    hosts = {host}
    if host.startswith("www."):
        hosts.add(host[4:])
    else:
        hosts.add("www." + host)
    return hosts


def normalize_text(text: str) -> str:
    value = unicodedata.normalize("NFC", text)
    for char in ("\u00a0", "\u202f", "\u2009"):
        value = value.replace(char, " ")
    value = value.replace("ё", "е").replace("Ё", "Е")
    value = value.replace("–", "—").replace("−", "—")
    value = re.sub(r"[ \t]+", " ", value)
    return value


def words(text: str) -> list[str]:
    return [part for part in re.split(r"\s+", text.strip()) if part]


def word_count(text: str) -> int:
    return len(words(text))


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [part for part in parts if part]


def quote_fragment(text: str, limit: int = 240) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) > limit:
        compact = compact[: limit - 1].rstrip() + "…"
    return compact


def label_for(score: float) -> str:
    if score >= 85:
        return "отлично"
    if score >= 70:
        return "хорошо"
    if score >= 50:
        return "средне"
    if score >= 30:
        return "слабо"
    return "критично"


def confidence_label(value: float) -> str:
    if value >= 0.8:
        return "high"
    if value >= 0.5:
        return "medium"
    return "low"


def effort_cost(effort: str) -> int:
    return {"S": 1, "M": 2, "L": 4}.get(effort, 2)


def severity_from_points(points: float, code: str, explicit: str | None = None) -> str:
    """Серьёзность по баллам индекса, с потолком для явно заданных кодов."""
    if explicit:
        return explicit
    if code == "A7":
        return "low"
    if code == "A2-LATENT-RISK":
        return "info"
    if points >= 3:
        return "critical"
    if points >= 1.5:
        return "high"
    if points >= 0.5:
        return "medium"
    if points > 0:
        return "low"
    return "info"


def redact(text: str, secrets: list[str]) -> str:
    cleaned = text
    for secret in secrets:
        if secret:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned
