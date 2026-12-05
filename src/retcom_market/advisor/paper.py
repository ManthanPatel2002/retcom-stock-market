"""Paper-trade simulator: replays real bars against a recommendation (no real orders, ever).

Conservative fill rules (ARCHITECTURE.md#9; trade-management.md; liquidity-spread-slippage.md):
- Entry: stop/market-on-trigger fills when price trades through entry, at the worse of entry/open.
  Limit fills at the better of entry/open only if price trades through the limit.
- Stop and target touched in the same bar -> the stop counts first.
- Stop gapped through -> fill at the open (worse). Targets fill at the target price.
- Adverse slippage = impact_cost_pct on entry and on stop/time exits.
- Intraday: forced flat at the session flat-by time (15:15 IST) at that bar's close.
- Time stop: close at the close of the bar where holding_days_max is reached.
- Invalidation CLOSE_BELOW/CLOSE_ABOVE(x): exit at that bar's close.
Recomputed from scratch on every call (idempotent). Charges from the dated rules table.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, time
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo

from retcom_market.advisor.costs import Segment, round_trip
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.rules import Rules

IST = ZoneInfo("Asia/Kolkata")
ZERO = Decimal(0)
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


_RULE = re.compile(r"^(CLOSE_BELOW|CLOSE_ABOVE)\(([0-9]+(?:\.[0-9]+)?)\)$")


def _slip(px: Decimal, pct: Decimal, *, adverse_up: bool) -> Decimal:
    f = pct / 100
    return px * (1 + f) if adverse_up else px * (1 - f)


def simulate(p: PaperInput, bars: Sequence[Bar], rules: Rules) -> PaperResult:
    if p.quantity <= 0:
        raise ValueError("quantity must be > 0")
    long = p.side == "buy"
    r = PaperResult()
    inv = _RULE.match(p.invalidation_rule)
    inv_kind, inv_level = (inv.group(1), Decimal(inv.group(2))) if inv else (None, None)
    remaining = list(p.targets)
    bars_held = 0

    def close_qty(at: datetime, px: Decimal, qty: int, why: str) -> None:
        r.qty_open -= qty
        r.qty_closed += qty
        r.exit_value += px * qty
        r.events.append((at, why, px, qty))
        if r.qty_open == 0:
            r.exit_at, r.exit_reason = at, why
            r.status = (
                "stopped" if why == "stop" else "invalidated" if why == "invalidation" else "closed"
            )

    for b in (x for x in bars if x.ts >= p.created_at):
        if r.status == "proposed":
            if b.ts > p.valid_until:
                r.status, r.exit_reason = "expired", "entry_not_hit"
                r.events.append((b.ts, "expired", None, None))
                break
            hit = (b.high >= p.entry) if (long == (p.entry_type != "limit")) else (b.low <= p.entry)
            if not hit:
                continue
            if p.entry_type == "limit":
                px = min(p.entry, b.open) if long else max(p.entry, b.open)
            else:
                px = max(p.entry, b.open) if long else min(p.entry, b.open)
            px = _slip(px, p.impact_cost_pct, adverse_up=long)
            r.status, r.entry_at, r.entry_price, r.qty_open = "open", b.ts, px, p.quantity
            r.mae = r.mfe = px
            r.events.append((b.ts, "entry", px, p.quantity))
        if r.status not in ("open", "partial"):
            continue
        bars_held += 1
        r.mae = min(r.mae or b.low, b.low) if long else max(r.mae or b.high, b.high)
        r.mfe = max(r.mfe or b.high, b.high) if long else min(r.mfe or b.low, b.low)
        stop_hit = b.low <= p.stop if long else b.high >= p.stop
        if stop_hit:  # stop first when both touched
            px = min(p.stop, b.open) if long else max(p.stop, b.open)
            close_qty(b.ts, _slip(px, p.impact_cost_pct, adverse_up=not long), r.qty_open, "stop")
            break
        for t in list(remaining):
            if (long and b.high >= t[0]) or (not long and b.low <= t[0]):
                qty = min(r.qty_open, max(1, p.quantity * t[1] // 100))
                if t is remaining[-1] or len(remaining) == 1:
                    qty = r.qty_open
                remaining.remove(t)
                close_qty(b.ts, t[0], qty, "target")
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
            close_qty(
                b.ts,
                _slip(b.close, p.impact_cost_pct, adverse_up=not long),
                r.qty_open,
                "invalidation",
            )
            break
        local = b.ts.astimezone(IST)
        if p.timeframe == "intraday" and (
            local.time() >= p.flat_by or local.date() > (r.entry_at or b.ts).astimezone(IST).date()
        ):
            close_qty(
                b.ts,
                _slip(b.close, p.impact_cost_pct, adverse_up=not long),
                r.qty_open,
                "intraday_square_off",
            )
            break
        if p.holding_days_max and bars_held >= p.holding_days_max and p.timeframe != "intraday":
            close_qty(
                b.ts,
                _slip(b.close, p.impact_cost_pct, adverse_up=not long),
                r.qty_open,
                "time_stop",
            )
            break

    if r.qty_closed and r.entry_price is not None and r.qty_open == 0:
        entry_val = r.entry_price * r.qty_closed
        buy_v, sell_v = (entry_val, r.exit_value) if long else (r.exit_value, entry_val)
        seg = (
            Segment.INTRADAY
            if p.timeframe == "intraday" and p.segment is Segment.DELIVERY
            else p.segment
        )
        ch = round_trip(
            rules,
            segment=seg,
            buy_value=buy_v,
            sell_value=sell_v,
            day=(r.exit_at or p.created_at).astimezone(IST).date(),
        )
        r.gross_pnl = sell_v - buy_v
        r.charges = ch.rounded()
        r.net_pnl = r.gross_pnl - ch.total
        initial_risk = abs(p.entry - p.stop) * p.quantity
        r.r_multiple = r.net_pnl / initial_risk if initial_risk > 0 else None
    return r
