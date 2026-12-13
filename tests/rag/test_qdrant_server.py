"""Integration test against the local Qdrant container (deploy/qdrant.compose.yml).

Skipped when the server is not reachable. Uses a throw-away collection prefix and deletes it."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from qdrant_client import QdrantClient

from retcom_market.rag import ingest
from retcom_market.rag.config import RagConfig, get_env
from retcom_market.rag.index import collection_name, connect
from retcom_market.rag.manifest import MemoryManifest
from retcom_market.rag.models import Document, SearchFilters, SearchQuery
from retcom_market.rag.search import search

from .fakes import HashEmbedder


@pytest.fixture
def server(cfg: RagConfig) -> Iterator[tuple[QdrantClient, RagConfig]]:
    try:
        client = connect(get_env(), timeout_s=3)
        client.get_collections()
    except Exception:
        pytest.skip("Qdrant server not reachable")
    prefix = f"it{uuid.uuid4().hex[:8]}"
    c = cfg.model_copy(update={"index": cfg.index.model_copy(update={"collection_prefix": prefix})})
    yield client, c
    for kind in ("knowledge", "news"):
        name = collection_name(c.index, kind)
        if client.collection_exists(name):
            client.delete_collection(name)
    client.close()


def test_hybrid_search_on_the_server(server: tuple[QdrantClient, RagConfig]) -> None:
    client, cfg = server
    emb = HashEmbedder(dim=64)
    now = datetime(2026, 12, 13, tzinfo=UTC)
    docs = [
        Document(
            doc_id="a.md",
            kind="knowledge",
            source="knowledge/a.md",
            title="RSI",
            text="# RSI\n\nRSI momentum oscillator overbought oversold.",
            markets=("IN",),
        ),
        Document(
            doc_id="b.md",
            kind="knowledge",
            source="knowledge/b.md",
            title="ROCE",
            text="# ROCE\n\nReturn on capital employed.",
            markets=("US",),
        ),
    ]
    out = ingest.run(
        {"knowledge": lambda: docs},
        client=client,
        embedder=emb,
        manifest=MemoryManifest(),
        cfg=cfg,
        now=now,
    )
    assert out["status"] == "ok"
    res = search(SearchQuery(text="rsi momentum"), client=client, embedder=emb, cfg=cfg, now=now)
    assert res.results[0].source == "knowledge/a.md"
    only_us = search(
        SearchQuery(text="rsi momentum", filters=SearchFilters(markets=("US",))),
        client=client,
        embedder=emb,
        cfg=cfg,
        now=now,
    )
    assert {e.source for e in only_us.results} <= {"knowledge/b.md"}
