"""Embedders: dense (semantic) and sparse (BM25 term weights) vectors for chunks and queries.

``FastEmbedder`` runs small ONNX models on the CPU (``fastembed``), loaded lazily on first use. The
model files are downloaded once into ``stock-market/data/models/`` (git-ignored). Nothing leaves the
machine at query time."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from retcom_market.rag.config import MODELS_DIR, IndexCfg


@dataclass(frozen=True)
class Sparse:
    indices: tuple[int, ...]
    values: tuple[float, ...]


class Embedder(Protocol):
    @property
    def model_key(self) -> str: ...

    @property
    def dim(self) -> int: ...

    def dense(self, texts: Sequence[str]) -> list[list[float]]: ...

    def sparse(self, texts: Sequence[str]) -> list[Sparse]: ...

    def dense_query(self, text: str) -> list[float]: ...

    def sparse_query(self, text: str) -> Sparse: ...


def model_key(cfg: IndexCfg) -> str:
    return f"{cfg.dense_model}+{cfg.sparse_model}@v{cfg.index_version}"


class FastEmbedder:
    def __init__(self, cfg: IndexCfg, cache_dir: Path = MODELS_DIR) -> None:
        self._cfg = cfg
        self._cache = cache_dir
        self._dense: Any = None
        self._sparse: Any = None

    @property
    def model_key(self) -> str:
        return model_key(self._cfg)

    @property
    def dim(self) -> int:
        return self._cfg.dense_dim

    def _load(self) -> tuple[Any, Any]:
        if self._dense is None:
            from fastembed import SparseTextEmbedding, TextEmbedding

            self._cache.mkdir(parents=True, exist_ok=True)
            self._dense = TextEmbedding(
                model_name=self._cfg.dense_model,
                cache_dir=str(self._cache),
                threads=self._cfg.embed_threads,
            )
            self._sparse = SparseTextEmbedding(
                model_name=self._cfg.sparse_model,
                cache_dir=str(self._cache),
                threads=self._cfg.embed_threads,
            )
        return self._dense, self._sparse

    def dense(self, texts: Sequence[str]) -> list[list[float]]:
        d, _ = self._load()
        out = [
            [float(x) for x in v] for v in d.embed(list(texts), batch_size=self._cfg.embed_batch)
        ]
        if out and len(out[0]) != self._cfg.dense_dim:
            raise ValueError(f"dense model returned dim {len(out[0])}, config says {self.dim}")
        return out

    def sparse(self, texts: Sequence[str]) -> list[Sparse]:
        _, s = self._load()
        return [
            Sparse(tuple(int(i) for i in e.indices), tuple(float(v) for v in e.values))
            for e in s.embed(list(texts), batch_size=self._cfg.embed_batch)
        ]

    def dense_query(self, text: str) -> list[float]:
        d, _ = self._load()
        return [float(x) for x in next(iter(d.query_embed(text)))]

    def sparse_query(self, text: str) -> Sparse:
        _, s = self._load()
        e = next(iter(s.query_embed(text)))
        return Sparse(tuple(int(i) for i in e.indices), tuple(float(v) for v in e.values))
