"""Baselines every model must beat. None of them learns weights."""

from __future__ import annotations

import random
from collections.abc import Sequence

from retcom_market.ml.features import Row


def prior(train_y: Sequence[int], n: int) -> list[float]:
    """The training base rate of +1 for every sample."""
    rate = sum(1 for v in train_y if v == 1) / len(train_y) if train_y else 0.5
    return [rate] * n


def majority(train_y: Sequence[int], n: int) -> list[int]:
    pos = sum(1 for v in train_y if v == 1)
    return [1 if pos > len(train_y) - pos else -1] * n


def coin(n: int, seed: int) -> list[float]:
    rng = random.Random(seed)  # noqa: S311 -- a seeded, repeatable baseline; not security
    return [rng.random() for _ in range(n)]


def momentum(rows: Sequence[Row], feature: str = "ret_20") -> list[float]:
    """P(+1) = 0.5 + a small tilt by the sign of a past return (no fitting)."""
    out = []
    for r in rows:
        v = r.values.get(feature)
        out.append(0.5 if v is None else 0.55 if v > 0 else 0.45)
    return out
