"""Strategy interface for the 5-style library (strategies/PLAN-5-STYLES.md).

A strategy is a *template* with ≤ 5 tunable parameters (PLAN.md §E complexity budget). Given a
point-in-time ``Context`` it returns ``Signal``s: entry, stop, targets, validity — the same fields
the advisor's candidates carry, so one definition drives backtests, the live scanner and auto paper
trading. Money/prices are Decimal; parameters are Decimal (no floats in rules).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Literal, Protocol

from retcom_market.advisor.costs import Segment
from retcom_market.advisor.indicators import Bar

Style = Literal["swing", "long_term", "intraday", "options_intraday", "options_weekly"]
Timeframe = Literal["1d", "1m"]
MAX_PARAMS = 5


@dataclass(frozen=True)
class Param:
    name: str
    lo: Decimal
    hi: Decimal
    default: Decimal
    step: Decimal
    note: str = ""

    def __post_init__(self) -> None:
        if not self.lo <= self.default <= self.hi or self.step <= 0:
            raise ValueError(f"bad range for {self.name}")

    def grid(self) -> list[Decimal]:
        out, x = [], self.lo
        while x <= self.hi:
            out.append(x)
            x += self.step
        return out


Params = Mapping[str, Decimal]


@dataclass(frozen=True)
class Signal:
    """One trade idea. ``legs`` is empty for single-instrument trades; options structures list
    (side, CE|PE, strike offset in strikes from ATM, ratio) and are priced by the engine."""

    symbol: str
    side: Literal["buy", "sell"]
    entry_type: Literal["limit", "stop", "market_on_trigger"]
    entry: Decimal
    stop: Decimal
    targets: tuple[tuple[Decimal, int], ...]
    valid_days: int
    holding_days_max: int
    segment: Segment
    reasons: tuple[str, ...] = ()
    legs: tuple[tuple[str, str, int, int], ...] = ()
    meta: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if sum(p for _, p in self.targets) != 100:
            raise ValueError("target quantities must sum to 100%")
        long = self.side == "buy"
        if long and not self.stop < self.entry:
            raise ValueError("long stop must be below entry")
        if not long and not self.stop > self.entry:
            raise ValueError("short stop must be above entry")
        for px, _ in self.targets:
            if (long and px <= self.entry) or (not long and px >= self.entry):
                raise ValueError("targets must be beyond entry")


@dataclass(frozen=True)
class Forming:
    """A setup whose filters all pass but whose trigger has not fired yet (scanner "forming").
    ``waiting_for`` names the missing trigger; ``level`` is the price that would fire it, when
    the rule has one. Never traded: only a confirmed ``Signal`` reaches the pipeline."""

    symbol: str
    side: Literal["buy", "sell"]
    waiting_for: str
    level: Decimal | None = None
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class Context:
    """Everything a strategy may look at on ``asof`` — nothing later (look-ahead safe).

    ``bars`` per symbol end at the last bar closed at ``asof``; ``fundamentals`` hold only rows
    with ``filed_on <= asof``; ``news`` only items published before ``asof``. ``intraday`` (for 1m
    strategies) returns today's 1-minute bars up to ``asof`` for a symbol (empty if none).
    """

    asof: datetime
    day: date
    bars: Mapping[str, Sequence[Bar]]
    index: Mapping[str, Sequence[Bar]]  # NIFTY, INDIAVIX, ... daily
    fundamentals: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    news: Sequence[Mapping[str, Any]] = ()
    intraday: Callable[[str], Sequence[Bar]] = field(default=lambda _s: ())
    sectors: Mapping[str, str] = field(default_factory=dict)
    # Intraday strategies: today's opening price (known at 09:15) without loading 1m bars.
    open_today: Callable[[str], Decimal | None] = field(default=lambda _s: None)
    # "require": skip stocks without filed fundamentals; "ignore": technical-only baseline run.
    fundamentals_mode: Literal["require", "ignore"] = "require"
    # "live": real news items in ``news``; "proxy": no news history (backtests) -> the template
    # uses its documented stand-in (gap + relative volume = "stock in play").
    news_mode: Literal["live", "proxy"] = "proxy"


class Strategy(Protocol):
    id: str
    agent: str  # owner agent id (agents/registry.py); horizon + instrument derive from ``style``
    style: Style
    timeframe: Timeframe
    params: tuple[Param, ...]
    needs: frozenset[str]  # data the template uses: "fundamentals", "news", "options", "intraday"
    decide_at: time  # IST time the decision is taken (daily strategies: after the close)

    def signals(self, ctx: Context, p: Params) -> list[Signal]: ...


def defaults(s: Strategy) -> dict[str, Decimal]:
    return {x.name: x.default for x in s.params}


def check_params(s: Strategy, p: Params) -> dict[str, Decimal]:
    """Validate a parameter set against the template (names and ranges). Raises ValueError."""
    if len(s.params) > MAX_PARAMS:
        raise ValueError(f"{s.id}: more than {MAX_PARAMS} tunable parameters")
    names = {x.name for x in s.params}
    if set(p) - names:
        raise ValueError(f"unknown params: {sorted(set(p) - names)}")
    out = defaults(s)
    for x in s.params:
        if x.name in p:
            v = Decimal(p[x.name])
            if not x.lo <= v <= x.hi:
                raise ValueError(f"{x.name}={v} outside {x.lo}..{x.hi}")
            out[x.name] = v
    return out
