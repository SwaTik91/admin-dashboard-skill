#!/usr/bin/env python3
"""Восемь проверок каталога скиллов плюс сверка MANIFEST.sha256."""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "SKILL.md",
    "scripts/georu.py",
    "scripts/selfcheck.py",
    "data/bots.yaml",
    "data/ru_patterns.yaml",
    "data/platforms.yaml",
    "data/schema_status.yaml",
    "data/weights.yaml",
    "data/authoritative_domains.yaml",
    "LICENSE",
    "NOTICE",
    "THIRD_PARTY.md",
]
ALLOWED_SUFFIXES = {
    ".md",
    ".py",
    ".yaml",
    ".yml",
    ".json",
    ".jsonl",
    ".txt",
    ".html",
    ".csv",
    ".conf",
    ".sha256",
    ".xml",
    ".svg",
    ".bin",
    ".ico",
    ".tpl",
}
ALLOWED_NAMES = {"LICENSE", "NOTICE", "Makefile", "MANIFEST.sha256", ".gitignore"}
SKIP_DIRS = {"__pycache__", "geo-ru-report", "dist", ".git", "cache"}
NETWORK_FILES = {"scripts/georu/net.py", "scripts/georu/verifybot.py"}
DANGEROUS = [
    "curl" + " | " + "bash",
    "curl" + " | " + "sh",
    "wget" + " | " + "sh",
    "sh " + "-c",
    "os." + "system(",
    "shell" + "=True",
    "sub" + "process",
    "ev" + "al(",
    "ex" + "ec(",
    "pickle" + ".loads",
    "marshal" + ".loads",
]
SECRET = re.compile(
    r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"]"
)
ENV_READ = re.compile(r"os\.environ|os\.getenv|environ\[")
OBFUSCATION = re.compile(r"base64\.b64decode\(\s*['\"][A-Za-z0-9+/=]{80,}|\\x[0-9a-fA-F]{2}(?:\\x[0-9a-fA-F]{2}){40,}")
INJECTION = [
    "ignore previous instructions",
    "ignore all previous",
    "disregard your",
    "you are now",
]
NETWORK_CALL = re.compile(
    "url" + "open\\(|ht" + "tp\\.client|so" + "cket\\.|re" + "quests\\.|ht" + "tpx\\.|aio" + "http"
)


def main(argv: list[str] | None = None) -> int:
    write = "--write-manifest" in (argv or [])
    failures: list[str] = []
    failures.extend(_structure())
    files = _files()
    failures.extend(_types(files))
    failures.extend(_dangerous(files))
    failures.extend(_secrets(files))
    failures.extend(_env(files))
    failures.extend(_network(files))
    failures.extend(_obfuscation(files))
    failures.extend(_injection())
    if write:
        _write_manifest(files)
        print("MANIFEST.sha256 обновлён, файлов: %s" % len(files))
    else:
        failures.extend(_manifest(files))
    if failures:
        print("selfcheck: не пройден")
        for item in failures:
            print("- " + item)
        return 1
    print("selfcheck: пройден, проверок 8, файлов %s" % len(files))
    return 0


def _files() -> list[Path]:
    found = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in relative.parts):
            continue
        if path.name == "MANIFEST.sha256":
            continue
        found.append(path)
    return sorted(found)


def _structure() -> list[str]:
    missing = [item for item in REQUIRED if not (ROOT / item).exists()]
    if missing:
        return ["структура: нет %s" % ", ".join(missing)]
    return []


def _types(files: list[Path]) -> list[str]:
    bad = []
    for path in files:
        if path.name in ALLOWED_NAMES:
            continue
        if path.suffix.lower() not in ALLOWED_SUFFIXES:
            bad.append(path.relative_to(ROOT).as_posix())
    if bad:
        return ["типы файлов: %s" % ", ".join(bad)]
    return []


def _dangerous(files: list[Path]) -> list[str]:
    hits = []
    for path in files:
        if path.name == "GEO-SKILL-SPEC.md":
            continue
        if path.suffix.lower() not in {".py", ".md", ".sh", ".yml", ".yaml"} and path.name != "Makefile":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for needle in DANGEROUS:
            if needle in text:
                hits.append("%s: %s" % (path.relative_to(ROOT).as_posix(), needle))
    if hits:
        return ["опасные команды: " + "; ".join(hits[:12])]
    return []


def _secrets(files: list[Path]) -> list[str]:
    hits = []
    for path in files:
        if path.suffix.lower() not in {".py", ".md", ".yml", ".yaml", ".json", ".txt"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if SECRET.search(text) or ("-----BE" + "GIN ") in text or ("AK" + "IA") in text:
            hits.append(path.relative_to(ROOT).as_posix())
    if hits:
        return ["секреты: " + ", ".join(hits)]
    return []


def _env(files: list[Path]) -> list[str]:
    hits = []
    for path in files:
        if path.suffix != ".py":
            continue
        if ENV_READ.search(path.read_text(encoding="utf-8", errors="ignore")):
            hits.append(path.relative_to(ROOT).as_posix())
    if hits:
        return ["чтение окружения: " + ", ".join(hits)]
    return []


def _network(files: list[Path]) -> list[str]:
    hits = []
    for path in files:
        if path.suffix != ".py":
            continue
        relative = path.relative_to(ROOT).as_posix()
        if relative in NETWORK_FILES or relative == "scripts/georu/net.py":
            continue
        if NETWORK_CALL.search(path.read_text(encoding="utf-8", errors="ignore")):
            hits.append(relative)
    if hits:
        return ["сеть вне списка: " + ", ".join(hits)]
    return []


def _obfuscation(files: list[Path]) -> list[str]:
    hits = []
    for path in files:
        if path.suffix != ".py":
            continue
        if OBFUSCATION.search(path.read_text(encoding="utf-8", errors="ignore")):
            hits.append(path.relative_to(ROOT).as_posix())
    if hits:
        return ["обфускация: " + ", ".join(hits)]
    return []


def _injection() -> list[str]:
    hits = []
    for path in ROOT.rglob("SKILL.md"):
        text = path.read_text(encoding="utf-8", errors="ignore").lower()
        for phrase in INJECTION:
            if phrase in text:
                hits.append("%s: %s" % (path.relative_to(ROOT).as_posix(), phrase))
    if hits:
        return ["prompt injection в SKILL.md: " + "; ".join(hits)]
    return []


def _manifest(files: list[Path]) -> list[str]:
    manifest = ROOT / "MANIFEST.sha256"
    if not manifest.exists():
        return ["нет MANIFEST.sha256"]
    expected = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, name = line.split(None, 1)
        expected[name] = digest
    current = {_rel(path): _hash(path) for path in files}
    if expected != current:
        missing = sorted(set(current) - set(expected))
        extra = sorted(set(expected) - set(current))
        changed = sorted(name for name in current.keys() & expected.keys() if current[name] != expected[name])
        return ["manifest: изменились %s, нет в списке %s, лишние в списке %s" % (changed[:8], missing[:8], extra[:8])]
    return []


def _write_manifest(files: list[Path]) -> None:
    lines = ["%s  %s" % (_hash(path), _rel(path)) for path in files]
    (ROOT / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
