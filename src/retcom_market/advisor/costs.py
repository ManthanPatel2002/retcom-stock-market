"""Round-trip trading charges in INR (Decimal).

Formulas: knowledge/01-history-and-basics/taxes-and-costs.md.

Statutory charges come from the dated rules table. Brokerage comes from the broker profile.
Rounding happens only at the output boundary (``quantize_inr``), ROUND_HALF_UP to paise.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from retcom_market.advisor.rules import Rules

PAISE = Decimal("0.01")
CRORE = Decimal("10000000")


class Segment(StrEnum):
    DELIVERY = "delivery"
    INTRADAY = "intraday"
    FUTURES = "futures"
    OPTIONS = "options"


@dataclass(frozen=True)
class ChargeBreakdown:
    brokerage: Decimal
    stt: Decimal
    exchange: Decimal
    sebi: Decimal
    stamp: Decimal
    gst: Decimal
    dp: Decimal
    currency: str = "INR"

    @property
    def total(self) -> Decimal:
        return (
            self.brokerage + self.stt + self.exchange + self.sebi + self.stamp + self.gst + self.dp
        )

    def rounded(self) -> dict[str, str]:
        parts = {k: quantize_inr(v) for k, v in self.__dict__.items() if isinstance(v, Decimal)}
        parts["total"] = quantize_inr(self.total)
        return {k: str(v) for k, v in parts.items()}


def quantize_inr(value: Decimal) -> Decimal:
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def _brokerage(rules: Rules, broker: str, seg: Segment, value: Decimal, day: date) -> Decimal:
    if value <= 0:
        return Decimal(0)
    b = rules.broker_on(broker, day)
    if seg is Segment.DELIVERY:
        return min(b.delivery_flat, value * b.delivery_pct)
    if seg is Segment.INTRADAY:
        return min(b.intraday_flat, value * b.intraday_pct)
    return b.fno_flat


def round_trip(
    rules: Rules,
    *,
    segment: Segment,
    buy_value: Decimal,
    sell_value: Decimal,
    day: date,
    broker: str = "angelone",
) -> ChargeBreakdown:
    """Charges for one buy leg and one sell leg. For options, values are premium turnover.

    A zero leg (position still open, or expired worthless with no sell) adds no charges
    for that leg.
    """
    if buy_value < 0 or sell_value < 0:
        raise ValueError("trade values must be >= 0")
    c = rules.charges_on(day)
    turnover = buy_value + sell_value
    brokerage = _brokerage(rules, broker, segment, buy_value, day) + _brokerage(
        rules, broker, segment, sell_value, day
    )
    dp = Decimal(0)
    if segment is Segment.DELIVERY:
        stt = (buy_value * c.stt_delivery_buy) + (sell_value * c.stt_delivery_sell)
        stamp = buy_value * c.stamp_delivery_buy
        exch = turnover * c.exch_equity
        if sell_value > 0:
            dp = rules.broker_on(broker, day).dp_per_sell_scrip * (1 + c.gst)
    elif segment is Segment.INTRADAY:
        stt = sell_value * c.stt_intraday_sell
        stamp = buy_value * c.stamp_intraday_buy
        exch = turnover * c.exch_equity
    elif segment is Segment.FUTURES:
        stt = sell_value * c.stt_futures_sell
        stamp = buy_value * c.stamp_futures_buy
        exch = turnover * c.exch_futures
    else:
        stt = sell_value * c.stt_options_sell_premium
        stamp = buy_value * c.stamp_options_buy
        exch = turnover * c.exch_options_premium
    sebi = turnover * c.sebi_per_crore / CRORE
    gst = (brokerage + exch + sebi) * c.gst
    return ChargeBreakdown(brokerage, stt, exch, sebi, stamp, gst, dp)
