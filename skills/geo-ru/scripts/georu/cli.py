"""Точка входа: python3 scripts/georu.py <команда>."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from georu import __version__
from georu.audit import run
from georu.report import compare_reports
from georu.util import write_json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="georu", description="GEO-аудит русскоязычного сайта. Сайт только читается.")
    parser.add_argument("--version", action="version", version="geo-ru %s" % __version__)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(command: argparse.ArgumentParser) -> None:
        command.add_argument("url")
        command.add_argument("--out", type=Path)
        command.add_argument("--rate", type=float, default=1.0)
        command.add_argument("--offline", action="store_true")
        command.add_argument("--resume", action="store_true")
        command.add_argument("--allow-private", action="store_true")
        command.add_argument("--skip-outbound", action="store_true")
        command.add_argument("--policy", choices=["visible", "search_only", "custom"], default="visible")
        command.add_argument("--site-type", default="guides")
        command.add_argument("--profile", choices=["yandex-first", "global"], default="yandex-first")
        command.add_argument("--brand", action="append", default=[])
        command.add_argument("--descriptor", default="")
        command.add_argument("--evidence", type=Path)
        command.add_argument("--indexnow-key", default="", help="ключ IndexNow, если он не указан на сайте")

    for name in ("audit", "quick", "crawl", "access", "cite", "schema"):
        add_common(sub.add_parser(name))
    brand = sub.add_parser("brand")
    brand.add_argument("--evidence", type=Path)
    yandex = sub.add_parser("yandex")
    yandex_sub = yandex.add_subparsers(dest="yandex_command", required=True)
    yandex_import = yandex_sub.add_parser("import")
    yandex_import.add_argument("files", nargs="+")
    yandex_import.add_argument("--out", type=Path, default=Path("yandex.json"))
    probes = sub.add_parser("probes")
    probes_sub = probes.add_subparsers(dest="probes_command")
    probes_sub.add_parser("template")
    import_csv = probes_sub.add_parser("import")
    import_csv.add_argument("csv_path")
    import_csv.add_argument("--out", type=Path, default=Path("probes.json"))
    fix = sub.add_parser("fix")
    fix.add_argument("--run", type=Path, required=True)
    report = sub.add_parser("report")
    report.add_argument("--run", type=Path, required=True)
    compare = sub.add_parser("compare")
    compare.add_argument("old")
    compare.add_argument("new")
    compare.add_argument("--out", type=Path, default=Path("delta.md"))
    verify = sub.add_parser("verify-bot")
    verify.add_argument("--ip", required=True)
    sub.add_parser("selfcheck")
    args = parser.parse_args(argv)
    if args.command == "selfcheck":
        from selfcheck import main as selfcheck_main

        return selfcheck_main([])
    if args.command == "verify-bot":
        from georu.verifybot import verify

        print(json.dumps(verify(args.ip), ensure_ascii=False))
        return 0
    if args.command == "compare":
        old = json.loads(Path(args.old).read_text(encoding="utf-8"))
        new = json.loads(Path(args.new).read_text(encoding="utf-8"))
        args.out.write_text(compare_reports(old, new), encoding="utf-8", newline="\n")
        print(args.out)
        return 0
    if args.command == "yandex":
        return _import_yandex(args.files, args.out)
    if args.command == "probes":
        if args.probes_command == "import":
            return _import_probes(args.csv_path, args.out)
        path = Path("probes.csv")
        path.write_text(
            "query,platform,seen,note\n"
            "как рассчитать больничный,yandex,,\n"
            "как рассчитать больничный,alice,,\n",
            encoding="utf-8",
            newline="\n",
        )
        print(path)
        return 0
    if args.command == "brand":
        if args.evidence and args.evidence.exists():
            payload = json.loads(args.evidence.read_text(encoding="utf-8"))
            count = len(payload) if isinstance(payload, list) else 1
            print("доказательства прочитаны: %s. Цитаты сверяет audit --evidence." % count)
        else:
            print("Поиск упоминаний делает агент по docs/outbound.md. Скрипт сверяет цитаты при audit --evidence.")
        return 0
    if args.command in {"fix", "report"}:
        report_path = args.run / "report.md"
        print(report_path if report_path.exists() else args.run)
        return 0 if report_path.exists() else 1
    evidence = {}
    if getattr(args, "evidence", None):
        evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    mode = "quick" if args.command == "quick" else "audit"
    if args.command == "crawl":
        mode = "audit"
    directory = run(
        args.url,
        mode=mode,
        out=args.out,
        rate=args.rate,
        offline=args.offline,
        allow_private=args.allow_private,
        skip_outbound=args.skip_outbound or args.command in {"crawl", "access"},
        policy=args.policy,
        site_type=args.site_type,
        profile=args.profile,
        brand_names=args.brand,
        brand_descriptor=args.descriptor,
        evidence=evidence,
        resume=args.resume,
        indexnow_key=getattr(args, "indexnow_key", "") or "",
    )
    print(directory / "report.md")
    return 0


def _import_yandex(files: list[str], out: Path) -> int:
    rows = []
    for name in files:
        path = Path(name)
        if path.suffix.lower() == ".json":
            rows.append({"file": name, "kind": "json", "data": json.loads(path.read_text(encoding="utf-8"))})
        else:
            with path.open(encoding="utf-8", newline="") as handle:
                rows.append({"file": name, "kind": "csv", "rows": list(csv.DictReader(handle))[:200]})
    payload = {
        "imported": True,
        "files": rows,
        "note": "Индекс от импорта не пересчитывается сам. Положите файл в evidence и повторите audit, когда появится подтверждённая схема выгрузки.",
    }
    write_json(out, payload)
    print(out)
    return 0


def _import_probes(path: str, out: Path) -> int:
    with open(path, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    write_json(out, {"rows": rows, "in_index": False})
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
