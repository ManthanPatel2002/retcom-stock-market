"""``bin/kb index|search|eval|status``: the knowledge search (RAG) commands. JSON on stdout.

- ``index [--kind K ...] [--full] [--news-days N] [--dry-run]``: incremental ingestion into Qdrant.
  The manifest goes to the database (``DATABASE_URL``); ``--dry-run`` keeps it in memory (nothing
  recorded, the index is still written).
- ``search '<json>'``: one query, validated by ``SearchQuery`` (unknown fields rejected).
- ``eval [--golden FILE] [--k 5] [--systems hybrid,sparse,dense,grep]``: golden-set metrics vs the
  grep baseline.
- ``status``: collections, counts, stale documents, last runs."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from retcom_market.rag import ingest
from retcom_market.rag.config import get_config
from retcom_market.rag.evaluate import GoldenItem, GrepIndex, dump, evaluate, load_golden
from retcom_market.rag.manifest import Manifest, MemoryManifest, SqlManifest
from retcom_market.rag.models import SOURCE_KINDS, Document, SearchQuery, SourceKind
from retcom_market.rag.service import KnowledgeSearch
from retcom_market.rag.sources import (
    KNOWLEDGE_ROOT,
    filing_documents,
    knowledge_documents,
    news_documents,
    strategy_documents,
)

GOLDEN = Path(__file__).resolve().parents[3] / "tests" / "rag" / "golden.jsonl"


def _emit(obj: object) -> None:
    sys.stdout.write(json.dumps(obj, indent=1, ensure_ascii=False, default=str) + "\n")


def _sql_manifest() -> tuple[SqlManifest, Any]:
    from retcom_market.advisor.db import make_engine, make_session_factory
    from retcom_market.news.settings import require_database_url

    eng = make_engine(require_database_url())
    return SqlManifest(make_session_factory(eng)), eng


def add_parsers(sub: Any) -> None:
    ix = sub.add_parser("index", help="index sources into the knowledge search (Qdrant)")
    ix.add_argument("--kind", action="append", choices=SOURCE_KINDS)
    ix.add_argument("--full", action="store_true", help="re-embed everything")
    ix.add_argument("--news-days", type=int, default=30, choices=range(1, 366), metavar="1-365")
    ix.add_argument(
        "--dry-run", action="store_true", help="manifest in memory, not in the database"
    )
    se = sub.add_parser("search", help="search the knowledge index: JSON SearchQuery")
    se.add_argument("query_json")
    ev = sub.add_parser("eval", help="golden-set retrieval metrics vs grep")
    ev.add_argument("--golden", type=Path, default=GOLDEN)
    ev.add_argument("--k", type=int, default=5, choices=range(1, 21), metavar="1-20")
    ev.add_argument("--systems", default="hybrid,sparse,dense,grep")
    sub.add_parser("status", help="index status, stale documents, last runs")


def _loaders(
    kinds: list[SourceKind], news_days: int, now: datetime
) -> dict[SourceKind, Callable[[], Iterable[Document]]]:
    def news() -> Iterable[Document]:
        from retcom_market.news.db import make_engine as news_engine
        from retcom_market.news.db import make_session_factory as news_factory
        from retcom_market.news.settings import require_database_url

        eng = news_engine(require_database_url())
        with news_factory(eng)() as s:
            docs = list(news_documents(s, now - timedelta(days=news_days)))
        eng.dispose()
        return docs

    table: dict[SourceKind, Callable[[], Iterable[Document]]] = {
        "knowledge": lambda: knowledge_documents(KNOWLEDGE_ROOT),
        "strategy_doc": strategy_documents,
        "company_doc": filing_documents,
        "news": news,
    }
    return {k: table[k] for k in kinds}


def _cmd_index(args: argparse.Namespace) -> int:
    now = datetime.now(UTC)
    cfg = get_config()
    kinds: list[SourceKind] = args.kind or ["knowledge", "strategy_doc", "company_doc"]
    ks = KnowledgeSearch(cfg)
    eng = None
    manifest: Manifest
    if args.dry_run:
        manifest = MemoryManifest()
    else:
        manifest, eng = _sql_manifest()
        try:
            manifest.last_runs(1)
        except SQLAlchemyError:
            eng.dispose()
            _emit({"ok": False, "error": "manifest_unavailable (run migrations, or use --dry-run)"})
            return 2
    try:
        out = ingest.run(
            _loaders(kinds, args.news_days, now),
            client=ks.client,
            embedder=ks.embedder,
            manifest=manifest,
            cfg=cfg,
            now=now,
            full=args.full,
        )
    finally:
        if eng is not None:
            eng.dispose()
    _emit(out)
    return 0 if out["status"] == "ok" else 1


def _cmd_search(args: argparse.Namespace) -> int:
    try:
        q = SearchQuery.model_validate_json(args.query_json)
    except ValidationError as e:
        _emit({"ok": False, "error": "invalid_query", "details": e.errors(include_url=False)})
        return 2
    _emit(KnowledgeSearch().search(q).model_dump(mode="json"))
    return 0


def _docs(paths: Iterable[str]) -> list[str]:
    out: list[str] = []
    for p in paths:
        if p not in out:
            out.append(p)
    return out


def _cmd_eval(args: argparse.Namespace) -> int:
    golden = load_golden(args.golden)
    base = get_config()
    systems: dict[str, Callable[[GoldenItem, int], list[str]]] = {}
    for name in [s.strip() for s in args.systems.split(",") if s.strip()]:
        if name == "grep":
            gi = GrepIndex.build(KNOWLEDGE_ROOT)

            def grep(g: GoldenItem, k: int, gi: GrepIndex = gi) -> list[str]:
                return gi.rank(g.q, k)

            systems["grep"] = grep
        elif name in ("hybrid", "sparse", "dense"):
            cfg = base.model_copy(update={"search": base.search.model_copy(update={"mode": name})})
            ks = KnowledgeSearch(cfg)

            def run(g: GoldenItem, k: int, ks: KnowledgeSearch = ks) -> list[str]:
                res = ks.search(SearchQuery(text=g.q, kinds=("knowledge",), top_k=min(k * 2, 20)))
                return _docs(e.source for e in res.results)[:k]

            systems[name] = run
        else:
            _emit({"ok": False, "error": f"unknown system {name}"})
            return 2
    report = evaluate(golden, systems, k=args.k)
    sys.stdout.write(dump(report) + "\n")
    return 0


def _cmd_status(_: argparse.Namespace) -> int:
    try:
        manifest, eng = _sql_manifest()
    except RuntimeError:
        _emit(KnowledgeSearch().status(None))
        return 0
    try:
        _emit(KnowledgeSearch().status(manifest))
    finally:
        eng.dispose()
    return 0


COMMANDS: dict[str, Callable[[argparse.Namespace], int]] = {
    "index": _cmd_index,
    "search": _cmd_search,
    "eval": _cmd_eval,
    "status": _cmd_status,
}
