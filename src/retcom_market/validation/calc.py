"""Trade math used by both the chat tools and the validator, so the model and the checker
use one formula. Decimal only; prices are rounded to the tick, quantities to whole lots.

- risk_reward: R per target = (target − entry) / (entry − stop) for a long, mirrored for a short.
- position_size: same rule as ``advisor.risk.evaluate``: budget = capital × risk% covers the loss
  to the stop plus round-trip costs (``advisor.costs.round_trip``), capped by max position %.
- option_payoff: payoff at expiry of up to 4 option legs (piecewise linear, so the extremes and
  breakevens are exact at the strike breakpoints)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from itertools import pairwise
from typing import Literal

from retcom_market.advisor.costs import Segment, round_trip
from retcom_market.advisor.rules import Rules

Side = Literal["long", "short"]
Q2 = Decimal("0.01")


def to_tick(x: Decimal, tick: Decimal) -> Decimal:
    return (x / tick).to_integral_value(rounding=ROUND_HALF_UP) * tick


@dataclass
class RiskReward:
    side: Side
    entry: Decimal
    stop: Decimal
    risk_per_unit: Decimal
    risk_pct: Decimal  # stop distance as % of entry
    r_multiples: list[Decimal]
    errors: list[str] = field(default_factory=list)


def risk_reward(
    side: Side, entry: Decimal, stop: Decimal, targets: Sequence[Decimal], tick: Decimal
) -> RiskReward:
    errors: list[str] = []
    if entry <= 0 or stop <= 0 or any(t <= 0 for t in targets) or tick <= 0:
        raise ValueError("prices and tick must be positive")
    e, s = to_tick(entry, tick), to_tick(stop, tick)
    ts = [to_tick(t, tick) for t in targets]
    sign = 1 if side == "long" else -1
    risk = (e - s) * sign
    if risk <= 0:
        errors.append("stop_on_wrong_side")  # long: stop must be below entry; short: above
        return RiskReward(side, e, s, abs(e - s), Decimal(0), [], errors)
    rs = []
    for t in ts:
        r = (t - e) * sign / risk
        if r <= 0:
            errors.append("target_on_wrong_side")
        rs.append(r.quantize(Q2, ROUND_HALF_UP))
    return RiskReward(side, e, s, risk, (risk / e * 100).quantize(Q2, ROUND_HALF_UP), rs, errors)


@dataclass
class Size:
    lots: int
    quantity: int
    position_value: Decimal
    risk_inr: Decimal  # loss to the stop + estimated round-trip costs
    costs_inr: Decimal
    budget_inr: Decimal
    capped_by: str | None  # "max_position_pct" | None
    reason: str | None  # why the size is zero


def position_size(
    *,
    capital: Decimal,
    risk_pct: Decimal,
    max_position_pct: Decimal,
    side: Side,
    entry: Decimal,
    stop: Decimal,
    lot_size: int,
    segment: Segment,
    rules: Rules,
    day: date,
) -> Size:
    if capital <= 0 or entry <= 0 or stop <= 0 or lot_size < 1:
        raise ValueError("capital, prices and lot size must be positive")
    if not (Decimal(0) < risk_pct <= 5) or not (Decimal(0) < max_position_pct <= 100):
        raise ValueError("risk_pct must be in (0, 5] and max_position_pct in (0, 100]")
    per_unit = (entry - stop) if side == "long" else (stop - entry)
    budget = capital * risk_pct / 100
    if per_unit <= 0:
        return Size(0, 0, Decimal(0), Decimal(0), Decimal(0), budget, None, "stop_on_wrong_side")

    def costs(qty: int) -> Decimal:
        ev, sv = entry * qty, stop * qty
        buy, sell = (ev, sv) if side == "long" else (sv, ev)
        return round_trip(rules, segment=segment, buy_value=buy, sell_value=sell, day=day).total

    per_lot = per_unit * lot_size
    lots = int((budget / per_lot).to_integral_value(rounding=ROUND_FLOOR))
    while lots > 0 and per_lot * lots + costs(lot_size * lots) > budget:
        lots -= 1
    capped = None
    cap_lots = int(
        (capital * max_position_pct / 100 / (entry * lot_size)).to_integral_value(
            rounding=ROUND_FLOOR
        )
    )
    if cap_lots < lots:
        lots, capped = cap_lots, "max_position_pct"
    qty = max(lots, 0) * lot_size
    c = costs(qty) if qty else Decimal(0)
    reason = None if qty else "risk_budget_below_one_lot"
    return Size(
        lots=max(lots, 0),
        quantity=qty,
        position_value=(entry * qty).quantize(Q2, ROUND_HALF_UP),
        risk_inr=(per_unit * qty + c).quantize(Q2, ROUND_HALF_UP),
        costs_inr=c.quantize(Q2, ROUND_HALF_UP),
        budget_inr=budget.quantize(Q2, ROUND_HALF_UP),
        capped_by=capped,
        reason=reason,
    )


@dataclass(frozen=True)
class OptionLeg:
    kind: Literal["CE", "PE"]
    strike: Decimal
    side: Literal["buy", "sell"]
    premium: Decimal
    lots: int


@dataclass
class Payoff:
    net_premium: Decimal  # > 0 = paid (debit), < 0 = received (credit), for all lots
    max_profit: Decimal | None  # None = unlimited
    max_loss: Decimal | None  # None = unlimited (a positive number = loss)
    breakevens: list[Decimal]
    points: list[tuple[Decimal, Decimal]]  # (underlying at expiry, P&L)


def _leg_pnl(leg: OptionLeg, s: Decimal, lot_size: int) -> Decimal:
    intrinsic = (
        max(s - leg.strike, Decimal(0)) if leg.kind == "CE" else max(leg.strike - s, Decimal(0))
    )
    sign = 1 if leg.side == "buy" else -1
    return sign * (intrinsic - leg.premium) * leg.lots * lot_size


def option_payoff(legs: Sequence[OptionLeg], lot_size: int) -> Payoff:
    if not legs or len(legs) > 4 or lot_size < 1:
        raise ValueError("1 to 4 legs and a positive lot size")
    if any(lg.strike <= 0 or lg.premium < 0 or lg.lots < 1 for lg in legs):
        raise ValueError("strike > 0, premium >= 0 and lots >= 1")

    def pnl(s: Decimal) -> Decimal:
        return sum((_leg_pnl(lg, s, lot_size) for lg in legs), Decimal(0))

    strikes = sorted({lg.strike for lg in legs})
    xs = [Decimal(0), *strikes, strikes[-1] * 2]
    pts = [(x, pnl(x)) for x in xs]
    # Slope beyond the highest strike: net long calls (units) decide unbounded profit or loss.
    slope_up = sum(((1 if lg.side == "buy" else -1) * lg.lots for lg in legs if lg.kind == "CE"), 0)
    vals = [v for _, v in pts]
    max_profit = None if slope_up > 0 else max(vals)
    max_loss = None if slope_up < 0 else -min(vals)
    bes: list[Decimal] = []
    for (x0, y0), (x1, y1) in pairwise(pts):
        if y0 == 0:
            bes.append(x0)
        elif (y0 < 0 < y1) or (y1 < 0 < y0):
            bes.append((x0 + (x1 - x0) * (-y0) / (y1 - y0)).quantize(Q2, ROUND_HALF_UP))
    if pts[-1][1] == 0:
        bes.append(pts[-1][0])
    net = sum(
        ((1 if lg.side == "buy" else -1) * lg.premium * lg.lots * lot_size for lg in legs),
        Decimal(0),
    )
    return Payoff(
        net_premium=net,
        max_profit=max_profit,
        max_loss=None if max_loss is None else max(max_loss, Decimal(0)),
        breakevens=sorted(set(bes)),
        points=pts,
    )
