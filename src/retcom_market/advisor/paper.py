"""Paper-trade simulator on bars: replays real bars against a recommendation (no real orders, ever).

This module only manages the trade (entry trigger, stop, targets, invalidation, time stop, intraday
square-off). Every fill PRICE comes from the simulator's bar fill model (``sim.fills``) and every
CHARGE from the simulator's charge model (``sim.charges`` via ``advisor.costs``), with the dated
rules in ``sim/defaults/paper_rules.toml``. The live paper engine uses the same code and file, so a
trade costs the same in a backtest and in paper trading.

Fill rules (sim/fills.py bar mode; trade-management.md; liquidity-spread-slippage.md):
- Entry: stop / market-on-trigger = SL-M order: triggers when the bar trades at the entry, fills at
  the worse of entry/open, plus the adverse cost. Limit entry fills at the open if marketable there,
  else at the limit only if the bar trades *through* it.
- Stop and target touched in the same bar -> the stop counts first.
- Stop = SL-M exit: gapped through -> fills at the open (worse), plus the adverse cost.
- Targets = resting limit exits: fill at the target only when the bar trades through it (at the open
  if it gapped past it).
- Adverse cost on market/stop fills = max(class half-spread + slippage_bps, impact_cost_pct).
- Intraday: forced flat at the session flat-by time (15:15 IST) at that bar's close.
- Time stop: close at the close of the bar where holding_days_max is reached.
- Invalidation CLOSE_BELOW/CLOSE_ABOVE(x): exit at that bar's close.
Each exit is its own order (brokerage per order, like the engine). Each leg is charged with the
rules in force on its own date. Recomputed from scratch on every call (idempotent).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo

from retcom_market.advisor.costs import Leg, Segment, segment_instrument, trade_charges
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.rules import Rules
from retcom_market.sim import SIM_VERSION
from retcom_market.sim import fills as F
from retcom_market.sim.types import Bar as SimBar
from retcom_market.sim.types import Order, OrderType, Product, Side

IST = ZoneInfo("Asia/Kolkata")
ZERO = Decimal(0)
BACKTEST_SYMBOL = "BACKTEST"  # instrument id of the simulated orders
Status = Literal["proposed", "open", "partial", "closed", "stopped", "expired", "invalidated"]


@dataclass(frozen=True)
class PaperInput:
    side: Literal["buy", "sell"]
    entry_type: Literal["limit", "stop", "market_on_trigger"]
    entry: Decimal
    stop: Decimal
    targets: tuple[tuple[Decimal, int], ...]  # (price, pct of qty)
    quantity: int
    created_at: datetime
    valid_until: datetime
    timeframe: str
    segment: Segment
    holding_days_max: int
    impact_cost_pct: Decimal
    invalidation_rule: str
    flat_by: time = time(15, 15)
    # Fill class of the bars when they are not the traded instrument's own prices (synthetic
    # options run on the index path: index-future spread, the option spread is applied there).
    fill_segment: Segment | None = None
    # Milestone E, optional liquidity cap (knowledge 18-market-microstructure/
    # liquidity-spread-slippage.md: participation = order qty / volume). None = legacy fills.
    liquidity: LiquidityCap | None = None
    # False when the bars are not the traded instrument (synthetic options on the index path):
    # their volume says nothing about the instrument, so the missing-volume policy applies.
    volume_known: bool = True
    last_day: date | None = None  # contract expiry: whatever is open then is closed


@dataclass(frozen=True)
class LiquidityCap:
    """At most ``max_participation`` of a bar's volume fills (entry, stop and target exits;
    the rest waits for later bars). A bar with zero volume fills nothing. Forced exits
    (invalidation, square-off, time stop) are never capped: they are counted instead.
    ``on_short``: an entry bar that cannot fill the whole quantity either fills what it can
    (``partial``, the rest is cancelled) or skips the trade (``reject``). ``missing_volume``:
    unknown volume rejects the trade (``reject``) or fills uncapped and is counted (``ignore``)."""

    max_participation: Decimal
    on_short: Literal["partial", "reject"] = "partial"
    missing_volume: Literal["reject", "ignore"] = "reject"

    def __post_init__(self) -> None:
        if not ZERO < self.max_participation <= 1:
            raise ValueError("max_participation must be in (0, 1]")

    def allowed(self, volume: int) -> int:
        return int(volume * self.max_participation)


@dataclass
class PaperResult:
    status: Status = "proposed"
    entry_at: datetime | None = None
    entry_price: Decimal | None = None
    qty_open: int = 0
    qty_closed: int = 0
    exit_value: Decimal = ZERO
    exit_at: datetime | None = None
    exit_reason: str | None = None
    mae: Decimal | None = None
    mfe: Decimal | None = None
    events: list[tuple[datetime, str, Decimal | None, int | None]] = field(default_factory=list)
    gross_pnl: Decimal | None = None
    charges: dict[str, str] | None = None
    net_pnl: Decimal | None = None
    r_multiple: Decimal | None = None
    # Mark-to-market of a still-open trade at the last bar: price, time and the net P&L if it were
    # closed there now (same close-fill model and charges as a real exit). None once closed.
    mark_price: Decimal | None = None
    mark_at: datetime | None = None
    mark_pnl: Decimal | None = None
    # Provenance: which simulator code and which rules file produced this result.
    sim_version: str = SIM_VERSION
    rules_version: str = ""
    qty_filled: int = 0  # entry quantity actually filled (== quantity without a cap)
    # Liquidity cap counters (empty without a cap): entry_capped, exit_capped, zero_volume_bars,
    # forced_over_cap, volume_unknown, rejected.
    liquidity: dict[str, int] = field(default_factory=dict)


_RULE = re.compile(r"^(CLOSE_BELOW|CLOSE_ABOVE)\(([0-9]+(?:\.[0-9]+)?)\)$")


def _leg_side(side: Side) -> Literal["buy", "sell"]:
    return "buy" if side is Side.BUY else "sell"


def _order(
    side: Side,
    qty: int,
    ot: OrderType,
    *,
    price: Decimal | None = None,
    trigger: Decimal | None = None,
    at: datetime,
) -> Order:
    return Order(
        id="bt",
        account_id="backtest",
        token=BACKTEST_SYMBOL,
        side=side,
        qty=qty,
        order_type=ot,
        product=Product.CNC,
        created_at=at,
        price=price,
        trigger=trigger,
    )


def _sim_bar(b: Bar) -> SimBar:
    return SimBar(BACKTEST_SYMBOL, b.ts, b.open, b.high, b.low, b.close, b.volume)


def simulate(p: PaperInput, bars: Sequence[Bar], rules: Rules) -> PaperResult:
    if p.quantity <= 0:
        raise ValueError("quantity must be > 0")
    sim = rules.sim
    long = p.side == "buy"
    open_side, close_side = (Side.BUY, Side.SELL) if long else (Side.SELL, Side.BUY)
    seg = (
        Segment.INTRADAY
        if p.timeframe == "intraday" and p.segment is Segment.DELIVERY
        else p.segment
    )
    inst, _ = segment_instrument(p.fill_segment or seg)
    impact_bps = p.impact_cost_pct * 100  # percent -> basis points
    r = PaperResult(rules_version=sim.version)
    inv = _RULE.match(p.invalidation_rule)
    inv_kind, inv_level = (inv.group(1), Decimal(inv.group(2))) if inv else (None, None)
    remaining = list(p.targets)
    done: dict[tuple[Decimal, int], int] = {}  # target -> quantity already filled (cap only)
    bars_held = 0
    exits: list[Leg] = []

    def close_qty(at: datetime, px: Decimal, qty: int, why: str) -> None:
        r.qty_open -= qty
        r.qty_closed += qty
        r.exit_value += px * qty
        r.events.append((at, why, px, qty))
        exits.append(Leg(_leg_side(close_side), px * qty, at.astimezone(IST).date()))
        if r.qty_open == 0:
            r.exit_at, r.exit_reason = at, why
            r.status = (
                "stopped" if why == "stop" else "invalidated" if why == "invalidation" else "closed"
            )

    cap = p.liquidity
    budget = 0  # quantity this bar's volume still allows (cap only)

    def count(key: str) -> None:
        r.liquidity[key] = r.liquidity.get(key, 0) + 1

    def take(qty: int, key: str) -> int:
        """How much of ``qty`` this bar can fill under the cap (all of it without one)."""
        nonlocal budget
        if cap is None or not p.volume_known:
            return qty
        got = min(qty, budget)
        budget -= got
        if got < qty:
            count(key)
        return got

    def close_at_bar_close(b: Bar, why: str) -> None:
        if cap is not None and p.volume_known and r.qty_open > budget:
            count("forced_over_cap")  # a forced exit is never capped
        f = F.close_fill(inst, close_side, b.close, r.qty_open, sim, min_adverse_bps=impact_bps)
        close_qty(b.ts, f.price, f.qty, why)

    if cap is not None and not p.volume_known:
        count("volume_unknown")
        if cap.missing_volume == "reject":
            count("rejected")
            r.status, r.exit_reason = "expired", "volume_unknown"
            return r
    for b in (x for x in bars if x.ts >= p.created_at):
        sb = _sim_bar(b)
        if cap is not None and p.volume_known:
            budget = cap.allowed(b.volume)
        if r.status == "proposed":
            if b.ts > p.valid_until:
                r.status, r.exit_reason = "expired", "entry_not_hit"
                r.events.append((b.ts, "expired", None, None))
                break
            entry = (
                _order(open_side, p.quantity, OrderType.LIMIT, price=p.entry, at=b.ts)
                if p.entry_type == "limit"
                else _order(open_side, p.quantity, OrderType.SL_M, trigger=p.entry, at=b.ts)
            )
            fill = F.bar_fill(inst, entry, sb, sim, min_adverse_bps=impact_bps)
            if fill is None:
                continue
            qty = p.quantity
            if cap is not None and p.volume_known:
                if budget == 0:
                    count("zero_volume_bars")
                    continue  # touched, but no volume to fill against: wait for a later bar
                if budget < qty and cap.on_short == "reject":
                    count("rejected")
                    r.status, r.exit_reason = "expired", "volume_cap"
                    r.events.append((b.ts, "expired", None, None))
                    break
                qty = take(qty, "entry_capped")
            r.status, r.entry_at, r.entry_price, r.qty_open = "open", b.ts, fill.price, qty
            r.qty_filled = qty
            r.mae = r.mfe = fill.price
            r.events.append((b.ts, "entry", fill.price, qty))
        if r.status not in ("open", "partial"):
            continue
        bars_held += 1
        r.mae = min(r.mae or b.low, b.low) if long else max(r.mae or b.high, b.high)
        r.mfe = max(r.mfe or b.high, b.high) if long else min(r.mfe or b.low, b.low)
        r.mark_price, r.mark_at = b.close, b.ts
        stop = _order(close_side, r.qty_open, OrderType.SL_M, trigger=p.stop, at=b.ts)
        stop_fill = F.bar_fill(inst, stop, sb, sim, min_adverse_bps=impact_bps)
        stopping = stop_fill is not None
        if stop_fill is not None:  # stop first when both touched
            got = take(stop_fill.qty, "exit_capped")
            if got:
                close_qty(b.ts, stop_fill.price, got, "stop")
            if r.qty_open == 0:
                break
            r.status = "partial"  # the rest of the stop fills on later bars (cap only)
        for t in [] if stopping else list(remaining):
            qty = min(r.qty_open, max(1, r.qty_filled * t[1] // 100)) - done.get(t, 0)
            if t is remaining[-1] or len(remaining) == 1:
                qty = r.qty_open
            tgt = _order(close_side, qty, OrderType.LIMIT, price=t[0], at=b.ts)
            tfill = F.bar_fill(inst, tgt, sb, sim)
            if tfill is None:
                continue
            got = take(tfill.qty, "exit_capped")
            if got < tfill.qty:
                done[t] = done.get(t, 0) + got  # the rest of this target waits
            else:
                remaining.remove(t)
            if got:
                close_qty(b.ts, tfill.price, got, "target")
            if r.qty_open == 0:
                break
            r.status = "partial"
        if r.qty_open == 0:
            break
        if (
            inv_kind
            and inv_level is not None
            and (
                (inv_kind == "CLOSE_BELOW" and b.close < inv_level)
                or (inv_kind == "CLOSE_ABOVE" and b.close > inv_level)
            )
        ):
            close_at_bar_close(b, "invalidation")
            break
        local = b.ts.astimezone(IST)
        if p.timeframe == "intraday" and (
            local.time() >= p.flat_by or local.date() > (r.entry_at or b.ts).astimezone(IST).date()
        ):
            close_at_bar_close(b, "intraday_square_off")
            break
        if p.last_day is not None and local.date() >= p.last_day and p.timeframe != "intraday":
            close_at_bar_close(b, "expiry")
            break
        if p.holding_days_max and bars_held >= p.holding_days_max and p.timeframe != "intraday":
            close_at_bar_close(b, "time_stop")
            break

    if r.qty_closed and r.entry_price is not None and r.qty_open == 0 and r.entry_at is not None:
        entry_val = r.entry_price * r.qty_closed
        entry_leg = Leg(_leg_side(open_side), entry_val, r.entry_at.astimezone(IST).date())
        ch = trade_charges(sim, segment=seg, legs=(entry_leg, *exits))
        buy_v, sell_v = (entry_val, r.exit_value) if long else (r.exit_value, entry_val)
        r.gross_pnl = sell_v - buy_v
        r.charges = ch.rounded()
        r.net_pnl = r.gross_pnl - ch.total
        initial_risk = abs(p.entry - p.stop) * r.qty_filled
        r.r_multiple = r.net_pnl / initial_risk if initial_risk > 0 else None
    if (
        r.qty_open
        and r.entry_price is not None
        and r.entry_at is not None
        and r.mark_at is not None
        and r.mark_price is not None
    ):
        f = F.close_fill(
            inst, close_side, r.mark_price, r.qty_open, sim, min_adverse_bps=impact_bps
        )
        total = r.qty_open + r.qty_closed
        entry_val = r.entry_price * total
        entry_leg = Leg(_leg_side(open_side), entry_val, r.entry_at.astimezone(IST).date())
        mark_leg = Leg(_leg_side(close_side), f.price * f.qty, r.mark_at.astimezone(IST).date())
        ch = trade_charges(sim, segment=seg, legs=(entry_leg, *exits, mark_leg))
        close_val = r.exit_value + f.price * f.qty
        gross = close_val - entry_val if long else entry_val - close_val
        r.mark_pnl = gross - ch.total
    else:
        r.mark_price = r.mark_at = None
    return r
