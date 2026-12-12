"""Fill model shared by paper (live quotes), replay and backtest (bars).

Rules (ARCHITECTURE §5.3; knowledge/18-market-microstructure/liquidity-spread-slippage.md):
- Quote mode: market orders walk the opposite side of the visible book (best-5); partial fills
  up to visible qty; extra adverse slippage ``slippage_bps`` on market/stop fills.
- Limits: marketable part fills at the book price (never worse than the limit). A resting limit
  fills only when the price trades *through* it (no queue-position optimism).
- LTP mode (no depth): price = LTP +/- an estimated half-spread by instrument class.
- No fill against an empty opposite side (circuit lock) or a stale quote.
- Prices are rounded to the tick in the adverse direction.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from retcom_market.sim.rules import SimRules
from retcom_market.sim.types import (
    ZERO,
    AssetClass,
    Bar,
    Instrument,
    Kind,
    Order,
    OrderType,
    Quote,
    Side,
)

BPS = Decimal("0.0001")


@dataclass(frozen=True)
class FillSlice:
    price: Decimal
    qty: int


def round_to_tick(price: Decimal, tick: Decimal, side: Side) -> Decimal:
    """Adverse rounding: buys round up, sells round down. Never below one tick."""
    if tick <= 0:
        return price
    steps = (price / tick).to_integral_value(
        rounding=ROUND_CEILING if side is Side.BUY else ROUND_FLOOR
    )
    return max(steps * tick, tick)


def spread_class(inst: Instrument) -> str:
    if inst.asset_class is AssetClass.COMMODITY:
        return "commodity"
    if inst.asset_class is AssetClass.CURRENCY:
        return "currency"
    if inst.is_option:
        return "index_option" if inst.is_index_underlying else "stock_option"
    if inst.kind is Kind.FUT:
        return "future"
    return "equity"


def is_stale(quote: Quote, now: datetime, rules: SimRules) -> bool:
    return now - quote.ts > timedelta(seconds=rules.fills.stale_quote_seconds)


def _adverse(price: Decimal, side: Side, bps: Decimal) -> Decimal:
    return price * (1 + side.sign * bps * BPS)


def ltp_price(
    inst: Instrument, quote: Quote, side: Side, rules: SimRules, *, aggressive: bool
) -> Decimal:
    hs = rules.fills.ltp_mode_half_spread_bps.get(spread_class(inst), Decimal(10))
    bps = hs + (rules.fills.slippage_bps if aggressive else ZERO)
    return round_to_tick(_adverse(quote.ltp, side, bps), inst.tick_size, side)


def circuit_locked(quote: Quote, side: Side) -> bool:
    """Buy at upper circuit with no sellers / sell at lower circuit with no buyers."""
    if side is Side.BUY:
        return (
            quote.upper_circuit is not None and quote.ltp >= quote.upper_circuit and not quote.asks
        )
    return quote.lower_circuit is not None and quote.ltp <= quote.lower_circuit and not quote.bids


def market_slices(
    inst: Instrument,
    quote: Quote,
    side: Side,
    qty: int,
    rules: SimRules,
    limit: Decimal | None = None,
) -> list[FillSlice]:
    """Walk the book for ``qty`` (optionally capped at ``limit``). Empty list = no fill now."""
    if qty <= 0 or circuit_locked(quote, side):
        return []
    book = quote.asks if side is Side.BUY else quote.bids
    out: list[FillSlice] = []
    if book:
        left = qty
        for lvl in book:
            if left <= 0:
                break
            if limit is not None and (
                (side is Side.BUY and lvl.price > limit)
                or (side is Side.SELL and lvl.price < limit)
            ):
                break
            take = min(left, lvl.qty)
            if take <= 0:
                continue
            px = (
                lvl.price
                if limit is not None
                else round_to_tick(
                    _adverse(lvl.price, side, rules.fills.slippage_bps), inst.tick_size, side
                )
            )
            if limit is not None:
                px = min(px, limit) if side is Side.BUY else max(px, limit)
            out.append(FillSlice(px, take))
            left -= take
        return out
    # LTP mode: no depth available.
    px = ltp_price(inst, quote, side, rules, aggressive=limit is None)
    if limit is not None and (
        (side is Side.BUY and px > limit) or (side is Side.SELL and px < limit)
    ):
        return []
    return [FillSlice(px, qty)]


def stop_triggered(order: Order, ltp: Decimal) -> bool:
    if order.trigger is None:
        return False
    return ltp >= order.trigger if order.side is Side.BUY else ltp <= order.trigger


def resting_limit_crossed(order: Order, quote: Quote) -> bool:
    """A resting limit fills when the market trades through it (LTP strictly better than the
    limit) or the opposite best price reaches it."""
    if order.price is None:
        raise ValueError("order.price is required")
    lim = order.price
    if order.side is Side.BUY:
        return quote.ltp < lim or (quote.best_ask is not None and quote.best_ask <= lim)
    return quote.ltp > lim or (quote.best_bid is not None and quote.best_bid >= lim)


def resting_limit_slices(
    inst: Instrument, order: Order, quote: Quote, rules: SimRules
) -> list[FillSlice]:
    if order.price is None:
        raise ValueError("order.price is required")
    if not resting_limit_crossed(order, quote):
        return []
    book = quote.asks if order.side is Side.BUY else quote.bids
    if book:
        sl = market_slices(inst, quote, order.side, order.remaining, rules, limit=order.price)
        if sl:
            return sl
    # Traded through without visible depth at our price: fill the remainder at the limit.
    return [FillSlice(order.price, order.remaining)]


def ttl_limit(order: Order, ltp: Decimal, tick: Decimal) -> Decimal:
    """TTL (auto-limit) price: LTP +/- offset, rounded to tick toward the passive side."""
    off = order.ttl_offset or ZERO
    if order.side is Side.BUY:
        return round_to_tick(ltp + off, tick, Side.SELL)
    return round_to_tick(ltp - off, tick, Side.BUY)


# --------------------------------------------------------------------------- bar mode (backtests)
def bar_adverse_bps(inst: Instrument, rules: SimRules, min_adverse_bps: Decimal = ZERO) -> Decimal:
    """Adverse cost (bps) on a market/stop fill in bar mode: the instrument class half-spread plus
    ``slippage_bps`` (same as an aggressive LTP-mode fill on live quotes), or the caller's own
    impact estimate when that is larger (never smaller: the conservative one wins)."""
    hs = rules.fills.ltp_mode_half_spread_bps.get(spread_class(inst), Decimal(10))
    return max(hs + rules.fills.slippage_bps, min_adverse_bps)


def bar_fill(
    inst: Instrument,
    order: Order,
    bar: Bar,
    rules: SimRules,
    *,
    min_adverse_bps: Decimal = ZERO,
) -> FillSlice | None:
    """Conservative OHLC fill for one bar (rules moved from advisor/paper.py):
    market fills at the open; a limit fills at the open if marketable there, else at the limit
    only if the bar trades through it; a stop triggers on high/low and fills at the worse of
    trigger and open (gap); slippage + half-spread applied to market and stop fills.
    ``min_adverse_bps`` lets a caller with a per-symbol impact-cost estimate apply it instead,
    when it is larger than the class default."""
    side = order.side
    adverse_bps = bar_adverse_bps(inst, rules, min_adverse_bps)
    ot = order.order_type
    qty = order.remaining
    if qty <= 0:
        return None
    if ot is OrderType.MARKET:
        return FillSlice(
            round_to_tick(_adverse(bar.open, side, adverse_bps), inst.tick_size, side), qty
        )
    if ot is OrderType.LIMIT:
        if order.price is None:
            raise ValueError("order.price is required")
        lim = order.price
        if (side is Side.BUY and bar.open <= lim) or (side is Side.SELL and bar.open >= lim):
            return FillSlice(bar.open, qty)
        if (side is Side.BUY and bar.low < lim) or (side is Side.SELL and bar.high > lim):
            return FillSlice(lim, qty)
        return None
    if ot in (OrderType.SL, OrderType.SL_M):
        if order.trigger is None:
            raise ValueError("order.trigger is required")
        trg = order.trigger
        hit = bar.high >= trg if side is Side.BUY else bar.low <= trg
        if not hit:
            return None
        base = max(trg, bar.open) if side is Side.BUY else min(trg, bar.open)
        if ot is OrderType.SL and order.price is not None:
            lim = order.price
            if (side is Side.BUY and base > lim) or (side is Side.SELL and base < lim):
                return None  # gapped beyond the limit: stays open
            return FillSlice(base, qty)
        return FillSlice(
            round_to_tick(_adverse(base, side, adverse_bps), inst.tick_size, side), qty
        )
    return None


def close_fill(
    inst: Instrument,
    side: Side,
    close: Decimal,
    qty: int,
    rules: SimRules,
    *,
    min_adverse_bps: Decimal = ZERO,
) -> FillSlice:
    """Market exit at a bar's close (time stop, invalidation, intraday square-off): the close
    price moved against the order by the bar-mode adverse cost, rounded to the tick adversely."""
    if qty <= 0:
        raise ValueError("qty must be > 0")
    bps = bar_adverse_bps(inst, rules, min_adverse_bps)
    return FillSlice(round_to_tick(_adverse(close, side, bps), inst.tick_size, side), qty)
