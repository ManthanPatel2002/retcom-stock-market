"""Labels from future bars, net of costs, each with the interval it looks at (for purging)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from retcom_market.advisor.indicators import Bar
from retcom_market.strategies.factors import ist_day

LABEL_VERSION = "label.v1"


@dataclass(frozen=True)
class LabelSpec:
    """``triple_barrier``: +1 if the high reaches ``up`` (fraction) first, -1 if the low reaches
    ``down`` first (both in one bar → -1, the conservative side), else the sign of the net
    return at the ``horizon``-th bar (0 inside ``±cost``). ``forward_return``: net return
    over ``horizon`` bars. Costs are a round trip in fraction (e.g. 0.002 = 20 bps)."""

    kind: Literal["triple_barrier", "forward_return"]
    horizon: int
    up: float = 0.03
    down: float = 0.03
    cost: float = 0.002

    def __post_init__(self) -> None:
        if self.horizon < 1 or self.up <= 0 or self.down <= 0 or self.cost < 0:
            raise ValueError("bad label spec")

    def identity(self) -> dict[str, Any]:
        return {"version": LABEL_VERSION, **self.__dict__}


@dataclass(frozen=True)
class Label:
    symbol: str
    day: date  # decision day (entry at the next session's open)
    value: float
    start: date  # first bar the label looks at
    end: date  # last bar the label looks at


def make(series: Mapping[str, Sequence[Bar]], days: Sequence[date], spec: LabelSpec) -> list[Label]:
    out = []
    for sym in sorted(series):
        bars = list(series[sym])
        bdays = [ist_day(b) for b in bars]
        for d in sorted(days):
            i = next((k for k, x in enumerate(bdays) if x > d), None)
            if i is None or i + spec.horizon > len(bars):
                continue  # not enough future: no label (never padded)
            entry = float(bars[i].open)
            if entry <= 0:
                continue
            window = bars[i : i + spec.horizon]
            end = bdays[i + spec.horizon - 1]
            final = float(window[-1].close) / entry - 1 - spec.cost
            value: float = final
            if spec.kind == "triple_barrier":
                value = 1.0 if final > 0 else -1.0 if final < 0 else 0.0
                if abs(final) <= spec.cost:
                    value = 0.0
                for k, b in enumerate(window):
                    lo, hi = float(b.low) / entry - 1, float(b.high) / entry - 1
                    if lo <= -spec.down:
                        value, end = -1.0, bdays[i + k]
                        break
                    if hi >= spec.up:
                        value, end = 1.0, bdays[i + k]
                        break
            out.append(Label(sym, d, value, bdays[i], end))
    return out
