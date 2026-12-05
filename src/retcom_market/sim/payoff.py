"""Multi-leg option strategy payoff at expiry: P&L curve, max profit/loss, breakevens, net
premium (knowledge/01-history-and-basics/option-strategies.md). Used by the strategy builder.

Payoff is piecewise linear in the underlying, so max/min are found exactly at 0, every strike,
and the slopes beyond the outermost strikes (unbounded if the slope is non-zero there).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from retcom_market.sim.types import ZERO, Instrument, Kind, Side


@dataclass(frozen=True)
class PayoffLeg:
    inst: Instrument  # option (CE/PE) or future
    side: Side
    qty: int  # units
    price: Decimal  # entry premium (options) or entry price (futures)


@dataclass(frozen=True)
class PayoffSummary:
    net_premium: Decimal  # + credit received, - debit paid
    max_profit: Decimal | None  # None = unlimited
    max_loss: Decimal | None  # None = unlimited (as a negative number otherwise)
    breakevens: tuple[Decimal, ...]
    points: tuple[tuple[Decimal, Decimal], ...]  # (underlying, P&L) curve for charting
    risk_reward: Decimal | None


def leg_pnl(leg: PayoffLeg, s: Decimal) -> Decimal:
    inst = leg.inst
    sign = leg.side.sign
    if inst.kind is Kind.FUT:
        return (s - leg.price) * leg.qty * sign * inst.multiplier
    if inst.strike is None:
        raise ValueError("option leg needs a strike")
    k = inst.strike
    intrinsic = max(s - k, ZERO) if inst.kind is Kind.CE else max(k - s, ZERO)
    return (intrinsic - leg.price) * leg.qty * sign * inst.multiplier


def total_pnl(legs: list[PayoffLeg], s: Decimal) -> Decimal:
    return sum((leg_pnl(lg, s) for lg in legs), ZERO)


def _slope_up(legs: list[PayoffLeg]) -> Decimal:
    """d(P&L)/dS for S above every strike."""
    sl = ZERO
    for lg in legs:
        m = lg.qty * lg.side.sign * lg.inst.multiplier
        if lg.inst.kind in (Kind.FUT, Kind.CE):
            sl += m
    return sl


def summarize(legs: list[PayoffLeg], spot: Decimal, points: int = 61) -> PayoffSummary:
    if not legs:
        raise ValueError("no legs")
    strikes = sorted({lg.inst.strike for lg in legs if lg.inst.strike is not None} | {spot})
    knots = [ZERO, *strikes]
    vals = [total_pnl(legs, k) for k in knots]
    up = _slope_up(legs)
    max_p: Decimal | None = max(vals)
    max_l: Decimal | None = min(vals)
    if up > 0:
        max_p = None
    elif up < 0:
        max_l = None
    # breakevens: sign changes between knots, and beyond the last knot
    bes: list[Decimal] = []
    for (a, va), (b, vb) in zip(
        zip(knots, vals, strict=True), zip(knots[1:], vals[1:], strict=True), strict=False
    ):
        if va == 0 and a not in bes and a > 0:
            bes.append(a)
        if (va < 0 < vb) or (va > 0 > vb):
            bes.append(a + (b - a) * (-va) / (vb - va))
    last, vlast = knots[-1], vals[-1]
    if vlast == 0 and last not in bes:
        bes.append(last)
    if up != 0 and (vlast < 0 < up or vlast > 0 > up):
        bes.append(last - vlast / up)
    q = Decimal("0.01")
    lo = min(strikes) * Decimal("0.85")
    hi = max(strikes) * Decimal("1.15")
    step = (hi - lo) / (points - 1)
    curve = tuple(
        (lo + step * i, total_pnl(legs, lo + step * i).quantize(q)) for i in range(points)
    )
    net = sum(
        (
            lg.price * lg.qty * lg.inst.multiplier * (-lg.side.sign)
            for lg in legs
            if lg.inst.is_option
        ),
        ZERO,
    )
    rr = None
    if max_p is not None and max_l is not None and max_l < 0 < max_p:
        rr = (max_p / -max_l).quantize(q)
    return PayoffSummary(
        net.quantize(q),
        max_p.quantize(q) if max_p is not None else None,
        max_l.quantize(q) if max_l is not None else None,
        tuple(sorted(b.quantize(q) for b in bes)),
        curve,
        rr,
    )
