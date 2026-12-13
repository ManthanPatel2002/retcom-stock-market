"""Qdrant collections for the knowledge search: one per source kind and index version.

Each point has a dense vector (``dense``), a BM25 sparse vector (``bm25``, IDF applied by Qdrant)
and a payload that keeps everything needed to cite it. Point ids are UUID5 of the chunk id, so
re-indexing is an upsert. Changing the embedding model or chunking means bumping ``index_version``:
new collections are built, and the old ones stay until the new index has been evaluated
(knowledge/ai/rag/ingestion-parsing-chunking.md)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, time
from typing import Any

from qdrant_client import QdrantClient, models

from retcom_market.rag.config import IndexCfg, RagEnv
from retcom_market.rag.embed import Sparse
from retcom_market.rag.models import Chunk, Document, SourceKind

DENSE = "dense"
SPARSE = "bm25"
_KEYWORD_FIELDS = (
    "doc_id",
    "kind",
    "symbols",
    "domain",
    "subdomain",
    "doc_type",
    "markets",
    "asset_classes",
)


def collection_name(cfg: IndexCfg, kind: SourceKind) -> str:
    return f"{cfg.collection_prefix}_{kind}_v{cfg.index_version}"


def point_id(chunk_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"retcom-kb:{chunk_id}"))


def connect(env: RagEnv, timeout_s: int) -> QdrantClient:
    key = env.qdrant_api_key.get_secret_value() if env.qdrant_api_key else None
    return QdrantClient(
        url=env.qdrant_url, api_key=key or None, timeout=timeout_s, prefer_grpc=False
    )


def ensure_collection(client: QdrantClient, cfg: IndexCfg, kind: SourceKind) -> str:
    name = collection_name(cfg, kind)
    if not client.collection_exists(name):
        client.create_collection(
            name,
            vectors_config={
                DENSE: models.VectorParams(size=cfg.dense_dim, distance=models.Distance.COSINE)
            },
            sparse_vectors_config={SPARSE: models.SparseVectorParams(modifier=models.Modifier.IDF)},
        )
        for f in _KEYWORD_FIELDS:
            client.create_payload_index(name, f, field_schema=models.PayloadSchemaType.KEYWORD)
        client.create_payload_index(
            name, "published_ts", field_schema=models.PayloadSchemaType.FLOAT
        )
    return name


def payload(doc: Document, c: Chunk, model: str, version: int) -> dict[str, Any]:
    pub = doc.published_at.astimezone(UTC) if doc.published_at else None
    return {
        "doc_id": doc.doc_id,
        "chunk_id": c.chunk_id,
        "kind": doc.kind,
        "title": doc.title,
        "source": doc.source,
        "heading_path": list(c.heading_path),
        "heading": c.heading_path[-1] if c.heading_path else "",
        "text": c.text,
        "markers": list(c.markers),
        "symbols": list(doc.symbols),
        "domain": doc.domain,
        "subdomain": doc.subdomain,
        "doc_type": doc.doc_type,
        "markets": list(doc.markets),
        "asset_classes": list(doc.asset_classes),
        "published_at": pub.isoformat() if pub else None,
        "published_ts": pub.timestamp() if pub else None,
        "review_by": doc.review_by.isoformat() if doc.review_by else None,
        "reliability": doc.reliability,
        "untrusted": doc.untrusted,
        "injection_suspect": c.injection_suspect,
        "has_table": c.has_table,
        "has_code": c.has_code,
        "has_formula": c.has_formula,
        "page_from": c.page_from,
        "page_to": c.page_to,
        "chunk_sha256": c.chunk_sha256,
        "embedding_model": model,
        "index_version": version,
    }


def existing_hashes(client: QdrantClient, name: str, chunk_ids: Sequence[str]) -> dict[str, str]:
    """chunk_id -> stored chunk_sha256 for the ids that already exist."""
    if not chunk_ids:
        return {}
    recs = client.retrieve(
        name, ids=[point_id(c) for c in chunk_ids], with_payload=["chunk_id", "chunk_sha256"]
    )
    out: dict[str, str] = {}
    for r in recs:
        p = r.payload or {}
        if isinstance(p.get("chunk_id"), str):
            out[str(p["chunk_id"])] = str(p.get("chunk_sha256", ""))
    return out


def upsert(
    client: QdrantClient,
    name: str,
    rows: Sequence[tuple[dict[str, Any], list[float], Sparse]],
) -> None:
    if not rows:
        return
    client.upsert(
        name,
        points=[
            models.PointStruct(
                id=point_id(str(p["chunk_id"])),
                vector={
                    DENSE: dense,
                    SPARSE: models.SparseVector(indices=list(sp.indices), values=list(sp.values)),
                },
                payload=p,
            )
            for p, dense, sp in rows
        ],
        wait=True,
    )


def delete_chunks(client: QdrantClient, name: str, chunk_ids: Sequence[str]) -> None:
    if chunk_ids:
        client.delete(
            name,
            points_selector=models.PointIdsList(points=[point_id(c) for c in chunk_ids]),
            wait=True,
        )


def day_start_ts(d: datetime) -> float:
    return datetime.combine(d.date(), time(0), UTC).timestamp()
