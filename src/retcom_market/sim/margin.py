"""Margin estimate model (decision D3): the same code in backtest and paper.

knowledge/02-official-sources/margin-rules.md:
- Cash delivery (CNC): full value (handled by the ledger as cash, not margin).
- Cash intraday (MIS): value / leverage, never below VaR+ELM floor (20%).
- Long options: premium (paid in cash; no margin).
- Futures and short options: SPAN-like scan + exposure margin. The scan reprices every derivative on
  the same underlying under price moves of +/- span_pct (7 steps, x vol up/down) and two extreme
  moves (2 x range, 35% weight); the worst portfolio loss is the scan margin, so hedges get
  their benefit automatically. Short options also have a minimum (short_option_min_pct).
- Stock F&O in expiry week: delivery margin add-on (physical settlement).
Parameters are dated defaults, calibrated daily against Angel One's margin API.
Scenario maths uses float analytics (pricing.py); results return as Decimal (rupees, 2 dp).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from retcom_market.sim.pricing import black76
from retcom_market.sim.rules import SimRules
from retcom_market.sim.types import ZERO, AssetClass, Instrument, Kind, Product

DEFAULT_IV = 0.20
RISK_FREE = 0.065
SCAN_STEPS = (-1.0, -2 / 3, -1 / 3, 0.0, 1 / 3, 2 / 3, 1.0)
EXTREME_MULT = 2.0
EXTREME_WEIGHT = 0.35


@dataclass(frozen=True)
class MarginLeg:
    inst: Instrument
    qty: int  # signed: + long, - short
    price: Decimal  # current price of this instrument
    product: Product
    iv: float | None = None  # option IV if known


@dataclass(frozen=True)
class MarginResult:
    total: Decimal
    span: Decimal
    exposure: Decimal
    intraday_equity: Decimal
    delivery_addon: Decimal


def margin_class(inst: Instrument) -> str:
    if inst.asset_class is AssetClass.COMMODITY:
        return "commodity"
    if inst.asset_class is AssetClass.CURRENCY:
        return "currency"
    return "index" if inst.is_index_underlying else "stock"


def _years(expiry: date | None, day: date) -> float:
    if expiry is None:
        return 0.0
    return max((expiry - day).days + 0.25, 0.02) / 365.0


def _value(leg: MarginLeg, u: float, day: date, vol_shift: float) -> float:
    inst = leg.inst
    if inst.kind is Kind.FUT:
        return u
    if inst.strike is None:
        raise ValueError("inst.strike is required")
    iv = max((leg.iv or DEFAULT_IV) + vol_shift, 0.01)
    return black76(
        u, float(inst.strike), _years(inst.expiry, day), iv, RISK_FREE, inst.kind is Kind.CE
    )


def _rs(x: float | Decimal) -> Decimal:
    return Decimal(repr(x) if isinstance(x, float) else x).quantize(Decimal("0.01"), ROUND_HALF_UP)


def derivative_group_margin(
    legs: list[MarginLeg], underlying_price: Decimal, rules: SimRules, day: date
) -> tuple[Decimal, Decimal]:
    """(scan, exposure) for derivative legs on one underlying."""
    if not legs:
        return ZERO, ZERO
    cls = rules.margin_class(margin_class(legs[0].inst))
    u0 = float(underlying_price)
    if u0 <= 0:
        raise ValueError("underlying price must be > 0")
    rng = float(cls.span_pct) * u0
    vscan = float(rules.margin.vol_scan)
    base = {id(lg): _value(lg, u0, day, 0.0) for lg in legs}
    worst = 0.0
    scenarios = [(s * rng, dv, 1.0) for s in SCAN_STEPS for dv in (vscan, -vscan)]
    scenarios += [
        (EXTREME_MULT * rng, 0.0, EXTREME_WEIGHT),
        (-EXTREME_MULT * rng, 0.0, EXTREME_WEIGHT),
    ]
    for move, dv, w in scenarios:
        u = max(u0 + move, 0.01)
        pnl = 0.0
        for lg in legs:
            pnl += lg.qty * float(lg.inst.multiplier) * (_value(lg, u, day, dv) - base[id(lg)])
        worst = max(worst, -pnl * w)
    exposure = 0.0
    exp_pct = float(cls.exposure_pct)
    short_units = 0.0
    long_units = 0.0
    for lg in legs:
        mult = float(lg.inst.multiplier)
        if lg.inst.kind is Kind.FUT:
            exposure += exp_pct * abs(lg.qty) * mult * float(lg.price)
        elif lg.qty < 0:
            short_units += abs(lg.qty) * mult
            exposure += exp_pct * u0 * abs(lg.qty) * mult
        else:
            long_units += lg.qty * mult
    # SPAN short-option minimum applies to *net* short options (covered shorts are scanned).
    net_short = max(short_units - long_units, 0.0)
    short_min = float(rules.margin.short_option_min_pct) * u0 * net_short
    only_long_options = all(lg.inst.is_option and lg.qty > 0 for lg in legs)
    if only_long_options:
        return ZERO, ZERO
    return _rs(max(worst, short_min)), _rs(exposure)


def delivery_addon(
    leg: MarginLeg, underlying_price: Decimal, rules: SimRules, day: date
) -> Decimal:
    """Stock F&O physical-settlement margin in the last 4 calendar days before expiry."""
    inst = leg.inst
    if inst.is_index_underlying or inst.asset_class is not AssetClass.EQUITY or inst.expiry is None:
        return ZERO
    days_left = (inst.expiry - day).days
    steps = rules.margin.expiry_week_delivery  # for days_left = 4, 3, 2, 1 (and 0)
    if days_left > len(steps) or days_left < 0:
        return ZERO
    pct = steps[min(len(steps) - days_left, len(steps) - 1)]
    if inst.kind is Kind.FUT:
        exposed = True
    else:
        if inst.strike is None:
            raise ValueError("inst.strike is required")
        itm_call = inst.kind is Kind.CE and underlying_price > inst.strike
        itm_put = inst.kind is Kind.PE and underlying_price < inst.strike
        exposed = itm_call or itm_put
    if not exposed:
        return ZERO
    return _rs(pct * abs(leg.qty) * inst.multiplier * underlying_price)


def intraday_equity_margin(value: Decimal, leverage: Decimal | None, rules: SimRules) -> Decimal:
    lev = leverage if leverage and leverage > 0 else rules.margin.default_mis_leverage
    return _rs(max(abs(value) / lev, abs(value) * rules.margin.min_var_elm))


def portfolio_margin(
    legs: list[MarginLeg],
    underlying_prices: dict[str, Decimal],
    rules: SimRules,
    day: date,
    mis_leverage: dict[str, Decimal] | None = None,
) -> MarginResult:
    """Total margin blocked for the open (non-CNC) legs of one account."""
    lev = mis_leverage or {}
    groups: dict[str, list[MarginLeg]] = defaultdict(list)
    intraday = ZERO
    addon = ZERO
    for lg in legs:
        if lg.qty == 0:
            continue
        if lg.inst.kind is Kind.EQ:
            if lg.product is Product.MIS:
                intraday += intraday_equity_margin(
                    lg.inst.value(lg.price, abs(lg.qty)), lev.get(lg.inst.token), rules
                )
            continue
        groups[lg.inst.underlying].append(lg)
    span = ZERO
    exposure = ZERO
    for und, gl in groups.items():
        up = underlying_prices.get(und)
        if up is None:
            raise KeyError(f"no underlying price for {und}")
        s, e = derivative_group_margin(gl, up, rules, day)
        span += s
        exposure += e
        for lg in gl:
            addon += delivery_addon(lg, up, rules, day)
    return MarginResult(span + exposure + intraday + addon, span, exposure, intraday, addon)
