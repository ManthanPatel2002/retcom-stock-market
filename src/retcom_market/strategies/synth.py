"""Synthetic option pricing for backtests (strategies/PLAN-5-STYLES.md "Honest limits").

Angel One has no history for expired contracts, so option strategies #4/#5 are researched on
Black-Scholes prices of the index with India VIX (previous close) as IV, plus a skew add-on per
strike away from ATM and a bid/ask haircut. Every trade is labelled ``synthetic=True``; synthetic
results never promote a strategy (forward paper with real prices decides).

[Changes often] Weekly expiry: NIFTY Tuesday from 2025-09-01, Thursday before (knowledge
19-events/event-calendar.md). Exchange holidays are ignored here (expiry moves a day earlier in
reality); the error is at most one day of theta on a few weeks per year.
[Uncertain] RISK_FREE, SKEW_PER_STRIKE and HALF_SPREAD_PCT are modelling choices, not facts.
"""

from __future__ import annotations

import bisect
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from retcom_market.advisor.costs import Segment, round_trip
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.paper import PaperInput, simulate
from retcom_market.advisor.rules import Rules
from retcom_market.sim.pricing import bs_spot

if TYPE_CHECKING:
    from retcom_market.strategies.base import Signal
    from retcom_market.strategies.engine import Dataset, TradeRecord

IST = ZoneInfo("Asia/Kolkata")
RISK_FREE = 0.065
SKEW_PER_STRIKE = 0.01  # +1% relative IV per strike step away from ATM (smile proxy)
HALF_SPREAD_PCT = Decimal("0.5")  # pay 0.5% over mid to buy, receive 0.5% under mid to sell
STRIKE_STEP = {"NIFTY": 50, "BANKNIFTY": 100, "FINNIFTY": 50, "MIDCPNIFTY": 25, "SENSEX": 100}
DEFAULT_LOT = 75  # [Changes often] used only when the dataset has no lot size for the underlying
TUESDAY_FROM = date(2025, 9, 1)
MIN_YEARS = 1.0 / (365 * 24 * 4)  # 15 minutes


class SynthError(ValueError):
    pass


def weekly_expiry(d: date) -> date:
    """Next weekly expiry on or after ``d`` (NIFTY rule)."""
    wd = 1 if d >= TUESDAY_FROM else 3
    return d + timedelta(days=(wd - d.weekday()) % 7)


def atm(spot: Decimal, step: int) -> int:
    return int((spot / step).quantize(Decimal(1), rounding=ROUND_HALF_UP)) * step


def years_between(a: datetime, expiry: date) -> float:
    close = datetime.combine(expiry, time(15, 30), IST).astimezone(UTC)
    return max((close - a).total_seconds() / (365 * 86400), 0.0)


def iv_on(vix: Sequence[Bar], d: date) -> float:
    """Previous trading day's India VIX close as a decimal (look-ahead safe)."""
    days = [b.ts.astimezone(IST).date() for b in vix]
    i = bisect.bisect_left(days, d) - 1
    if i < 0:
        raise SynthError("no India VIX before this day")
    return float(vix[i].close) / 100


def price(spot: Decimal, strike: int, kind: str, years: float, iv: float, away: int) -> Decimal:
    sigma = iv * (1 + SKEW_PER_STRIKE * abs(away))
    if years < MIN_YEARS:
        years = 0.0
    v = bs_spot(float(spot), float(strike), years, sigma, RISK_FREE, kind == "CE")
    return Decimal(str(round(v, 2)))


def check_defined_risk(legs: Sequence[tuple[str, str, int, int]]) -> None:
    """No naked shorts: for each type, sold quantity ≤ bought quantity (spreads/flies/condors)."""
    for kind in ("CE", "PE"):
        sold = sum(r for side, k, _, r in legs if k == kind and side == "sell")
        bought = sum(r for side, k, _, r in legs if k == kind and side == "buy")
        if sold > bought:
            raise SynthError("naked short options are not allowed")
    if any(r <= 0 for *_, r in legs) or any(k not in ("CE", "PE") for _, k, _, _ in legs):
        raise SynthError("bad leg")


