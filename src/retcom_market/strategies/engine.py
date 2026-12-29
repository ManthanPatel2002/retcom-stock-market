"""Event-driven bar backtester for the 5-style library (strategies/PLAN-5-STYLES.md P3).

Day loop over the NIFTY trading calendar. On each day a strategy sees a look-ahead-safe
``Context`` (bars up to the decision bar, fundamentals already filed, news already published) and
returns ``Signal``s. Each signal is filled by the advisor's conservative paper simulator (stop
first when both touched, slippage, real charges) on the bars *after* the decision:
daily strategies on the next days' bars, intraday strategies on the rest of the same day's 1-minute
bars. Option signals are priced synthetically (``synth``) on the underlying's path and labelled.

The holdout lock (PLAN.md: 2024-12-01 →) is checked on every run; research runs never see it.
"""

from __future__ import annotations

import bisect
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Literal, overload
from zoneinfo import ZoneInfo

from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.paper import LiquidityCap, PaperInput, PaperResult, simulate
from retcom_market.advisor.rules import Rules
from retcom_market.backtest.walkforward import HoldoutLock, Mode
from retcom_market.fundamentals import pit
from retcom_market.strategies import factors as fx
from retcom_market.strategies import realopt, synth
from retcom_market.strategies.base import Context, Params, Signal, Strategy, check_params
from retcom_market.strategies.realopt import RealOptions
from retcom_market.strategies.universe import UniverseHistory

IST = ZoneInfo("Asia/Kolkata")
HOLDOUT_START = date(2024, 12, 1)  # strategies/PLAN.md "LOCKED HOLDOUT"
QTY = 100  # equity backtests: fixed units (R-multiples are size-independent)
MAX_NEW_PER_DAY = 5
MAX_VIEWS = 120_000  # about 2 years of 230 stocks; bounds the memory of remembered indicators


class Upto(Sequence[Bar]):
    """Read-only view of ``bars[:n]`` without copying (the day loop would otherwise be O(n²))."""

    def __init__(self, bars: Sequence[Bar], n: int) -> None:
        self._b, self._n = bars, max(0, min(n, len(bars)))
        self.memo: dict[str, Any] = {}  # indicator values of this view (factors.memo)

    def __len__(self) -> int:
        return self._n

    @overload
    def __getitem__(self, i: int) -> Bar: ...
    @overload
    def __getitem__(self, i: slice) -> Sequence[Bar]: ...
    def __getitem__(self, i: int | slice) -> Bar | Sequence[Bar]:
        if isinstance(i, slice):
            return self._b[slice(*i.indices(self._n))]
        if i < 0:
            i += self._n
        if not 0 <= i < self._n:
            raise IndexError(i)
        return self._b[i]

    def __iter__(self) -> Iterator[Bar]:
        for k in range(self._n):
            yield self._b[k]


ist_day = fx.ist_day


@dataclass
class Dataset:
    daily: Mapping[str, Sequence[Bar]]  # stocks (and anything signals are taken on)
    index: Mapping[str, Sequence[Bar]]  # NIFTY, BANKNIFTY, INDIAVIX, ... daily
    minute: Callable[[str, date], Sequence[Bar]] = lambda _s, _d: ()
    fundamentals: Mapping[str, Sequence[Mapping[str, Any]]] = field(default_factory=dict)
    news: Sequence[Mapping[str, Any]] = ()  # each with "published_at" (UTC) and "symbols"
    sectors: Mapping[str, str] = field(default_factory=dict)
    lots: Mapping[str, int] = field(default_factory=dict)  # option lot size per underlying
    fundamentals_mode: Literal["require", "ignore"] = "require"
    news_mode: Literal["live", "proxy"] = "proxy"
    # identity of the fundamentals file (sha256, schema, fetched_at, legacy policy): lineage
    fundamentals_meta: Mapping[str, Any] = field(default_factory=dict)
    fundamentals_max_age_days: int | None = None  # None: no staleness cut-off (pre-C behaviour)
    # lineage (Milestone D): the universe as (name, exchange, token, is_index), where it came
    # from, and bars the loader skipped as invalid (counted, never silently lost)
    universe: Sequence[tuple[str, str, str, bool]] = ()
    universe_source: str = "unknown"
    load_issues: Mapping[str, Mapping[str, int]] = field(default_factory=dict)
    # Milestone E: point-in-time membership (strategies/universe.py). On a covered day only
    # members are offered to the strategy; uncovered days use every loaded stock (counted).
    membership: UniverseHistory | None = None
    real_options: RealOptions | None = None  # real premiums instead of modelled ones (realopt.py)
    _days: dict[str, list[date]] = field(default_factory=dict, repr=False)
    _views: dict[tuple[str, date], Upto] = field(default_factory=dict, repr=False, init=False)

    def offered(self, d: date) -> list[str]:
        """Stocks a strategy may consider on ``d`` (open trades are managed regardless)."""
        if self.membership is None or not self.membership.covered(d):
            return list(self.daily)
        members = self.membership.on(d)
        return [s for s in self.daily if s in members]

    def days_of(self, sym: str) -> list[date]:
        if sym not in self._days:
            src = self.daily.get(sym) or self.index.get(sym) or ()
            self._days[sym] = [ist_day(b) for b in src]
        return self._days[sym]

    def series(self, sym: str) -> Sequence[Bar]:
        return self.daily.get(sym) or self.index.get(sym) or ()

    def upto(self, sym: str, d: date) -> Upto:
        """Daily bars with IST date ≤ ``d``."""
        if (view := self._views.get((sym, d))) is None:
            if len(self._views) >= MAX_VIEWS:
                self._views.clear()
            view = Upto(self.series(sym), bisect.bisect_right(self.days_of(sym), d))
            self._views[sym, d] = view
        return view

    def fundamentals_on(self, d: date) -> dict[str, Mapping[str, Any]]:
        """Latest row per symbol already filed on ``d`` (lag rule applied by the loader)."""
        out: dict[str, Mapping[str, Any]] = {}
        for sym, rows in self.fundamentals.items():
            row = pit.as_of(rows, d, self.fundamentals_max_age_days)
            if row is not None:
                out[sym] = row
        return out


