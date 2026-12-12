"""Chronological splits with purging and an embargo (no shuffling, ever).

Purge: a training sample whose label interval overlaps the test period is dropped (its label
saw test-period prices). Embargo: training samples that start within ``embargo_days`` after
the test period are dropped too (serial correlation leaks across the boundary)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from retcom_market.ml.labels import Label

SPLIT_VERSION = "splits.v1"


@dataclass(frozen=True)
class Fold:
    train: tuple[int, ...]  # indices into the label list
    test: tuple[int, ...]
    test_from: date
    test_to: date
    purged: int
    embargoed: int


def _clean(
    labels: Sequence[Label], train: list[int], lo: date, hi: date, embargo: int
) -> tuple[list[int], int, int]:
    keep, purged, emb = [], 0, 0
    stop = hi + timedelta(days=embargo)
    for i in train:
        lb = labels[i]
        if lb.start <= hi and lb.end >= lo:
            purged += 1
        elif hi < lb.day <= stop:
            emb += 1
        else:
            keep.append(i)
    return keep, purged, emb


def walk_forward(
    labels: Sequence[Label],
    *,
    test_days: int,
    min_train_days: int,
    embargo_days: int = 5,
    expanding: bool = True,
) -> list[Fold]:
    """Train on the past only (expanding or rolling), test on the next ``test_days``."""
    if not labels:
        return []
    days = sorted({lb.day for lb in labels})
    first, last = days[0], days[-1]
    folds = []
    lo = first + timedelta(days=min_train_days)
    while lo <= last:
        hi = min(lo + timedelta(days=test_days - 1), last)
        start = first if expanding else lo - timedelta(days=min_train_days)
        test = [i for i, lb in enumerate(labels) if lo <= lb.day <= hi]
        train = [i for i, lb in enumerate(labels) if start <= lb.day < lo]
        train, pu, em = _clean(labels, train, lo, hi, embargo_days)
        if test and train:
            folds.append(Fold(tuple(train), tuple(test), lo, hi, pu, em))
        lo = hi + timedelta(days=1)
    return folds


def purged_kfold(labels: Sequence[Label], k: int, embargo_days: int = 5) -> list[Fold]:
    """K contiguous time blocks; each is the test once, the rest (purged, embargoed) trains."""
    if k < 2:
        raise ValueError("k must be >= 2")
    days = sorted({lb.day for lb in labels})
    if len(days) < k:
        return []
    size = len(days) / k
    folds = []
    for f in range(k):
        block = days[int(f * size) : int((f + 1) * size)]
        lo, hi = block[0], block[-1]
        test = [i for i, lb in enumerate(labels) if lo <= lb.day <= hi]
        train = [i for i, lb in enumerate(labels) if not lo <= lb.day <= hi]
        train, pu, em = _clean(labels, train, lo, hi, embargo_days)
        folds.append(Fold(tuple(train), tuple(test), lo, hi, pu, em))
    return folds


def describe(folds: Sequence[Fold], **spec: Any) -> dict[str, Any]:
    return {
        "version": SPLIT_VERSION,
        "spec": spec,
        "folds": [
            {
                "test": [f.test_from.isoformat(), f.test_to.isoformat()],
                "train_n": len(f.train),
                "test_n": len(f.test),
                "purged": f.purged,
                "embargoed": f.embargoed,
            }
            for f in folds
        ],
    }
