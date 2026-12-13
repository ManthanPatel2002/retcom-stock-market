"""Deterministic test embedder: bag-of-words hashed into a small dense vector and a sparse vector.

It is NOT a semantic model; it only lets the index, filters, fusion and rerank run offline."""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from collections.abc import Sequence

from retcom_market.rag.embed import Sparse

_TOKEN = re.compile(r"[a-z0-9]+")


def _h(t: str, mod: int) -> int:
    return int.from_bytes(hashlib.blake2b(t.encode(), digest_size=8).digest(), "big") % mod


class HashEmbedder:
    def __init__(self, dim: int = 64, key: str = "test-hash@v1") -> None:
        self._dim = dim
        self._key = key
        self.calls = 0

    @property
    def model_key(self) -> str:
        return self._key

    @property
    def dim(self) -> int:
        return self._dim

    def _dense_one(self, text: str) -> list[float]:
        v = [0.0] * self._dim
        for tok in _TOKEN.findall(text.lower()):
            v[_h(tok, self._dim)] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def _sparse_one(self, text: str) -> Sparse:
        c = Counter(_h(t, 2**20) for t in _TOKEN.findall(text.lower()))
        idx = sorted(c)
        return Sparse(tuple(idx), tuple(float(c[i]) for i in idx))

    def dense(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += len(texts)
        return [self._dense_one(t) for t in texts]

    def sparse(self, texts: Sequence[str]) -> list[Sparse]:
        return [self._sparse_one(t) for t in texts]

    def dense_query(self, text: str) -> list[float]:
        return self._dense_one(text)

    def sparse_query(self, text: str) -> Sparse:
        return self._sparse_one(text)
