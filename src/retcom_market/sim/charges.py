"""Per-fill charges (INR, Decimal, unrounded until the output boundary).

Formulas: knowledge/01-history-and-basics/taxes-and-costs.md; rates from the dated rules table.
Brokerage is per *executed order*: the order carries its cumulative brokerage so partial fills
are charged only the increment.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from retcom_market.sim.rules import SimRules
from retcom_market.sim.types import ZERO, AssetClass, Instrument, Kind, Product, Side

PAISE = Decimal("0.01")
CRORE = Decimal("10000000")


def q_inr(v: Decimal) -> Decimal:
    return v.quantize(PAISE, rounding=ROUND_HALF_UP)


def charge_key(inst: Instrument, product: Product) -> str:
    ac = inst.asset_class
    if inst.kind is Kind.EQ:
        return "eq_delivery" if product is Product.CNC else "eq_intraday"
    opt = inst.is_option
    if ac is AssetClass.CURRENCY:
        return "cur_opt" if opt else "cur_fut"
    if ac is AssetClass.COMMODITY:
        return "com_opt" if opt else "com_fut"
    return "opt" if opt else "fut"


def brokerage_for_order(
    rules: SimRules, inst: Instrument, broker: str, order_value: Decimal, day: date
) -> Decimal:
    """Total brokerage for an executed order of cumulative ``order_value`` (0 if nothing filled)."""
    if order_value <= 0:
        return ZERO
    b = rules.broker(broker, day)
    if inst.kind is Kind.EQ:
        return min(b.equity_cap, max(b.equity_min, order_value * b.equity_pct))
    return b.derivative_flat


def fill_charges(
    rules: SimRules,
    inst: Instrument,
    *,
    side: Side,
    qty: int,
    price: Decimal,
    product: Product,
    day: date,
    broker: str,
    order_value_before: Decimal = ZERO,
    brokerage_before: Decimal = ZERO,
) -> dict[str, Decimal]:
    """Charges for one fill. ``*_before`` = what the same order already filled/paid."""
    if qty <= 0 or price < 0:
        raise ValueError("fill needs qty > 0 and price >= 0")
    value = inst.value(price, qty)
    row = rules.charge_row(charge_key(inst, product), day)
    com = rules.common
    brokerage = (
        brokerage_for_order(rules, inst, broker, order_value_before + value, day) - brokerage_before
    )
    brokerage = max(brokerage, ZERO)
    stt = value * (row.stt_buy if side is Side.BUY else row.stt_sell)
    stamp = value * row.stamp_buy if side is Side.BUY else ZERO
    exch = value * row.exch.get(inst.exchange.value, ZERO)
    sebi = value * com.sebi_per_crore / CRORE
    ipft = value * row.ipft
    brokerage, stt, stamp, exch, sebi, ipft = (
        q_inr(v) for v in (brokerage, stt, stamp, exch, sebi, ipft)
    )
    gst = q_inr((brokerage + exch + sebi + ipft) * com.gst)
    # Each component is rounded to paise (ROUND_HALF_UP) as it is posted to the ledger.
    return {
        "brokerage": brokerage,
        "stt": stt,
        "exchange": exch,
        "sebi": sebi,
        "stamp": stamp,
        "ipft": ipft,
        "gst": gst,
    }


def exercise_charges(
    rules: SimRules, inst: Instrument, *, qty: int, intrinsic: Decimal, day: date, broker: str
) -> dict[str, Decimal]:
    """Charges when a long ITM option is exercised at expiry: STT on intrinsic value + brokerage
    (Angel charges brokerage on exercised contracts)."""
    if qty <= 0 or intrinsic <= 0 or not inst.is_option:
        return {}
    row = rules.charge_row(charge_key(inst, Product.NRML), day)
    value = intrinsic * qty * inst.multiplier
    brokerage = rules.broker(broker, day).derivative_flat
    gst = brokerage * rules.common.gst
    return {
        "stt": q_inr(value * row.stt_exercise),
        "brokerage": q_inr(brokerage),
        "gst": q_inr(gst),
    }


def dp_charge(rules: SimRules, broker: str, day: date) -> dict[str, Decimal]:
    """DP charge for one scrip debited from holdings on a day (CNC sell)."""
    b = rules.broker(broker, day)
    return {"dp": q_inr(b.dp_per_sell_scrip), "gst": q_inr(b.dp_per_sell_scrip * rules.common.gst)}
