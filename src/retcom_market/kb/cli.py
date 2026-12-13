"""CLI: ``stock-market/bin/kb check|catalog`` (JSON on stdout; exit code 1 on errors).

- ``check``: validate ``knowledge/ai/`` (front matter, source ids, related paths, links).
- ``catalog``: run the check, then write ``knowledge/catalog.json`` for all knowledge files.
Read-only except for writing the catalog file.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from retcom_market.kb.catalog import CatalogError, write_catalog
from retcom_market.kb.check import check_tree

DEFAULT_ROOT = Path(__file__).resolve().parents[3] / "knowledge"
# Knowledge dates (created, last_verified, review_by) are India calendar dates.
KB_TZ = ZoneInfo("Asia/Kolkata")


def _emit(obj: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kb", description="Knowledge base checks and catalog.")
    parser.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT, help="knowledge directory (default: repo's)"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="validate knowledge/ai front matter, sources and links")
    sub.add_parser("catalog", help="check, then write knowledge/catalog.json")
    from retcom_market.rag import cli as rag_cli  # index | search | eval | status (Qdrant)

    rag_cli.add_parsers(sub)
    args = parser.parse_args(argv)
    if args.command in rag_cli.COMMANDS:
        return rag_cli.COMMANDS[args.command](args)

    root: Path = args.root.resolve()
    report = check_tree(root, datetime.now(KB_TZ).date())
    if args.command == "check" or not report.ok:
        _emit(report.to_json())
        return 0 if report.ok else 1
    try:
        out, count = write_catalog(root)
    except CatalogError as exc:
        _emit({"ok": False, "errors": [{"file": "catalog", "message": str(exc)}]})
        return 1
    _emit(
        {
            "ok": True,
            "written": out.name,
            "records": count,
            "warnings": [{"file": i.file, "message": i.message} for i in report.warnings],
        }
    )
    return 0
