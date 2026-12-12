"""Leakage checks run before any metric is trusted. Each returns problems (empty = clean)."""

from __future__ import annotations

import math
from collections.abc import Sequence

from retcom_market.ml.features import Row
from retcom_market.ml.labels import Label
from retcom_market.ml.metrics import spearman
from retcom_market.ml.splits import Fold

SUSPICIOUS_IC = 0.9  # a single feature this correlated with the label is almost always a leak


def check_point_in_time(rows: Sequence[Row], labels: Sequence[Label]) -> list[str]:
    """Features only from sessions on or before the decision day; labels only after it."""
    probs = [
        f"{r.symbol} {r.day}: feature input from {r.last_input_day}"
        for r in rows
        if r.last_input_day > r.day
    ]
    probs += [
        f"{lb.symbol} {lb.day}: label starts {lb.start}" for lb in labels if lb.start <= lb.day
    ]
    return probs


def check_folds(
    labels: Sequence[Label], folds: Sequence[Fold], *, chronological: bool = True
) -> list[str]:
    """No index in both train and test; no train label that overlaps its test period; with
    ``chronological`` (walk-forward) no training sample from on or after the test start."""
    probs = []
    for n, f in enumerate(folds):
        both = set(f.train) & set(f.test)
        if both:
            probs.append(f"fold {n}: {len(both)} samples in train and test")
        over = [i for i in f.train if labels[i].start <= f.test_to and labels[i].end >= f.test_from]
        if over:
            probs.append(f"fold {n}: {len(over)} train labels overlap the test period")
        if chronological and any(labels[i].day >= f.test_from for i in f.train):
            probs.append(f"fold {n}: trains on samples from the test period or later")
    return probs


def check_feature_label_ic(
    rows: Sequence[Row], labels: Sequence[Label], threshold: float = SUSPICIOUS_IC
) -> list[str]:
    """A feature with |rank IC| above ``threshold`` against the label is reported as suspect."""
    by = {(lb.symbol, lb.day): lb.value for lb in labels}
    pairs = [(r, by[(r.symbol, r.day)]) for r in rows if (r.symbol, r.day) in by]
    probs = []
    names = sorted({k for r, _ in pairs for k in r.values})
    for name in names:
        xs = [(r.values.get(name), y) for r, y in pairs]
        ok = [(x, y) for x, y in xs if x is not None and not math.isnan(x)]
        if len(ok) < 10:
            continue
        ic = spearman([x for x, _ in ok], [y for _, y in ok])
        if ic is not None and abs(ic) > threshold:
            probs.append(f"feature {name}: rank IC {ic:.3f} with the label (leak?)")
    return probs
