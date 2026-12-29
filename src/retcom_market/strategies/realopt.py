"""Backtest option trades on real 1-minute option prices (md/optioncheck.py), NIFTY and BANKNIFTY.

Same signals, dates and exits as the modelled test (``synth``); only the premiums are real:
- entry: the first minute, within ``ENTRY_WAIT`` of the open, in which every leg traded;
- exit on expiry day: the payoff at the index close (cash settlement); before that, the last minute
  in which every leg traded;
- half the spread is paid per leg, in and out (the history has no bid and ask).
A week without those prices gives no trade and is counted. Nothing is filled in from the model.

The history is unofficial and lot sizes are today's, so this is a check shown beside the normal
evidence: like ``wide`` it never passes or fails a gate.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from retcom_market.advisor.costs import Segment, round_trip
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.paper import PaperInput, simulate
from retcom_market.advisor.rules import Rules
from retcom_market.md.optioncheck import OptionStore
from retcom_market.strategies import synth

if TYPE_CHECKING:
    from retcom_market.strategies.base import Signal, Strategy
    from retcom_market.strategies.engine import Dataset, TradeRecord

ENTRY_WAIT = timedelta(minutes=30)
EXIT_BACK = timedelta(minutes=30)
HOLIDAY_SHIFT = timedelta(days=3)  # a holiday moves the expiry earlier
Leg = tuple[str, int, str, int]  # buy|sell, strike, CE|PE, ratio


def supports(strat: Strategy) -> bool:
    return "options" in strat.needs


@dataclass
class RealOptions:
    store: OptionStore
    counts: dict[str, int] = field(default_factory=dict)

    def count(self, key: str) -> None:
        self.counts[key] = self.counts.get(key, 0) + 1

    def expiry(self, und: str, expected: date, after: date) -> date | None:
        ok = [e for e in self.store.expiries(und) if expected - HOLIDAY_SHIFT <= e <= expected]
        return ok[-1] if ok and ok[-1] > after else None

    def prices(
        self, und: str, expiry: date, legs: Sequence[Leg], a: datetime, b: datetime, last: bool
    ) -> tuple[datetime, list[Decimal]] | None:
        """All legs in one minute between ``a`` and ``b``: the first such minute, or the last."""
        got = [self.store.leg(und, expiry, k, kind, a, b) for _, k, kind, _ in legs]
        both = [t for t in got[0] if all(x.get(t, (0.0, 0))[1] > 0 for x in got)]
        if not both:
            return None
        t = max(both) if last else min(both)
        return t, [Decimal(str(x[t][0])) for x in got]

    def describe(self) -> dict[str, Any]:
        return {**self.counts, "expiry_files": len(self.store.used)}


def payoff(legs: Sequence[Leg], spot: Decimal) -> Decimal:
    return sum((_sign(s) * r * intrinsic(k, kind, spot) for s, k, kind, r in legs), Decimal(0))


def intrinsic(strike: int, kind: str, spot: Decimal) -> Decimal:
    return max(spot - strike if kind == "CE" else strike - spot, Decimal(0))


def _sign(side: str) -> int:
    return 1 if side == "buy" else -1


def max_loss(legs: Sequence[Leg], net: Decimal, spot: Decimal, stop: Decimal) -> Decimal:
    """Planned risk per unit: the loss at expiry at the stop, or the worst one within 20% of the
    index, whichever is smaller but positive (same rule as ``synth.planned_risk``)."""
    lo, hi = spot * Decimal("0.8"), spot * Decimal("1.2")
    grid = [lo + (hi - lo) * i / 200 for i in range(201)]
    grid += [Decimal(k) for _, k, _, _ in legs]  # the payoff bends exactly at the strikes
    worst = max(net - payoff(legs, x) for x in grid)
    ok = [x for x in (net - payoff(legs, stop), worst) if x > 0]
    return min(ok) if ok else Decimal(0)


def option_trade(
    sid: str,
    sig: Signal,
    pi: PaperInput,
    path: Sequence[Bar],
    data: Dataset,
    real: RealOptions,
    rules: Rules,
    d: date,
) -> TradeRecord | None:
    from retcom_market.strategies.engine import TradeRecord

    und = sig.symbol
    if und not in synth.STRIKE_STEP:
        raise synth.SynthError(f"options only on index underlyings, not {und}")
    synth.check_defined_risk(sig.legs)
    res = simulate(replace(pi, fill_segment=Segment.FUTURES), path, rules)
    if res.entry_at is None or res.entry_price is None or res.exit_at is None or not res.qty_closed:
        return None
    intraday = pi.timeframe == "intraday"
    first = res.entry_at.astimezone(synth.IST).date()
    shift = timedelta(days=7 if sig.meta.get("expiry") == "next_week" else 0)
    exp = real.expiry(und, synth.weekly_expiry(d) + shift, first - timedelta(days=int(intraday)))
    if exp is None:
        real.count("no_expiry_file")
        return None
    k0 = synth.atm(res.entry_price, synth.STRIKE_STEP[und])
    step = synth.STRIKE_STEP[und]
    legs: list[Leg] = [(s, k0 + off * step, kind, r) for s, kind, off, r in sig.legs]
    start = res.entry_at if intraday else synth._at(res.entry_at, time(9, 16))
    entry = real.prices(und, exp, legs, start, start + ENTRY_WAIT, last=False)
    if entry is None:
        real.count("no_entry_price")
        return None
    entry_at, p_in = entry
    close = datetime.combine(exp, time(15, 30), synth.IST).astimezone(UTC)
    exit_at = res.exit_at
    if not intraday:
        touched = res.exit_reason in ("stop", "target")
        exit_at = synth._at(exit_at, time(12, 0) if touched else time(15, 30))
    if exit_at >= close:  # held to expiry: settled at the index close of that day
        on_day = [b for b in path if b.ts.astimezone(synth.IST).date() == exp]
        if not on_day:
            real.count("no_index_on_expiry")
            return None
        exit_at = close
        p_out = [intrinsic(k, kind, on_day[-1].close) for _, k, kind, _ in legs]
    else:
        out = real.prices(und, exp, legs, max(entry_at, exit_at - EXIT_BACK), exit_at, last=True)
        if out is None:
            real.count("no_exit_price")
            return None
        exit_at, p_out = out
    v_in, v_out = (
        sum((_sign(s) * r * p for (s, _, _, r), p in zip(legs, px, strict=True)), Decimal(0))
        for px in (p_in, p_out)
    )
    half = synth.HALF_SPREAD_PCT / 100
    crossed = [sum((r * p for (*_, r), p in zip(legs, px, strict=True)), Decimal(0))
               for px in (p_in, p_out)]  # fmt: skip
    settled = exit_at == close
    haircut = (crossed[0] + (Decimal(0) if settled else crossed[1])) * half
    lot = data.lots.get(und, synth.DEFAULT_LOT)
    charges = Decimal(0)
    for (side, _, _, r), a, b in zip(legs, p_in, p_out, strict=True):
        buy, sell = (a, b) if side == "buy" else (b, a)
        charges += round_trip(
            rules,
            segment=Segment.OPTIONS,
            buy_value=buy * r * lot,
            sell_value=sell * r * lot,
            day=d,
        ).total
    net = (v_out - v_in - haircut) * lot - charges
    risk = max_loss(legs, v_in, res.entry_price, sig.stop) * lot
    if risk <= 0:
        real.count("no_risk")  # stale quotes: a structure cannot be free of risk
        return None
    real.count("priced")
    return TradeRecord(
        sid,
        und,
        d,
        sig.side,
        entry_at,
        exit_at,
        "expiry" if settled else res.exit_reason or "",
        v_in,
        v_out,
        (net / risk).quantize(Decimal("0.0001")),
        net.quantize(Decimal("0.01")),
        False,
        sig.reasons,
        charges.quantize(Decimal("0.01")),
    )
