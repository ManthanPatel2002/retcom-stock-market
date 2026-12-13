"""Incremental ingestion: documents -> chunks -> embeddings -> Qdrant, recorded in the manifest.

Per document: unchanged content hash and model -> skipped; changed -> re-chunked, only chunks whose
hash changed are embedded again, chunks that disappeared are deleted, version +1. Documents that are
no longer in the source are removed from the index. Every run is logged (counts and errors), and one
bad document never stops the run."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from qdrant_client import QdrantClient

from retcom_market.rag.chunk import chunk_document, normalize, sha256
from retcom_market.rag.config import RagConfig
from retcom_market.rag.embed import Embedder
from retcom_market.rag.index import (
    delete_chunks,
    ensure_collection,
    existing_hashes,
    payload,
    upsert,
)
from retcom_market.rag.manifest import Entry, Manifest
from retcom_market.rag.models import Chunk, Document, SourceKind

log = logging.getLogger(__name__)
MAX_ERRORS = 20


@dataclass
class KindStats:
    docs_seen: int = 0
    docs_new: int = 0
    docs_changed: int = 0
    docs_unchanged: int = 0
    docs_removed: int = 0
    chunks_embedded: int = 0
    chunks_kept: int = 0
    chunks_deleted: int = 0
    injection_flags: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


def doc_hash(doc: Document) -> str:
    """Content + the metadata that ends up in the payload."""
    meta = doc.model_dump(mode="json", exclude={"text", "page_texts"})
    body = (
        normalize(doc.text)
        if not doc.page_texts
        else "\f".join(normalize(p) for p in doc.page_texts)
    )
    return sha256(json.dumps(meta, sort_keys=True) + "\n" + body)


def _embed_rows(
    doc: Document, chunks: list[Chunk], embedder: Embedder, cfg: RagConfig
) -> list[tuple[dict[str, Any], list[float], Any]]:
    texts = [c.embed_text for c in chunks]
    dense = embedder.dense(texts)
    sparse = embedder.sparse(texts)
    return [
        (payload(doc, c, embedder.model_key, cfg.index.index_version), d, s)
        for c, d, s in zip(chunks, dense, sparse, strict=True)
    ]


def ingest_kind(
    kind: SourceKind,
    docs: Iterable[Document],
    *,
    client: QdrantClient,
    embedder: Embedder,
    manifest: Manifest,
    cfg: RagConfig,
    now: datetime,
    full: bool = False,
) -> KindStats:
    st = KindStats()
    name = ensure_collection(client, cfg.index, kind)
    known = manifest.docs_of_kind(kind)
    seen: set[str] = set()
    for doc in docs:
        st.docs_seen += 1
        seen.add(doc.doc_id)
        try:
            h = doc_hash(doc)
            old = known.get(doc.doc_id)
            if (
                old is not None
                and not full
                and old.sha256 == h
                and old.embedding_model == embedder.model_key
            ):
                st.docs_unchanged += 1
                continue
            chunks = chunk_document(doc, cfg.chunk)
            ids = [c.chunk_id for c in chunks]
            stored = {} if full else existing_hashes(client, name, ids)
            todo = [c for c in chunks if stored.get(c.chunk_id) != c.chunk_sha256]
            for i in range(0, len(todo), cfg.index.embed_batch):
                upsert(
                    client,
                    name,
                    _embed_rows(doc, todo[i : i + cfg.index.embed_batch], embedder, cfg),
                )
            gone = sorted(set(old.chunk_ids) - set(ids)) if old else []
            delete_chunks(client, name, gone)
            st.chunks_embedded += len(todo)
            st.chunks_kept += len(chunks) - len(todo)
            st.chunks_deleted += len(gone)
            st.injection_flags += sum(c.injection_suspect for c in chunks)
            issues = tuple(
                ["no text"] * (not chunks)
                + ["instruction-like text (flagged untrusted)"]
                * any(c.injection_suspect for c in chunks)
            )
            manifest.put(
                Entry(
                    doc_id=doc.doc_id,
                    kind=kind,
                    source=doc.source,
                    title=doc.title,
                    sha256=h,
                    version=(old.version + 1)
                    if old and old.sha256 != h
                    else (old.version if old else 1),
                    chunk_ids=tuple(ids),
                    embedding_model=embedder.model_key,
                    published_at=doc.published_at,
                    review_by=doc.review_by,
                    ingested_at=now,
                    issues=issues,
                )
            )
            if old is None:
                st.docs_new += 1
            else:
                st.docs_changed += 1
        except Exception as e:  # one bad document must not stop the run; counted and reported
            log.warning("kb ingest: %s failed: %s", doc.doc_id, type(e).__name__)
            if len(st.errors) < MAX_ERRORS:
                st.errors.append(f"{doc.doc_id}: {type(e).__name__}")
    for doc_id in sorted(set(known) - seen):
        delete_chunks(client, name, known[doc_id].chunk_ids)
        manifest.mark_removed(doc_id, now)
        st.docs_removed += 1
        st.chunks_deleted += len(known[doc_id].chunk_ids)
    return st


def run(
    loaders: dict[SourceKind, Callable[[], Iterable[Document]]],
    *,
    client: QdrantClient,
    embedder: Embedder,
    manifest: Manifest,
    cfg: RagConfig,
    now: datetime,
    full: bool = False,
) -> dict[str, Any]:
    run_id = manifest.start_run(",".join(loaders), full, now)
    stats: dict[str, Any] = {}
    try:
        for kind, load in loaders.items():
            stats[kind] = ingest_kind(
                kind,
                load(),
                client=client,
                embedder=embedder,
                manifest=manifest,
                cfg=cfg,
                now=now,
                full=full,
            ).as_dict()
    except Exception as e:
        manifest.finish_run(run_id, "error", stats, type(e).__name__, now)
        raise
    status = "ok" if not any(s["errors"] for s in stats.values()) else "partial"
    manifest.finish_run(run_id, status, stats, "", now)
    return {"run_id": run_id, "status": status, "stats": stats}
