from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

from retcom_market.advisor.db import KbDocument, KbIngestRun, make_engine, make_session_factory
from retcom_market.rag.manifest import Entry, SqlManifest
from retcom_market.rag.sources import (
    KNOWLEDGE_ROOT,
    filing_documents,
    knowledge_documents,
    strategy_documents,
)

NOW = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)


def test_knowledge_documents_skip_indexes_and_carry_metadata() -> None:
    docs = list(knowledge_documents(KNOWLEDGE_ROOT))
    assert len(docs) > 100
    sources = {d.source for d in docs}
    assert not {"knowledge/README.md", "knowledge/ai/README.md"} & sources  # index pages
    assert len({d.doc_id for d in docs}) == len(docs)
    ai = [d for d in docs if d.source.startswith("knowledge/ai/")]
    assert ai and all(d.review_by is not None for d in ai)  # AI docs have front matter
    assert all(not d.text.startswith("---") for d in ai)  # front matter is not indexed as text
    assert all(not d.untrusted for d in docs)


def test_filing_inbox_naming_rule(tmp_path: Path) -> None:
    (tmp_path / "RELIANCE__2026-11-02__annual-report.txt").write_text("Revenue grew.")
    (tmp_path / "bad name.txt").write_text("skipped")
    (tmp_path / "TCS__2026-13-40__x.txt").write_text("bad date")  # rejected by the date check
    (tmp_path / "notes.md").write_text("not a filing type")
    docs = list(filing_documents(tmp_path))
    assert [d.symbols for d in docs] == [("RELIANCE",)]
    d = docs[0]
    assert d.kind == "company_doc" and d.untrusted and d.doc_id.startswith("doc:")
    assert d.published_at is not None and d.published_at.tzinfo is not None
    assert d.source == "data/raw/inbox/filings/RELIANCE__2026-11-02__annual-report.txt"


def test_filing_inbox_missing_is_empty(tmp_path: Path) -> None:
    assert list(filing_documents(tmp_path / "nope")) == []


def test_strategy_documents_cover_the_registry() -> None:
    from retcom_market.strategies.templates import REGISTRY

    docs = list(strategy_documents())
    assert len(docs) == len(REGISTRY)
    assert all(d.kind == "strategy_doc" and "## Parameters" in d.text for d in docs)


@pytest.fixture
def factory(tmp_path: Path) -> sessionmaker[Session]:
    eng = make_engine(f"sqlite:///{tmp_path / 'm.db'}")
    KbDocument.metadata.create_all(eng, tables=[KbDocument.__table__, KbIngestRun.__table__])  # type: ignore[list-item]
    return make_session_factory(eng)


def test_sql_manifest_round_trip(factory: sessionmaker[Session]) -> None:
    m = SqlManifest(factory)
    e = Entry(
        doc_id="a/b.md",
        kind="knowledge",
        source="knowledge/a/b.md",
        title="B",
        sha256="0" * 64,
        version=1,
        chunk_ids=("a/b.md#x#0",),
        embedding_model="m@v1",
        published_at=None,
        review_by=date(2027, 1, 1),
        ingested_at=NOW,
        issues=("no text",),
    )
    m.put(e)
    got = m.docs_of_kind("knowledge")["a/b.md"]
    assert got.chunk_ids == ("a/b.md#x#0",) and got.review_by == date(2027, 1, 1)
    assert got.ingested_at == NOW and got.issues == ("no text",)
    m.mark_removed("a/b.md", NOW)
    assert m.docs_of_kind("knowledge") == {}
    rid = m.start_run("knowledge", False, NOW)
    m.finish_run(rid, "ok", {"knowledge": {"docs_seen": 1}}, "", NOW)
    run = m.last_runs(1)[0]
    assert run.status == "ok" and run.stats == {"knowledge": {"docs_seen": 1}}
