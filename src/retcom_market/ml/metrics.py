"""Evaluation metrics (pure Python, deterministic). Probabilities are P(label = +1)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

EPS = 1e-12


def classification(y: Sequence[int], pred: Sequence[int]) -> dict[str, float | None]:
    tp = sum(1 for a, b in zip(y, pred, strict=True) if a == 1 and b == 1)
    fp = sum(1 for a, b in zip(y, pred, strict=True) if a != 1 and b == 1)
    fn = sum(1 for a, b in zip(y, pred, strict=True) if a == 1 and b != 1)
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * r / (p + r) if p is not None and r is not None and p + r else None
    acc = sum(1 for a, b in zip(y, pred, strict=True) if a == b) / len(y) if y else None
    return {"precision": p, "recall": r, "f1": f1, "accuracy": acc}


def _ranks(xs: Sequence[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1  # ties share the average rank
        i = j + 1
    return ranks


def auc(y: Sequence[int], p: Sequence[float]) -> float | None:
    """ROC AUC by ranks (Mann-Whitney); None when one class is missing."""
    pos = sum(1 for v in y if v == 1)
    neg = len(y) - pos
    if not pos or not neg:
        return None
    r = _ranks(p)
    s = sum(rk for rk, v in zip(r, y, strict=True) if v == 1)
    return (s - pos * (pos + 1) / 2) / (pos * neg)


def log_loss(y: Sequence[int], p: Sequence[float]) -> float | None:
    if not y:
        return None
    tot = 0.0
    for v, q in zip(y, p, strict=True):
        q = min(max(q, EPS), 1 - EPS)
        tot -= math.log(q) if v == 1 else math.log(1 - q)
    return tot / len(y)


def brier(y: Sequence[int], p: Sequence[float]) -> float | None:
    if not y:
        return None
    return sum(((1.0 if v == 1 else 0.0) - q) ** 2 for v, q in zip(y, p, strict=True)) / len(y)


def reliability(y: Sequence[int], p: Sequence[float], bins: int = 10) -> list[dict[str, Any]]:
    """Calibration table: mean predicted vs observed rate per probability bin."""
    out = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, q in enumerate(p) if lo <= q < hi or (b == bins - 1 and q == 1.0)]
        if not idx:
            continue
        out.append(
            {
                "bin": [round(lo, 4), round(hi, 4)],
                "n": len(idx),
                "mean_predicted": sum(p[i] for i in idx) / len(idx),
                "observed_rate": sum(1 for i in idx if y[i] == 1) / len(idx),
            }
        )
    return out


def expected_calibration_error(
    y: Sequence[int], p: Sequence[float], bins: int = 10
) -> float | None:
    rows = reliability(y, p, bins)
    n = sum(int(r["n"]) for r in rows)
    if not n:
        return None
    err = sum(float(r["n"] * abs(r["mean_predicted"] - r["observed_rate"])) for r in rows)
    return err / n


def spearman(x: Sequence[float], y: Sequence[float]) -> float | None:
    """Rank correlation (the information coefficient)."""
    if len(x) < 3:
        return None
    rx, ry = _ranks(list(x)), _ranks(list(y))
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    vx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    vy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return None if vx == 0 or vy == 0 else cov / (vx * vy)


PSI_MAJOR = 0.25  # [Opinion] knowledge 25-ai-ml/ml-for-markets.md: > 0.25 = major shift


def psi(expected: Sequence[float], actual: Sequence[float], bins: int = 10) -> float | None:
    """Population stability index of ``actual`` against ``expected`` (quantile bins of the
    expected sample)."""
    if len(expected) < bins or not actual:
        return None
    s = sorted(expected)
    edges = [s[int(len(s) * k / bins)] for k in range(1, bins)]

    def shares(xs: Sequence[float]) -> list[float]:
        c = [0] * bins
        for x in xs:
            c[sum(1 for e in edges if x > e)] += 1
        return [max(v / len(xs), 1e-6) for v in c]

    e, a = shares(expected), shares(actual)
    return sum((ai - ei) * math.log(ai / ei) for ei, ai in zip(e, a, strict=True))


def drift(expected: Sequence[float], actual: Sequence[float]) -> dict[str, Any]:
    v = psi(expected, actual)
    return {"psi": v, "major_shift": v is not None and v > PSI_MAJOR, "threshold": PSI_MAJOR}