@dataclass(frozen=True)
class TradeRecord:
    strategy_id: str
    symbol: str
    day: date
    side: str
    entry_at: datetime
    exit_at: datetime
    exit_reason: str
    entry: Decimal
    exit: Decimal
    r: Decimal
    net: Decimal
    synthetic: bool = False
    reasons: tuple[str, ...] = ()
    charges: Decimal = Decimal(0)  # brokerage, taxes and fees already taken out of ``net``

    def as_dict(self) -> dict[str, Any]:
        d = {k: v for k, v in self.__dict__.items()}
        for k in ("day", "entry_at", "exit_at"):
            d[k] = d[k].isoformat()
        for k in ("entry", "exit", "r", "net", "charges"):
            d[k] = str(d[k])
        d["reasons"] = list(self.reasons)
        return d


@dataclass
class RunResult:
    strategy_id: str
    params: dict[str, Decimal]
    start: date
    end: date
    trades: list[TradeRecord]
    signals: int = 0
    expired: int = 0
    skipped_busy: int = 0
    # Liquidity cap counters summed over the run (empty without a cap; advisor/paper.py).
    liquidity: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Execution:
    """Optional realism for a backtest (Milestone E). Default = legacy: ``QTY`` units, no cap.
    ``position_value``: rupees per trade, quantity = value // entry (at least 1), so a volume
    cap means something; ``cap``: at most that share of each bar's volume fills."""

    cap: LiquidityCap | None = None
    position_value: Decimal | None = None

    def __post_init__(self) -> None:
        if self.position_value is not None and self.position_value <= 0:
            raise ValueError("position_value must be > 0")

    def describe(self) -> dict[str, Any]:
        return {
            "volume_cap": None
            if self.cap is None
            else {
                "max_participation": str(self.cap.max_participation),
                "on_short": self.cap.on_short,
                "missing_volume": self.cap.missing_volume,
                "forced_exits": "uncapped, counted as forced_over_cap",
                "zero_volume_bar": "fills nothing (missing volume is read as 0)",
            },
            "position_value": None if self.position_value is None else str(self.position_value),
            "quantity": "fixed" if self.position_value is None else "position_value // entry",
            "fixed_quantity": QTY,
        }


LEGACY = Execution()


