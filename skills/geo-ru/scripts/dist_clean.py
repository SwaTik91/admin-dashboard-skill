#!/usr/bin/env python3
"""Копия SKILL.md без адресов http(s) для каталогов, которые не принимают ссылки."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    source = ROOT / "SKILL.md"
    target_dir = ROOT / "dist"
    target_dir.mkdir(exist_ok=True)
    text = source.read_text(encoding="utf-8")
    cleaned = re.sub(r"https?://\S+", "", text)
    (target_dir / "SKILL.md").write_text(cleaned, encoding="utf-8", newline="\n")
    print(target_dir / "SKILL.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
