from __future__ import annotations

from collections.abc import Iterator

import pytest
from qdrant_client import QdrantClient

from retcom_market.rag.config import RagConfig, load_config

from .fakes import HashEmbedder


@pytest.fixture
def cfg() -> RagConfig:
    base = load_config()
    return base.model_copy(
        update={
            "index": base.index.model_copy(update={"dense_dim": 64, "collection_prefix": "t"}),
            "chunk": base.chunk.model_copy(
                update={"max_chars": 400, "min_chars": 40, "overlap_chars": 60}
            ),
        }
    )


@pytest.fixture
def client() -> Iterator[QdrantClient]:
    c = QdrantClient(":memory:")
    yield c
    c.close()


@pytest.fixture
def embedder() -> HashEmbedder:
    return HashEmbedder(dim=64)
