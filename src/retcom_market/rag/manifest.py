"""What is indexed, from which content hash, and when (tables ``advisor.kb_documents`` /
``kb_ingest_runs``).

``SqlManifest`` is the real store; ``MemoryManifest`` is for tests and dry runs."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from retcom_market.advisor.db import KbDocument, KbIngestRun


@dataclass(frozen=True)
class Entry:
    doc_id: str
    kind: str
    source: str
    title: str
    sha256: str
    version: int
    chunk_ids: tuple[str, ...]
    embedding_model: str
    published_at: datetime | None
    review_by: date | None
    ingested_at: datetime
    status: str = "indexed"
    issues: tuple[str, ...] = ()


@dataclass
class Run:
    id: int
    started_at: datetime
    kinds: str
    full: bool
    status: str = "running"
    finished_at: datetime | None = None
    stats: dict[str, Any] = field(default_factory=dict)
    error: str = ""


class Manifest(Protocol):
    def docs_of_kind(self, kind: str) -> dict[str, Entry]: ...

    def put(self, e: Entry) -> None: ...

    def mark_removed(self, doc_id: str, at: datetime) -> None: ...

    def start_run(self, kinds: str, full: bool, at: datetime) -> int: ...

    def finish_run(
        self, run_id: int, status: str, stats: dict[str, Any], error: str, at: datetime
    ) -> None: ...

    def last_runs(self, n: int) -> list[Run]: ...


class MemoryManifest:
    def __init__(self) -> None:
        self.docs: dict[str, Entry] = {}
        self.runs: list[Run] = []

    def docs_of_kind(self, kind: str) -> dict[str, Entry]:
        return {k: v for k, v in self.docs.items() if v.kind == kind and v.status == "indexed"}

    def put(self, e: Entry) -> None:
        self.docs[e.doc_id] = e

    def mark_removed(self, doc_id: str, at: datetime) -> None:
        if doc_id in self.docs:
            self.docs[doc_id] = replace(
                self.docs[doc_id], status="removed", chunk_ids=(), ingested_at=at
            )

    def start_run(self, kinds: str, full: bool, at: datetime) -> int:
        self.runs.append(Run(id=len(self.runs) + 1, started_at=at, kinds=kinds, full=full))
        return len(self.runs)

    def finish_run(
        self, run_id: int, status: str, stats: dict[str, Any], error: str, at: datetime
    ) -> None:
        r = self.runs[run_id - 1]
        r.status, r.stats, r.error, r.finished_at = status, stats, error[:300], at

    def last_runs(self, n: int) -> list[Run]:
        return list(reversed(self.runs))[:n]


def _entry(r: KbDocument) -> Entry:
    return Entry(
        doc_id=r.doc_id,
        kind=r.kind,
        source=r.source,
        title=r.title,
        sha256=r.sha256,
        version=r.version,
        chunk_ids=tuple(r.chunk_ids or ()),
        embedding_model=r.embedding_model,
        published_at=r.published_at,
        review_by=r.review_by,
        ingested_at=r.ingested_at,
        status=r.status,
        issues=tuple(r.issues or ()),
    )


class SqlManifest:
    def __init__(self, factory: sessionmaker[Session]) -> None:
        self._f = factory

    def docs_of_kind(self, kind: str) -> dict[str, Entry]:
        with self._f() as s:
            q = select(KbDocument).where(KbDocument.kind == kind, KbDocument.status == "indexed")
            return {r.doc_id: _entry(r) for r in s.scalars(q)}

    def put(self, e: Entry) -> None:
        with self._f() as s, s.begin():
            row = s.get(KbDocument, e.doc_id) or KbDocument(doc_id=e.doc_id)
            row.kind, row.source, row.title = e.kind, e.source[:600], e.title[:300]
            row.sha256, row.version, row.chunk_ids = e.sha256, e.version, list(e.chunk_ids)
            row.embedding_model, row.published_at, row.review_by = (
                e.embedding_model,
                e.published_at,
                e.review_by,
            )
            row.ingested_at, row.status, row.issues = e.ingested_at, e.status, list(e.issues)
            s.add(row)

    def mark_removed(self, doc_id: str, at: datetime) -> None:
        with self._f() as s, s.begin():
            row = s.get(KbDocument, doc_id)
            if row is not None:
                row.status, row.chunk_ids, row.ingested_at = "removed", [], at

    def start_run(self, kinds: str, full: bool, at: datetime) -> int:
        with self._f() as s, s.begin():
            run = KbIngestRun(
                started_at=at, kinds=kinds[:100], full=full, status="running", stats={}
            )
            s.add(run)
            s.flush()
            return int(run.id)

    def finish_run(
        self, run_id: int, status: str, stats: dict[str, Any], error: str, at: datetime
    ) -> None:
        with self._f() as s, s.begin():
            run = s.get(KbIngestRun, run_id)
            if run is not None:
                run.status, run.stats, run.error, run.finished_at = status, stats, error[:300], at

    def last_runs(self, n: int) -> list[Run]:
        with self._f() as s:
            q = select(KbIngestRun).order_by(KbIngestRun.id.desc()).limit(n)
            return [
                Run(
                    id=r.id,
                    started_at=r.started_at,
                    kinds=r.kinds,
                    full=r.full,
                    status=r.status,
                    finished_at=r.finished_at,
                    stats=dict(r.stats or {}),
                    error=r.error,
                )
                for r in s.scalars(q)
            ]


def utcnow() -> datetime:
    return datetime.now(UTC)
