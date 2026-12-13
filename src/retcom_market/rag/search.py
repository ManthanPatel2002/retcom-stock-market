"""Hybrid search: dense + BM25 candidates fused with Reciprocal Rank Fusion inside Qdrant, then
allow-listed filters and a deterministic rerank ([Fact] first, a penalty for stale sources, at most
N chunks per document).

The result is evidence with a stable citation id, source, heading, dates and stale/untrusted flags.
It is not an answer: numbers for prices, ratios and indicators come from the deterministic tools,
never from retrieved text (knowledge/25-ai-ml/rag-for-financial-knowledge.md)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from qdrant_client import QdrantClient, models

from retcom_market.rag.chunk import slug
from retcom_market.rag.config import RagConfig
from retcom_market.rag.embed import Embedder
from retcom_market.rag.index import DENSE, SPARSE, collection_name
from retcom_market.rag.models import Evidence, SearchFilters, SearchQuery, SearchResult, SourceKind


def citation(p: dict[str, Any]) -> str:
    """Stable citation ids: kb:<path>#<heading>, news:<id>, doc:<id>:p<page>,
    strategy:<id>#<heading>."""
    kind, doc_id, heading = p.get("kind"), str(p.get("doc_id", "")), str(p.get("heading", ""))
    if kind == "knowledge":
        path = str(p.get("source", "")).removeprefix("knowledge/")
        return f"kb:{path}#{slug(heading)}" if heading else f"kb:{path}"
    if kind == "news":
        return doc_id
    if kind == "company_doc":
        page = p.get("page_from")
        return f"{doc_id}:p{page}" if page else doc_id
    return f"{doc_id}#{slug(heading)}" if heading else doc_id


def _filter(f: SearchFilters) -> models.Filter | None:
    must: list[models.Condition] = []
    if f.symbols:
        must.append(
            models.FieldCondition(key="symbols", match=models.MatchAny(any=list(f.symbols)))
        )
    if f.domain:
        must.append(models.FieldCondition(key="domain", match=models.MatchValue(value=f.domain)))
    if f.subdomain:
        must.append(
            models.FieldCondition(key="subdomain", match=models.MatchValue(value=f.subdomain))
        )
    if f.markets:
        must.append(
            models.FieldCondition(
                key="markets", match=models.MatchAny(any=[str(m) for m in f.markets])
            )
        )
    if f.asset_classes:
        must.append(
            models.FieldCondition(
                key="asset_classes", match=models.MatchAny(any=list(f.asset_classes))
            )
        )
    if f.published_after or f.published_before:
        must.append(
            models.FieldCondition(
                key="published_ts",
                range=models.Range(
                    gte=f.published_after.timestamp() if f.published_after else None,
                    lte=f.published_before.timestamp() if f.published_before else None,
                ),
            )
        )
    return models.Filter(must=must) if must else None


def is_stale(p: dict[str, Any], cfg: RagConfig, now: datetime) -> bool:
    kind = str(p.get("kind", ""))
    review = p.get("review_by")
    if kind == "knowledge":
        return bool(review) and date.fromisoformat(str(review)) < now.astimezone(UTC).date()
    days = cfg.freshness_days.get(kind)
    pub = p.get("published_ts")
    if days is None or pub is None:
        return False
    return datetime.fromtimestamp(float(pub), UTC) < now - timedelta(days=days)


def _snippet(text: str, n: int) -> str:
    if len(text) <= n:
        return text
    cut = text.rfind(" ", 0, n)
    return text[: cut if cut > n // 2 else n].rstrip() + " …"


def _query_kind(
    client: QdrantClient,
    name: str,
    q: SearchQuery,
    embedder: Embedder,
    cfg: RagConfig,
    limit: int,
) -> list[models.ScoredPoint]:
    flt = _filter(q.filters)
    mode = cfg.search.mode
    pre = limit * 2
    if mode == "sparse":
        sp = embedder.sparse_query(q.text)
        return client.query_points(
            name,
            query=models.SparseVector(indices=list(sp.indices), values=list(sp.values)),
            using=SPARSE,
            query_filter=flt,
            limit=limit,
            with_payload=True,
            timeout=cfg.search.timeout_s,
        ).points
    if mode == "dense":
        return client.query_points(
            name,
            query=embedder.dense_query(q.text),
            using=DENSE,
            query_filter=flt,
            limit=limit,
            with_payload=True,
            timeout=cfg.search.timeout_s,
        ).points
    sp = embedder.sparse_query(q.text)
    return client.query_points(
        name,
        prefetch=[
            models.Prefetch(query=embedder.dense_query(q.text), using=DENSE, limit=pre, filter=flt),
            models.Prefetch(
                query=models.SparseVector(indices=list(sp.indices), values=list(sp.values)),
                using=SPARSE,
                limit=pre,
                filter=flt,
            ),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=limit,
        with_payload=True,
        timeout=cfg.search.timeout_s,
    ).points


def search(
    q: SearchQuery,
    *,
    client: QdrantClient,
    embedder: Embedder,
    cfg: RagConfig,
    now: datetime | None = None,
) -> SearchResult:
    now = now or datetime.now(UTC)
    k = min(q.top_k or cfg.search.top_k, cfg.search.max_top_k)
    pool: list[tuple[float, dict[str, Any]]] = []
    missing: list[str] = []
    for kind in q.kinds:
        name = collection_name(cfg.index, kind)
        if not client.collection_exists(name):
            missing.append(f"{kind}: not indexed yet")
            continue
        # Wide candidate pool: the per-document cap below must still leave k results.
        cand = max(k * cfg.search.prefetch_factor, 30)
        for pt in _query_kind(client, name, q, embedder, cfg, cand):
            p = dict(pt.payload or {})
            score = float(pt.score)
            if "fact" in (p.get("markers") or []):
                score *= 1 + cfg.search.fact_bonus
            p["_stale"] = is_stale(p, cfg, now)
            if p["_stale"]:
                score *= 1 - cfg.search.stale_penalty
            pool.append((score, p))
    pool.sort(key=lambda sp: (-sp[0], str(sp[1].get("chunk_id"))))
    per_doc: dict[str, int] = {}
    seen_sha: set[str] = set()
    out: list[Evidence] = []
    for score, p in pool:
        doc, sha = str(p.get("doc_id")), str(p.get("chunk_sha256"))
        if sha in seen_sha or per_doc.get(doc, 0) >= cfg.search.per_doc_cap:
            continue
        seen_sha.add(sha)
        per_doc[doc] = per_doc.get(doc, 0) + 1
        src_kind: SourceKind = p["kind"]
        out.append(
            Evidence(
                citation=citation(p),
                kind=src_kind,
                title=str(p.get("title", "")),
                source=str(p.get("source", "")),
                heading=" > ".join(p.get("heading_path") or []),
                snippet=_snippet(str(p.get("text", "")), cfg.search.snippet_chars),
                score=round(score, 6),
                markers=tuple(p.get("markers") or ()),
                symbols=tuple(p.get("symbols") or ()),
                published_at=datetime.fromisoformat(p["published_at"])
                if p.get("published_at")
                else None,
                review_by=date.fromisoformat(p["review_by"]) if p.get("review_by") else None,
                stale=bool(p["_stale"]),
                untrusted=bool(p.get("untrusted")),
                injection_suspect=bool(p.get("injection_suspect")),
            )
        )
        if len(out) >= k:
            break
    return SearchResult(
        query=q.text, mode=cfg.search.mode, results=tuple(out), missing=tuple(missing), as_of=now
    )
