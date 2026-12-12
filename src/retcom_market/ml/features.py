"""Point-in-time features. A feature on day ``d`` sees only bars whose IST session is on or
before ``d`` (a decision after the close); the slicing is done here, not by each function."""

from __future__ import annotations

import inspect
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from retcom_market import lineage as lin
from retcom_market.advisor.indicators import Bar
from retcom_market.strategies.factors import ist_day

FEATURE_SET_VERSION = "feature-set.v1"


@dataclass(frozen=True)
class Feature:
    name: str
    version: int
    lookback: int  # bars needed (including today)
    fn: Callable[[Sequence[Bar]], float | None]

    def identity(self) -> dict[str, Any]:
        src = inspect.getsource(self.fn)
        bound = [repr(c.cell_contents) for c in (self.fn.__closure__ or ())]  # e.g. n=20
        return {
            "name": self.name,
            "version": self.version,
            "lookback": self.lookback,
            "code_sha256": lin.digest({"source": src, "bound": bound}),
        }


def _closes(bars: Sequence[Bar]) -> list[float]:
    return [float(b.close) for b in bars]


def ret(n: int) -> Callable[[Sequence[Bar]], float | None]:
    def f(bars: Sequence[Bar]) -> float | None:
        c = _closes(bars)
        return None if len(c) <= n or c[-1 - n] <= 0 else c[-1] / c[-1 - n] - 1

    return f


def vol(n: int) -> Callable[[Sequence[Bar]], float | None]:
    def f(bars: Sequence[Bar]) -> float | None:
        c = _closes(bars)
        if len(c) <= n:
            return None
        r = [c[i] / c[i - 1] - 1 for i in range(len(c) - n, len(c)) if c[i - 1] > 0]
        if len(r) < 2:
            return None
        m = sum(r) / len(r)
        return math.sqrt(sum((x - m) ** 2 for x in r) / (len(r) - 1))

    return f


def dist_sma(n: int) -> Callable[[Sequence[Bar]], float | None]:
    def f(bars: Sequence[Bar]) -> float | None:
        c = _closes(bars)
        if len(c) < n:
            return None
        sma = sum(c[-n:]) / n
        return None if sma <= 0 else c[-1] / sma - 1

    return f


def rvol(n: int) -> Callable[[Sequence[Bar]], float | None]:
    def f(bars: Sequence[Bar]) -> float | None:
        if len(bars) <= n:
            return None
        avg = sum(b.volume for b in bars[-1 - n : -1]) / n
        return None if avg <= 0 else bars[-1].volume / avg

    return f


DEFAULT_FEATURES: tuple[Feature, ...] = (
    Feature("ret_5", 1, 6, ret(5)),
    Feature("ret_20", 1, 21, ret(20)),
    Feature("vol_20", 1, 21, vol(20)),
    Feature("dist_sma_50", 1, 50, dist_sma(50)),
    Feature("rvol_20", 1, 21, rvol(20)),
)


def feature_set(features: Sequence[Feature] = DEFAULT_FEATURES) -> dict[str, Any]:
    """Identity of a feature set: recorded with every row set, experiment and model."""
    ids = [f.identity() for f in features]
    if len({i["name"] for i in ids}) != len(ids):
        raise ValueError("duplicate feature names")
    return {"version": FEATURE_SET_VERSION, "features": ids, "sha256": lin.digest(ids)}


@dataclass(frozen=True)
class Row:
    symbol: str
    day: date  # the decision day: every input is from a session on or before it
    values: Mapping[str, float | None]
    last_input_day: date


def build(
    series: Mapping[str, Sequence[Bar]],
    days: Sequence[date],
    features: Sequence[Feature] = DEFAULT_FEATURES,
) -> list[Row]:
    """One row per (symbol, day) with every feature computed on bars up to ``day``."""
    out = []
    for sym in sorted(series):
        bars = list(series[sym])
        bdays = [ist_day(b) for b in bars]
        j = 0
        for d in sorted(days):
            while j < len(bars) and bdays[j] <= d:
                j += 1
            if j == 0:
                continue
            seen = bars[:j]
            out.append(Row(sym, d, {f.name: f.fn(seen) for f in features}, bdays[j - 1]))
    return out
