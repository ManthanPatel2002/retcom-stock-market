"""Paper account: append-only ledger + position/holding projections (INR, Decimal).

Cash-flow styles (knowledge/brokers/funds-and-ledger.md, fno-on-brokers.md):
- premium style: CNC equity and all options. The full traded value moves cash on every fill.
- margin style: MIS equity and futures. No cash for the traded value; P&L moves cash on close,
  and futures carried overnight settle MTM daily against ``ref_price`` (the last settle price).
Charges always reduce cash. P&L for reports uses ``avg_price`` (entry cost); cash for futures uses
``ref_price`` (daily-settled), so both views stay right.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from retcom_market.sim.types import ZERO, Fill, Instrument, Kind, Product, Side


class Entry(StrEnum):
    DEPOSIT = "DEPOSIT"
    WITHDRAW = "WITHDRAW"
    TRADE_VALUE = "TRADE_VALUE"  # premium-style value in/out
    REALIZED = "REALIZED"  # margin-style P&L on close
    MTM = "MTM"  # futures daily mark-to-market
    CHARGES = "CHARGES"
    SETTLEMENT = "SETTLEMENT"  # expiry cash settlement
    DIVIDEND = "DIVIDEND"
    ADJUST = "ADJUST"


@dataclass(frozen=True)
class LedgerEntry:
    ts: datetime
    kind: Entry
    amount: Decimal  # + credit, - debit
    ref: str = ""
    note: str = ""
    currency: str = "INR"


@dataclass
class Position:
    token: str
    product: Product
    qty: int = 0  # signed
    avg_price: Decimal = ZERO
    ref_price: Decimal = ZERO  # MTM reference (margin style)
    realized: Decimal = ZERO  # gross realized P&L, report view
    charges: Decimal = ZERO
    buy_qty: int = 0
    sell_qty: int = 0
    buy_value: Decimal = ZERO
    sell_value: Decimal = ZERO
    opened_at: datetime | None = None


@dataclass
class Holding:
    token: str
    qty: int = 0  # settled + unsettled
    t1_qty: int = 0  # bought, not yet settled (T+1)
    avg_price: Decimal = ZERO
    realized: Decimal = ZERO


def is_margin_style(inst: Instrument, product: Product) -> bool:
    if inst.kind is Kind.FUT:
        return True
    return inst.kind is Kind.EQ and product is not Product.CNC


@dataclass
class Account:
    id: str
    broker: str = "angelone"
    currency: str = "INR"
    ledger: list[LedgerEntry] = field(default_factory=list)
    positions: dict[tuple[str, Product], Position] = field(default_factory=dict)
    holdings: dict[str, Holding] = field(default_factory=dict)
    margin_used: Decimal = ZERO
    dp_charged: set[tuple[str, date]] = field(default_factory=set)

    # ------------------------------------------------------------------ cash
    @property
    def cash(self) -> Decimal:
        return sum((e.amount for e in self.ledger), ZERO)

    def post(
        self, ts: datetime, kind: Entry, amount: Decimal, ref: str = "", note: str = ""
    ) -> None:
        if amount == 0:
            return
        self.ledger.append(LedgerEntry(ts, kind, amount, ref, note, self.currency))

    def deposit(self, ts: datetime, amount: Decimal, note: str = "virtual funds") -> None:
        if amount <= 0:
            raise ValueError("deposit must be > 0")
        self.post(ts, Entry.DEPOSIT, amount, note=note)

    # ------------------------------------------------------------------ fills
    def apply_fill(self, inst: Instrument, fill: Fill) -> None:
        if fill.qty <= 0:
            raise ValueError("fill qty must be > 0")
        value = inst.value(fill.price, fill.qty)
        if inst.kind is Kind.EQ and fill.product is Product.CNC:
            self._apply_cnc(inst, fill, value)
        else:
            self._apply_position(inst, fill, value)
        charges = fill.charges_total
        if charges:
            note = ",".join(f"{k}={v:.4f}" for k, v in fill.charges.items() if v)
            self.post(fill.ts, Entry.CHARGES, -charges, fill.id, note)

    def _apply_cnc(self, inst: Instrument, fill: Fill, value: Decimal) -> None:
        h = self.holdings.setdefault(inst.token, Holding(inst.token))
        if fill.side is Side.BUY:
            total = h.avg_price * h.qty + fill.price * fill.qty
            h.qty += fill.qty
            h.t1_qty += fill.qty
            h.avg_price = total / h.qty
            self.post(fill.ts, Entry.TRADE_VALUE, -value, fill.id, f"CNC buy {inst.symbol}")
        else:
            if fill.qty > h.qty:
                raise ValueError("CNC sell exceeds holdings")
            h.realized += (fill.price - h.avg_price) * fill.qty * inst.multiplier
            h.qty -= fill.qty
            h.t1_qty = min(h.t1_qty, h.qty)
            if h.qty == 0:
                h.avg_price = ZERO
            self.post(fill.ts, Entry.TRADE_VALUE, value, fill.id, f"CNC sell {inst.symbol}")
        p = self.positions.setdefault((inst.token, Product.CNC), Position(inst.token, Product.CNC))
        self._day_stats(p, fill, value)

    def _day_stats(self, p: Position, fill: Fill, value: Decimal) -> None:
        if fill.side is Side.BUY:
            p.buy_qty += fill.qty
            p.buy_value += value
        else:
            p.sell_qty += fill.qty
            p.sell_value += value
        p.charges += fill.charges_total

    def _apply_position(self, inst: Instrument, fill: Fill, value: Decimal) -> None:
        key = (inst.token, fill.product)
        p = self.positions.setdefault(key, Position(inst.token, fill.product))
        margin_style = is_margin_style(inst, fill.product)
        sgn = fill.side.sign
        q = fill.qty
        mult = inst.multiplier
        if p.qty == 0 or (p.qty > 0) == (sgn > 0):
            # opening / adding
            new_qty = p.qty + sgn * q
            p.avg_price = (p.avg_price * abs(p.qty) + fill.price * q) / abs(new_qty)
            p.ref_price = (p.ref_price * abs(p.qty) + fill.price * q) / abs(new_qty)
            p.qty = new_qty
            if p.opened_at is None:
                p.opened_at = fill.ts
        else:
            closing = min(q, abs(p.qty))
            pos_sign = 1 if p.qty > 0 else -1
            p.realized += (fill.price - p.avg_price) * closing * pos_sign * mult
            if margin_style:
                cash_pnl = (fill.price - p.ref_price) * closing * pos_sign * mult
                self.post(fill.ts, Entry.REALIZED, cash_pnl, fill.id, f"close {inst.symbol}")
            p.qty += sgn * closing
            rest = q - closing
            if p.qty == 0:
                p.avg_price = ZERO
                p.ref_price = ZERO
                p.opened_at = None
            if rest > 0:  # flipped through zero
                p.qty = sgn * rest
                p.avg_price = fill.price
                p.ref_price = fill.price
                p.opened_at = fill.ts
        if not margin_style:
            self.post(fill.ts, Entry.TRADE_VALUE, -sgn * value, fill.id, f"premium {inst.symbol}")
        self._day_stats(p, fill, value)

    # ------------------------------------------------------------------ marks
    def unrealized(
        self, inst_by_token: dict[str, Instrument], prices: dict[str, Decimal]
    ) -> Decimal:
        """Report-view unrealized P&L of open positions and holdings at ``prices``."""
        total = ZERO
        for (tok, _prod), p in self.positions.items():
            if p.qty and tok in prices and _prod is not Product.CNC:
                total += (prices[tok] - p.avg_price) * p.qty * inst_by_token[tok].multiplier
        for tok, h in self.holdings.items():
            if h.qty and tok in prices:
                total += (prices[tok] - h.avg_price) * h.qty * inst_by_token[tok].multiplier
        return total

    def margin_style_mtm(
        self, inst_by_token: dict[str, Instrument], prices: dict[str, Decimal]
    ) -> Decimal:
        """Unsettled MTM of margin-style positions vs ``ref_price`` (affects available funds)."""
        total = ZERO
        for (tok, prod), p in self.positions.items():
            inst = inst_by_token.get(tok)
            if inst is None or not p.qty or tok not in prices or not is_margin_style(inst, prod):
                continue
            total += (prices[tok] - p.ref_price) * p.qty * inst.multiplier
        return total

    def settle_mtm(
        self, ts: datetime, inst_by_token: dict[str, Instrument], settle: dict[str, Decimal]
    ) -> None:
        """EOD: futures carried overnight settle MTM in cash at the settlement price."""
        for (tok, prod), p in self.positions.items():
            inst = inst_by_token.get(tok)
            if inst is None or not p.qty or inst.kind is not Kind.FUT or tok not in settle:
                continue
            amt = (settle[tok] - p.ref_price) * p.qty * inst.multiplier
            self.post(ts, Entry.MTM, amt, tok, f"MTM {inst.symbol} @ {settle[tok]} ({prod})")
            p.ref_price = settle[tok]

    def available(
        self, inst_by_token: dict[str, Instrument], prices: dict[str, Decimal]
    ) -> Decimal:
        """Funds available for new trades: cash - blocked margin + unsettled MTM losses only."""
        mtm = self.margin_style_mtm(inst_by_token, prices)
        return self.cash - self.margin_used + min(mtm, ZERO)

    def settle_t1(self) -> None:
        """Start of a new trading day: yesterday's CNC buys are settled."""
        for h in self.holdings.values():
            h.t1_qty = 0

    def roll_day(self) -> None:
        """New trading day: clear day stats; keep carried positions."""
        for key in list(self.positions):
            p = self.positions[key]
            if p.qty == 0:
                del self.positions[key]
                continue
            p.buy_qty = p.sell_qty = 0
            p.buy_value = p.sell_value = ZERO
            p.charges = ZERO
            p.realized = ZERO
        self.settle_t1()