def _paper(
    sig: Signal,
    created: datetime,
    valid_until: datetime,
    intraday: bool,
    ex: Execution = LEGACY,
) -> PaperInput:
    qty = QTY
    if ex.position_value is not None and sig.entry > 0:
        qty = max(1, int(ex.position_value // sig.entry))
    return PaperInput(
        side=sig.side,
        entry_type=sig.entry_type,
        entry=sig.entry,
        stop=sig.stop,
        targets=sig.targets,
        quantity=qty,
        liquidity=ex.cap,
        created_at=created,
        valid_until=valid_until,
        timeframe="intraday" if intraday else "swing",
        segment=sig.segment,
        holding_days_max=sig.holding_days_max,
        impact_cost_pct=Decimal(str(sig.meta.get("impact_cost_pct", "0.05"))),
        invalidation_rule=str(sig.meta.get("invalidation", "")),
    )


def valid_until(d: date, valid_days: int) -> datetime:
    """Close of the last weekday on which a daily idea may still fill. Live paper trades use this
    too. (Until 2026-12-29 backtests counted calendar days, so Friday's ideas died on Sunday.)"""
    left = max(valid_days, 1)
    while left:
        d += timedelta(days=1)
        left -= d.weekday() < 5
    return datetime.combine(d, time(15, 30), IST).astimezone(UTC)


def _avg_exit(res: PaperResult) -> Decimal:
    return res.exit_value / res.qty_closed if res.qty_closed else Decimal(0)


def run(
    strat: Strategy,
    data: Dataset,
    rules: Rules,
    start: date,
    end: date,
    params: Params | None = None,
    lock: HoldoutLock | None = None,
    mode: Mode = "research",
    calendar: str = "NIFTY",
    execution: Execution = LEGACY,
) -> RunResult:
    """Run ``strat`` from ``start`` to ``end`` (IST dates, inclusive). One open trade per symbol."""
    p = check_params(strat, params or {})
    (lock or HoldoutLock(HOLDOUT_START)).check(end, mode, family=strat.id, note="engine.run")
    out = RunResult(strat.id, p, start, end, [])
    cal = [d for d in data.days_of(calendar) if start <= d <= end]
    busy_until: dict[str, datetime] = {}
    intraday = strat.timeframe == "1m"
    for d in cal:
        decide = datetime.combine(d, strat.decide_at, IST).astimezone(UTC)
        ctx = _context(strat, data, d, decide, intraday)
        sigs = strat.signals(ctx, p)[:MAX_NEW_PER_DAY]
        out.signals += len(sigs)
        for sig in sigs:
            if busy_until.get(sig.symbol, datetime.min.replace(tzinfo=UTC)) >= decide:
                out.skipped_busy += 1
                continue
            rec = _fill(strat, data, rules, sig, d, decide, intraday, execution, out.liquidity)
            if rec is None:
                out.expired += 1
                continue
            out.trades.append(rec)
            busy_until[sig.symbol] = rec.exit_at
    return out


def _context(strat: Strategy, data: Dataset, d: date, decide: datetime, intraday: bool) -> Context:
    # Daily strategies decide after the close of ``d`` (bar d included). Intraday strategies
    # decide during ``d``: they see daily bars up to d-1 and today's 1m bars up to ``decide``.
    last = d if not intraday else d - timedelta(days=1)
    bars = {s: data.upto(s, last) for s in data.offered(d)}
    index = {s: data.upto(s, last) for s in data.index}

    def minute(sym: str) -> Sequence[Bar]:
        if not intraday:
            return ()
        return [b for b in data.minute(sym, d) if b.ts < decide]

    news = [n for n in data.news if n["published_at"] < decide] if "news" in strat.needs else []
    fundamentals = data.fundamentals_on(d) if "fundamentals" in strat.needs else {}

    def open_today(sym: str) -> Decimal | None:
        if not intraday:
            return None
        days = data.days_of(sym)
        i = bisect.bisect_left(days, d)
        return data.series(sym)[i].open if i < len(days) and days[i] == d else None

    return Context(
        decide,
        d,
        bars,
        index,
        fundamentals,
        news,
        minute,
        data.sectors,
        open_today,
        data.fundamentals_mode,
        data.news_mode,
    )


def _fill(
    strat: Strategy,
    data: Dataset,
    rules: Rules,
    sig: Signal,
    d: date,
    decide: datetime,
    intraday: bool,
    ex: Execution = LEGACY,
    tally: dict[str, int] | None = None,
) -> TradeRecord | None:
    if intraday:
        path = [b for b in data.minute(sig.symbol, d) if b.ts >= decide]
        valid = datetime.combine(d, time(15, 0), IST).astimezone(UTC)
    else:
        series = data.series(sig.symbol)
        i = bisect.bisect_right(data.days_of(sig.symbol), d)
        path = list(series[i : i + sig.holding_days_max + sig.valid_days + 2])
        valid = valid_until(d, sig.valid_days)
    if not path:
        return None
    pi = _paper(sig, path[0].ts, valid, intraday, ex)
    counts = tally if tally is not None else {}
    if sig.legs:
        if ex.cap is not None:  # the index path's volume says nothing about the option
            counts["volume_unknown"] = counts.get("volume_unknown", 0) + 1
            if ex.cap.missing_volume == "reject":
                counts["rejected"] = counts.get("rejected", 0) + 1
                return None
        pi = replace(pi, liquidity=None)
        if data.real_options is not None:
            real = data.real_options
            return realopt.option_trade(strat.id, sig, pi, path, data, real, rules, d)
        return synth.option_trade(strat.id, sig, pi, path, data, rules, d)
    res = simulate(pi, path, rules)
    for k, v in res.liquidity.items():
        counts[k] = counts.get(k, 0) + v
    if res.r_multiple is None or res.net_pnl is None or res.entry_at is None:
        return None
    return TradeRecord(
        strat.id,
        sig.symbol,
        d,
        sig.side,
        res.entry_at,
        res.exit_at or res.entry_at,
        res.exit_reason or "",
        res.entry_price or sig.entry,
        _avg_exit(res),
        res.r_multiple,
        res.net_pnl,
        False,
        sig.reasons,
        Decimal(0) if res.gross_pnl is None else res.gross_pnl - res.net_pnl,
    )
