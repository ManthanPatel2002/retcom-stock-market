"""Trade charges in INR (Decimal) for the advisor, backtests and risk estimates.

There is ONE charge model: ``sim.charges`` with the dated rules in ``sim/defaults/paper_rules.toml``
(the same code and file the live paper engine uses). This module only maps the advisor's
``Segment`` onto a simulator instrument + product and adds the legs up.

Each leg is one fully filled order, charged exactly as the paper engine charges a fill: brokerage
per executed order (Angel One: lower of Rs 20 or 0.1%, minimum Rs 5 for equity), STT, exchange,
SEBI, stamp, IPFT and GST, each rounded to paise as it is posted (ROUND_HALF_UP). Delivery sells add
the DP charge once per scrip per sell day. Each leg uses the rules in force on its own trade date.

Formulas: knowledge/01-history-and-basics/taxes-and-costs.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Literal

from retcom_market.advisor.rules import Rules
from retcom_market.sim.charges import dp_charge, fill_charges
from retcom_market.sim.rules import SimRules
from retcom_market.sim.types import Exchange, Instrument, Kind, Product, Side

PAISE = Decimal("0.01")
ZERO = Decimal(0)


class Segment(StrEnum):
    DELIVERY = "delivery"
    INTRADAY = "intraday"
    FUTURES = "futures"
    OPTIONS = "options"


# Advisor segment -> (simulator instrument kind, exchange, product). NSE/NFO: the advisor and the
# backtests only trade NSE equity and NSE F&O today.
_SEGMENT_MAP: dict[Segment, tuple[Kind, Exchange, Product]] = {
    Segment.DELIVERY: (Kind.EQ, Exchange.NSE, Product.CNC),
    Segment.INTRADAY: (Kind.EQ, Exchange.NSE, Product.MIS),
    Segment.FUTURES: (Kind.FUT, Exchange.NFO, Product.NRML),
    Segment.OPTIONS: (Kind.CE, Exchange.NFO, Product.NRML),
}


def segment_instrument(segment: Segment, symbol: str = "BACKTEST") -> tuple[Instrument, Product]:
    """A simulator instrument standing for one advisor segment (multiplier 1: values are rupees)."""
    kind, exchange, product = _SEGMENT_MAP[segment]
    return (
        Instrument(token=symbol, exchange=exchange, kind=kind, symbol=symbol, underlying=symbol),
        product,
    )


@dataclass(frozen=True)
class ChargeBreakdown:
    brokerage: Decimal
    stt: Decimal
    exchange: Decimal
    sebi: Decimal
    stamp: Decimal
    gst: Decimal
    dp: Decimal
    ipft: Decimal = ZERO
    currency: str = "INR"

    @property
    def total(self) -> Decimal:
        return (
            self.brokerage
            + self.stt
            + self.exchange
            + self.sebi
            + self.stamp
            + self.gst
            + self.dp
            + self.ipft
        )

    def rounded(self) -> dict[str, str]:
        parts = {k: quantize_inr(v) for k, v in self.__dict__.items() if isinstance(v, Decimal)}
        parts["total"] = quantize_inr(self.total)
        return {k: str(v) for k, v in parts.items()}


def quantize_inr(value: Decimal) -> Decimal:
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Leg:
    """One fully filled order: side, rupee value (premium value for options) and trade date."""

    side: Literal["buy", "sell"]
    value: Decimal
    day: date


_KEYS = ("brokerage", "stt", "exchange", "sebi", "stamp", "gst", "dp", "ipft")


def trade_charges(
    rules: Rules | SimRules,
    *,
    segment: Segment,
    legs: Sequence[Leg],
    broker: str = "angelone",
) -> ChargeBreakdown:
    """Charges for a trade made of separate orders (entry, then one order per exit).

    A zero-value leg (position still open, or option expired worthless) adds nothing.
    """
    sim = rules if isinstance(rules, SimRules) else rules.sim
    inst, product = segment_instrument(segment)
    tot = dict.fromkeys(_KEYS, ZERO)
    sell_days: set[date] = set()
    for leg in legs:
        if leg.value < 0:
            raise ValueError("trade values must be >= 0")
        if leg.value == 0:
            continue
        side = Side.BUY if leg.side == "buy" else Side.SELL
        parts = fill_charges(
            sim,
            inst,
            side=side,
            qty=1,
            price=leg.value,
            product=product,
            day=leg.day,
            broker=broker,
        )
        for k, v in parts.items():
            tot[k] += v
        if side is Side.SELL and product is Product.CNC:
            sell_days.add(leg.day)
    for d in sorted(sell_days):  # DP: once per scrip per delivery-sell day
        dp = dp_charge(sim, broker, d)
        tot["dp"] += dp["dp"]
        tot["gst"] += dp["gst"]
    return ChargeBreakdown(
        brokerage=tot["brokerage"],
        stt=tot["stt"],
        exchange=tot["exchange"],
        sebi=tot["sebi"],
        stamp=tot["stamp"],
        gst=tot["gst"],
        dp=tot["dp"],
        ipft=tot["ipft"],
    )


def round_trip(
    rules: Rules | SimRules,
    *,
    segment: Segment,
    buy_value: Decimal,
    sell_value: Decimal,
    day: date,
    broker: str = "angelone",
    buy_day: date | None = None,
) -> ChargeBreakdown:
    """Charges for one buy order and one sell order. For options, values are premium turnover.

    ``day`` is the sell (exit) date; ``buy_day`` the buy date (defaults to ``day``).
    """
    if buy_value < 0 or sell_value < 0:
        raise ValueError("trade values must be >= 0")
    return trade_charges(
        rules,
        segment=segment,
        legs=(Leg("buy", buy_value, buy_day or day), Leg("sell", sell_value, day)),
        broker=broker,
    )