def structure_value(
    legs: Sequence[tuple[str, int, str, int]],
    spot: Decimal,
    years: float,
    iv: float,
    atm_k: int,
    step: int,
) -> Decimal:
    """Mid value per unit of underlying (long +, short -). Legs: side, strike, kind, ratio."""
    tot = Decimal(0)
    for side, k, kind, ratio in legs:
        v = price(spot, k, kind, years, iv, (k - atm_k) // step)
        tot += v * ratio if side == "buy" else -v * ratio
    return tot


def option_trade(
    sid: str,
    sig: Signal,
    pi: PaperInput,
    path: Sequence[Bar],
    data: Dataset,
    rules: Rules,
    d: date,
) -> TradeRecord | None:
    """Simulate the underlying with the signal's levels, then price the legs at entry and exit."""
    from retcom_market.strategies.engine import TradeRecord

    und = sig.symbol
    if und not in STRIKE_STEP:
        raise SynthError(f"synthetic options only on index underlyings, not {und}")
    check_defined_risk(sig.legs)
    # The bars are the index, not an option: index-level fills use the index-future fill class;
    # the option bid/ask is charged below as HALF_SPREAD_PCT per leg, in and out.
    res = simulate(replace(pi, fill_segment=Segment.FUTURES), path, rules)
    if res.entry_at is None or res.entry_price is None or res.exit_at is None or not res.qty_closed:
        return None
    step, lot = STRIKE_STEP[und], data.lots.get(und, DEFAULT_LOT)
    expiry = (
        weekly_expiry(d)
        if sig.meta.get("expiry") != "next_week"
        else weekly_expiry(d) + timedelta(days=7)
    )
    iv = iv_on(data.index["INDIAVIX"], d)
    k0 = atm(res.entry_price, step)
    legs = [(side, k0 + off * step, kind, ratio) for side, kind, off, ratio in sig.legs]
    entry_at, exit_at = res.entry_at, res.exit_at
    if pi.timeframe != "intraday":
        # Daily bars carry the day's start as ts: entries fill at the open, close-based exits
        # (time stop, invalidation) at the close, stop/target touches mid-session.
        entry_at = _at(entry_at, time(9, 15))
        exit_at = _at(
            exit_at, time(12, 0) if res.exit_reason in ("stop", "target") else time(15, 30)
        )
    exit_at = min(exit_at, datetime.combine(expiry, time(15, 30), IST).astimezone(UTC))
    t_in = years_between(entry_at, expiry)
    exit_spot = res.exit_value / res.qty_closed
    t_out = years_between(exit_at, expiry)
    v_in = structure_value(legs, res.entry_price, t_in, iv, k0, step)
    v_out = structure_value(legs, exit_spot, t_out, iv, k0, step)
    # Haircut: every leg crosses half the spread on the way in and again on the way out.
    gross_legs = sum(
        price(res.entry_price, k, kind, t_in, iv, (k - k0) // step) * r for _, k, kind, r in legs
    )
    gross_out = sum(
        price(exit_spot, k, kind, t_out, iv, (k - k0) // step) * r for _, k, kind, r in legs
    )
    haircut = (gross_legs + gross_out) * HALF_SPREAD_PCT / 100
    pnl_unit = v_out - v_in - haircut
    charges = Decimal(0)
    for side, k, kind, r in legs:
        a = price(res.entry_price, k, kind, t_in, iv, (k - k0) // step) * r * lot
        b = price(exit_spot, k, kind, t_out, iv, (k - k0) // step) * r * lot
        buy_v, sell_v = (a, b) if side == "buy" else (b, a)
        charges += round_trip(
            rules, segment=Segment.OPTIONS, buy_value=buy_v, sell_value=sell_v, day=d
        ).total
    net = pnl_unit * lot - charges
    risk = planned_risk(legs, res.entry_price, sig.stop, t_in, iv, k0, step, v_in) * lot
    if risk <= 0:
        return None
    return TradeRecord(
        sid,
        und,
        d,
        sig.side,
        entry_at,
        exit_at,
        res.exit_reason or "",
        v_in,
        v_out,
        (net / risk).quantize(Decimal("0.0001")),
        net.quantize(Decimal("0.01")),
        True,
        sig.reasons,
        charges.quantize(Decimal("0.01")),
    )


def _at(ts: datetime, t: time) -> datetime:
    return datetime.combine(ts.astimezone(IST).date(), t, IST).astimezone(UTC)


def planned_risk(
    legs: Sequence[tuple[str, int, str, int]],
    entry_spot: Decimal,
    stop_spot: Decimal,
    years: float,
    iv: float,
    k0: int,
    step: int,
    v_in: Decimal,
) -> Decimal:
    """Loss per unit if the underlying stop is hit right away; for wide/no stops (weekly
    structures held to expiry) the worst expiry payoff over ±20% of spot instead, whichever is
    smaller but positive."""
    at_stop = v_in - structure_value(legs, stop_spot, years, iv, k0, step)
    lo, hi = entry_spot * Decimal("0.8"), entry_spot * Decimal("1.2")
    grid = [lo + (hi - lo) * i / 200 for i in range(201)]
    worst = max(v_in - structure_value(legs, s, 0.0, iv, k0, step) for s in grid)
    cands = [x for x in (at_stop, worst) if x > 0]
    return min(cands) if cands else Decimal(0)
