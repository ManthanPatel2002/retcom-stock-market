"""Paper exchange engine: order book per account, matching against quotes or bars, attached exits,
GTT, baskets, margin checks, session events (AMO release, MIS square-off, DAY expiry), EOD MTM,
expiry settlement and RMS auto square-off.

Deterministic: ids come from a counter, time is passed in. Every state change is appended to
``self.events`` (drained by the caller for persistence/streaming). Paper only.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from retcom_market.sim import fills as F
from retcom_market.sim.account import Account, Entry, Position, is_margin_style
from retcom_market.sim.charges import dp_charge, fill_charges
from retcom_market.sim.margin import MarginLeg, portfolio_margin
from retcom_market.sim.rules import IST, SimRules
from retcom_market.sim.types import (
    ZERO,
    Bar,
    Exchange,
    Fill,
    Instrument,
    Kind,
    Order,
    OrderStatus,
    OrderType,
    Product,
    Quote,
    Side,
    Validity,
)

ENGINE_EXITS = ("TARGET", "STOP")  # tags of the exits the engine attaches to an entry


class OrderError(ValueError):
    """Validation failure; message is safe to show to the user."""


@dataclass(frozen=True)
class Exits:
    """Attached exits for an entry order (target/stop as prices; trailing in price points)."""

    target: Decimal | None = None
    stop: Decimal | None = None
    trail: Decimal | None = None


@dataclass(frozen=True)
class OrderRequest:
    account_id: str
    token: str
    side: Side
    qty: int
    order_type: OrderType = OrderType.MARKET
    product: Product = Product.MIS
    validity: Validity = Validity.DAY
    price: Decimal | None = None
    trigger: Decimal | None = None
    ttl_offset: Decimal | None = None
    exits: Exits | None = None
    tag: str = ""
    client_key: str | None = None  # idempotency key
    amo: bool = False


@dataclass
class Gtt:
    id: str
    account_id: str
    token: str
    created_at: datetime
    expires_at: datetime
    legs: list[tuple[Decimal, OrderRequest]]  # (trigger price, order) ; 2 legs = OCO
    last_ltp: Decimal | None = None
    status: str = "ACTIVE"  # ACTIVE | TRIGGERED | CANCELLED | EXPIRED


@dataclass(frozen=True)
class Event:
    kind: str  # order | fill | ledger | position | gtt | alert | settlement
    ts: datetime
    account_id: str
    data: dict[str, Any]


@dataclass
class AccountLimits:
    max_order_value: Decimal | None = None
    max_open_orders: int = 200
    daily_loss_limit: Decimal | None = None  # positive rupees; breach -> no new entries today
    kill_switch: bool = False  # manual: blocks every non-AUTO order until switched off
    loss_breached_at: datetime | None = None  # daily loss limit hit this session (reset at SOD)


@dataclass
class _Trail:
    best: Decimal
    points: Decimal


@dataclass
class Engine:
    rules: SimRules
    instruments: dict[str, Instrument] = field(default_factory=dict)
    accounts: dict[str, Account] = field(default_factory=dict)
    limits: dict[str, AccountLimits] = field(default_factory=dict)
    orders: dict[str, Order] = field(default_factory=dict)
    quotes: dict[str, Quote] = field(default_factory=dict)
    gtts: dict[str, Gtt] = field(default_factory=dict)
    mis_leverage: dict[str, Decimal] = field(default_factory=dict)
    flags: dict[str, set[str]] = field(default_factory=dict)  # token -> {MIS_BLOCKED, BAN, T2T}
    events: list[Event] = field(default_factory=list)
    use_quote_staleness: bool = True
    _seq: int = 0
    _exits: dict[str, Exits] = field(default_factory=dict)
    _trails: dict[str, _Trail] = field(default_factory=dict)
    _client_keys: dict[tuple[str, str], str] = field(default_factory=dict)
    _day_start_equity: dict[str, Decimal] = field(default_factory=dict)
    underlying_price_hook: Callable[[str], Decimal | None] | None = None
    # Paper service only: called when matching one order raises. That order is stopped and the
    # others go on. Without a handler (backtests, tests) the error is raised.
    on_order_error: Callable[[Order, Exception], None] | None = None

    # ================================================================ setup
    def next_id(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}{self._seq:08d}"

    def add_instrument(self, inst: Instrument) -> None:
        self.instruments[inst.token] = inst

    def open_account(
        self, account_id: str, capital: Decimal, ts: datetime, broker: str = "angelone"
    ) -> Account:
        if account_id in self.accounts:
            raise OrderError("account exists")
        acc = Account(account_id, broker=broker)
        acc.deposit(ts, capital, "opening virtual capital")
        self.accounts[account_id] = acc
        self.limits.setdefault(account_id, AccountLimits())
        self._day_start_equity[account_id] = capital
        self._emit("ledger", ts, account_id, {"cash": str(acc.cash)})
        return acc

    def _emit(self, kind: str, ts: datetime, account_id: str, data: dict[str, Any]) -> None:
        self.events.append(Event(kind, ts, account_id, data))

    def drain_events(self) -> list[Event]:
        ev, self.events = self.events, []
        return ev

    # ================================================================ prices
    def ltp(self, token: str) -> Decimal | None:
        q = self.quotes.get(token)
        return q.ltp if q else None

    def prices(self) -> dict[str, Decimal]:
        return {t: q.ltp for t, q in self.quotes.items()}

    def underlying_price(self, inst: Instrument) -> Decimal | None:
        if inst.underlying_token and inst.underlying_token in self.quotes:
            return self.quotes[inst.underlying_token].ltp
        if self.underlying_price_hook:
            px = self.underlying_price_hook(inst.underlying)
            if px is not None:
                return px
        for t, i in self.instruments.items():  # nearest future on the same underlying
            if i.underlying == inst.underlying and i.kind is Kind.FUT and t in self.quotes:
                return self.quotes[t].ltp
        if inst.kind is Kind.FUT and inst.token in self.quotes:
            return self.quotes[inst.token].ltp
        return None

    # ================================================================ validation
    def _session_open(self, inst: Instrument, now: datetime) -> bool:
        day = now.astimezone(IST).date()
        s = self.rules.session(inst.exchange, day)
        return s is not None and s.open <= now < s.close

    def _validate(
        self,
        req: OrderRequest,
        now: datetime,
        change_of: Order | None = None,
        *,
        price_checks: bool = True,
    ) -> Instrument:
        """Checks before an order is accepted. ``change_of`` is the open order that ``req`` would
        replace: it is not counted twice, and engine-made exits (TARGET/STOP) keep their freedom
        from the price and value checks, which they do not have when they are created either.
        ``price_checks=False``: the last quote is from the day before (after-market release)."""
        filled = change_of.filled_qty if change_of is not None else 0
        grows = change_of is None or req.qty > change_of.qty
        exit_leg = change_of is not None and change_of.tag in ENGINE_EXITS
        inst = self.instruments.get(req.token)
        if inst is None:
            raise OrderError("unknown instrument")
        if inst.kind is Kind.IDX:
            raise OrderError("indices are not tradable")
        acc = self.accounts.get(req.account_id)
        if acc is None:
            raise OrderError("unknown account")
        lim = self.limits.get(req.account_id, AccountLimits())
        if lim.kill_switch and not req.tag.startswith("AUTO"):
            raise OrderError("trading disabled for this account (kill switch)")
        if (
            lim.loss_breached_at is not None
            and not req.tag.startswith("AUTO")
            and not self._is_exit(acc, inst, req.side, req.product, req.qty - filled)
        ):
            raise OrderError(
                "daily loss limit reached: new entries are blocked until the next session "
                "(orders that reduce a position are still allowed)"
            )
        if req.qty <= 0:
            raise OrderError("quantity must be positive")
        if inst.is_derivative and req.qty % inst.lot_size:
            raise OrderError(f"quantity must be a multiple of lot size {inst.lot_size}")
        if inst.freeze_qty and req.qty > inst.freeze_qty:
            raise OrderError(f"quantity above freeze limit {inst.freeze_qty}")
        if req.product is Product.CNC and inst.kind is not Kind.EQ:
            raise OrderError("CNC is for equity delivery only")
        if req.product is Product.NRML and inst.kind is Kind.EQ:
            raise OrderError("NRML is for derivatives only")
        if req.product is Product.MIS and "MIS_BLOCKED" in self.flags.get(inst.token, set()):
            raise OrderError("intraday not allowed for this scrip")
        if "T2T" in self.flags.get(inst.token, set()) and req.product is Product.MIS:
            raise OrderError("trade-for-trade scrip: delivery only")
        ot = req.order_type
        if ot in (OrderType.LIMIT, OrderType.SL) and (req.price is None or req.price <= 0):
            raise OrderError("limit price required")
        if ot in (OrderType.SL, OrderType.SL_M) and (req.trigger is None or req.trigger <= 0):
            raise OrderError("trigger price required")
        if ot is OrderType.TTL and (req.ttl_offset is None or req.ttl_offset < 0):
            raise OrderError("TTL offset required")
        for px in (req.price, req.trigger):
            if px is not None and inst.tick_size > 0 and px % inst.tick_size:
                raise OrderError(f"price must be a multiple of tick size {inst.tick_size}")
        if ot is OrderType.SL and req.price is not None and req.trigger is not None:
            bad = req.price < req.trigger if req.side is Side.BUY else req.price > req.trigger
            if bad:
                raise OrderError("stop-limit price must be beyond the trigger")
        q = self.quotes.get(inst.token)
        if q is not None and price_checks and not exit_leg:
            if q.upper_circuit and req.price and req.price > q.upper_circuit:
                raise OrderError("price above upper circuit")
            if q.lower_circuit and req.price and req.price < q.lower_circuit:
                raise OrderError("price below lower circuit")
            if req.price is not None and q.ltp > 0:
                band = (
                    self.rules.fills.fat_finger_option_pct
                    if inst.is_option
                    else self.rules.fills.fat_finger_pct
                )
                if abs(req.price - q.ltp) / q.ltp > band:
                    raise OrderError("price too far from LTP")
            if ot is OrderType.SL_M or ot is OrderType.SL:
                if req.trigger is None:
                    raise ValueError("req.trigger is required")
                already = q.ltp >= req.trigger if req.side is Side.BUY else q.ltp <= req.trigger
                if already and not req.tag.startswith(("STOP", "AUTO")):
                    raise OrderError("trigger already crossed; use a market or limit order")
        if req.exits is not None:
            ex = req.exits
            ref = req.price or (q.ltp if q else None)
            if ref is not None:
                if ex.target is not None and (ex.target - ref) * req.side.sign <= 0:
                    raise OrderError("target must be beyond the entry price")
                if ex.stop is not None and (ref - ex.stop) * req.side.sign <= 0:
                    raise OrderError("stop must be on the loss side of the entry price")
        if not req.amo and not self._session_open(inst, now):
            raise OrderError("market closed for this segment (use AMO)")
        if (
            grows
            and req.product is Product.MIS
            and not req.tag.startswith(("AUTO", "TARGET", "STOP"))
        ):
            s = self.rules.session(inst.exchange, now.astimezone(IST).date())
            if s is not None and now >= s.mis_no_new_after and not req.amo:
                raise OrderError("no new intraday orders after the cut-off")
        open_count = sum(
            1
            for o in self.orders.values()
            if o.account_id == req.account_id and not o.status.is_final
        )
        if change_of is None and open_count >= lim.max_open_orders:
            raise OrderError("too many open orders")
        if lim.max_order_value is not None and (grows or not exit_leg):
            px = req.price or req.trigger or (q.ltp if q else None)
            if px is not None and inst.value(px, req.qty) > lim.max_order_value:
                raise OrderError("order value above the account limit")
        return inst

    # ================================================================ funds
    def _legs(
        self, acc: Account, extra: tuple[Instrument, int, Product, Decimal] | None = None
    ) -> list[MarginLeg]:
        agg: dict[tuple[str, Product], int] = {}
        for (tok, prod), p in acc.positions.items():
            if p.qty and prod is not Product.CNC:
                agg[(tok, prod)] = agg.get((tok, prod), 0) + p.qty
        if extra is not None:
            k = (extra[0].token, extra[2])
            agg[k] = agg.get(k, 0) + extra[1]
        legs: list[MarginLeg] = []
        for (tok, prod), qty in agg.items():
            if qty == 0:
                continue
            inst = self.instruments[tok]
            px = self.ltp(tok)
            if px is None and extra is not None and tok == extra[0].token:
                px = extra[3]
            if px is None:
                continue
            legs.append(MarginLeg(inst, qty, px, prod))
        return legs

    def _underlyings(self, legs: list[MarginLeg]) -> dict[str, Decimal]:
        out: dict[str, Decimal] = {}
        for lg in legs:
            if lg.inst.kind is Kind.EQ or lg.inst.underlying in out:
                continue
            up = self.underlying_price(lg.inst)
            if up is None:
                up = lg.inst.strike if lg.inst.strike else lg.price
            out[lg.inst.underlying] = up
        return out

    def compute_margin(
        self, acc: Account, day: date, extra: tuple[Instrument, int, Product, Decimal] | None = None
    ) -> Decimal:
        legs = self._legs(acc, extra)
        return portfolio_margin(
            legs, self._underlyings(legs), self.rules, day, self.mis_leverage
        ).total

    def refresh_margin(self, acc: Account, now: datetime) -> None:
        acc.margin_used = self.compute_margin(acc, now.astimezone(IST).date())

    def available(self, account_id: str, change_of: Order | None = None) -> Decimal:
        """Funds for a new order. Cash promised to open buys is not available a second time."""
        acc = self.accounts[account_id]
        return acc.available(self.instruments, self.prices()) - self._reserved(acc, change_of)

    def _reserved(self, acc: Account, change_of: Order | None = None) -> Decimal:
        """Cash that open delivery buys and option buys will pay when they fill. Buys that only
        close a short option are left out: they release margin."""
        total = ZERO
        for o in self.orders.values():
            if (
                o.account_id != acc.id
                or o is change_of
                or o.side is not Side.BUY
                or o.status.is_final
                or o.tag in ENGINE_EXITS
            ):
                continue
            inst = self.instruments[o.token]
            if not (inst.is_option or (inst.kind is Kind.EQ and o.product is Product.CNC)):
                continue
            if self._shrinks(acc, o.token, o.product, o.side, o.remaining):
                continue
            px = o.price or o.trigger or self.ltp(o.token)
            if px is not None:
                total += inst.value(px, o.remaining)
        return total

    def _ref_price(self, inst: Instrument, req: OrderRequest) -> Decimal:
        if req.price is not None:
            return req.price
        q = self.quotes.get(inst.token)
        if q is not None:
            if req.side is Side.BUY and q.best_ask:
                return q.best_ask
            if req.side is Side.SELL and q.best_bid:
                return q.best_bid
            return q.ltp
        if req.trigger is not None:
            return req.trigger
        raise OrderError("no price available for this instrument")

    def _pending_qty(
        self,
        account_id: str,
        token: str,
        side: Side,
        product: Product,
        change_of: Order | None = None,
    ) -> int:
        """Quantity already promised to the user's other open orders on this side. Left out: the
        order that is being changed, and the engine's own targets and stops. Those make room:
        they shrink as soon as the position does (``_fit_exits``). For the same reason nothing
        holds back a change of such a target or stop."""
        if change_of is not None and change_of.tag in ENGINE_EXITS:
            return 0
        return sum(
            o.remaining
            for o in self.orders.values()
            if o.account_id == account_id
            and o.token == token
            and o.side is side
            and o.product is product
            and not o.status.is_final
            and o is not change_of
            and o.tag not in ENGINE_EXITS
        )

    def _check_holdings(
        self, acc: Account, token: str, qty: int, change_of: Order | None = None
    ) -> None:
        h = acc.holdings.get(token)
        pending = self._pending_qty(acc.id, token, Side.SELL, Product.CNC, change_of)
        have = (h.qty if h else 0) - pending
        if qty > have:
            raise OrderError("not enough holdings to sell (no short delivery)")

    def margin_required(self, req: OrderRequest, now: datetime, pending: int = 0) -> Decimal:
        """Incremental funds the order needs (for the order window preview). ``pending``: quantity
        of open orders on the same side that is assumed to fill first."""
        inst = self.instruments[req.token]
        acc = self.accounts[req.account_id]
        px = self._ref_price(inst, req)
        day = now.astimezone(IST).date()
        if inst.kind is Kind.EQ and req.product is Product.CNC:
            return inst.value(px, req.qty) if req.side is Side.BUY else ZERO
        premium = inst.value(px, req.qty) if (inst.is_option and req.side is Side.BUY) else ZERO
        before = self.compute_margin(acc, day)
        qty = req.side.sign * (req.qty + pending)
        after = self.compute_margin(acc, day, (inst, qty, req.product, px))
        return max(after - before, ZERO) + premium

    def _check_funds(
        self,
        inst: Instrument,
        req: OrderRequest,
        now: datetime,
        change_of: Order | None = None,
    ) -> None:
        acc = self.accounts[req.account_id]
        if inst.kind is Kind.EQ and req.product is Product.CNC and req.side is Side.SELL:
            self._check_holdings(acc, inst.token, req.qty, change_of)
            return
        # Two exits that wait for a price can both fill: together they must not exceed the position.
        # A market exit is never held back by a waiting one: closing now always comes first, and
        # the waiting exit is checked again when it is about to fill (_check_fill).
        pending = 0
        waits = req.order_type is not OrderType.MARKET and not req.tag.startswith("AUTO")
        if waits and self._shrinks(acc, inst.token, req.product, req.side, 1):
            pending = self._pending_qty(acc.id, inst.token, req.side, req.product, change_of)
        if self._shrinks(acc, inst.token, req.product, req.side, req.qty + pending):
            return
        need = self.margin_required(req, now, pending)
        if need > self.available(req.account_id, change_of):
            why = " (other open orders already close this position)" if pending else ""
            raise OrderError(f"insufficient funds: need {need.quantize(Decimal('0.01'))}{why}")

    def _check_fill(self, o: Order, inst: Instrument, sl: F.FillSlice, now: datetime) -> None:
        """A waiting order was accepted earlier. The cash, shares or position it counted on can be
        gone by now, so look again before it fills. Engine exits and square-offs are free."""
        if o.tag in ENGINE_EXITS or o.tag.startswith("AUTO"):
            return
        acc = self.accounts[o.account_id]
        qty = min(sl.qty, o.remaining)
        if inst.kind is Kind.EQ and o.product is Product.CNC and o.side is Side.SELL:
            h = acc.holdings.get(inst.token)
            if qty > (h.qty if h else 0):
                raise OrderError("the shares for this order are no longer there")
            return
        if self._shrinks(acc, inst.token, o.product, o.side, qty):
            return
        req = OrderRequest(acc.id, o.token, o.side, qty, product=o.product, price=sl.price)
        need = self.margin_required(req, now)
        if need > acc.available(self.instruments, self.prices()):
            raise OrderError(
                f"insufficient funds when the order was about to fill: "
                f"need {need.quantize(Decimal('0.01'))}"
            )

    def _stop_order(self, o: Order, reason: str, now: datetime) -> None:
        """End an open order that may not go on. A part that already filled stays."""
        o.status = OrderStatus.CANCELLED if o.filled_qty else OrderStatus.REJECTED
        o.reject_reason = reason
        o.updated_at = now
        self._emit_order(o, now)

    @staticmethod
    def _shrinks(acc: Account, token: str, product: Product, side: Side, qty: int) -> bool:
        p = acc.positions.get((token, product))
        if p is None or p.qty == 0:
            return False
        return (p.qty > 0 and side is Side.SELL and qty <= p.qty) or (
            p.qty < 0 and side is Side.BUY and qty <= -p.qty
        )

    @staticmethod
    def _is_exit(acc: Account, inst: Instrument, side: Side, product: Product, qty: int) -> bool:
        """The order only shrinks an open position or a delivery holding: it never opens or adds."""
        if inst.kind is Kind.EQ and product is Product.CNC and side is Side.SELL:
            h = acc.holdings.get(inst.token)
            return h is not None and 0 < qty <= h.qty
        return Engine._shrinks(acc, inst.token, product, side, qty)

    # ================================================================ orders
    def place(self, req: OrderRequest, now: datetime) -> Order:
        """Validate and accept an order. Rejected orders are returned with status REJECTED."""
        if req.client_key is not None:
            key = (req.account_id, req.client_key)
            if key in self._client_keys:
                return self.orders[self._client_keys[key]]
        oid = self.next_id("PO")
        order = Order(
            id=oid,
            account_id=req.account_id,
            token=req.token,
            side=req.side,
            qty=req.qty,
            order_type=req.order_type,
            product=req.product,
            created_at=now,
            validity=req.validity,
            price=req.price,
            trigger=req.trigger,
            ttl_offset=req.ttl_offset,
            tag=req.tag,
            is_amo=req.amo,
            updated_at=now,
        )
        if req.client_key is not None:
            self._client_keys[(req.account_id, req.client_key)] = oid
        try:
            inst = self._validate(req, now)
            self._check_funds(inst, req, now)
        except OrderError as e:
            self.orders[oid] = order
            order.status = OrderStatus.REJECTED
            order.reject_reason = str(e)
            self._emit_order(order, now)
            return order
        self.orders[oid] = order
        if req.exits is not None:
            self._exits[oid] = req.exits
        if req.amo and not self._session_open(inst, now):
            order.status = OrderStatus.AMO
            self._emit_order(order, now)
            return order
        self._activate(order, inst, now)
        return order

    def _activate(self, order: Order, inst: Instrument, now: datetime) -> None:
        if order.order_type in (OrderType.SL, OrderType.SL_M):
            order.status = OrderStatus.TRIGGER_PENDING
        else:
            order.status = OrderStatus.OPEN
        self._emit_order(order, now)
        q = self.quotes.get(order.token)
        if q is not None:
            self._match_one(order, inst, q, now, arriving=True)

    def _match_one(
        self, o: Order, inst: Instrument, q: Quote, now: datetime, arriving: bool = False
    ) -> None:
        """Match one order. With an error handler, an unexpected error stops only this order."""
        if self.on_order_error is None:
            self._match(o, inst, q, now, arriving)
            return
        try:
            self._match(o, inst, q, now, arriving)
        except Exception as e:  # any bug in one order must not stop the other accounts
            self.on_order_error(o, e)
            if not o.status.is_final:
                self._stop_order(o, "stopped by an internal error", now)

    def _check_change(self, o: Order, new: Order, now: datetime) -> None:
        """A changed order must pass what a new one has to pass. Only lowering the quantity is
        always allowed: it cannot add risk."""
        same = (o.price, o.trigger, o.order_type) == (new.price, new.trigger, new.order_type)
        if same and new.qty <= o.qty:
            return
        ot, trigger = new.order_type, new.trigger
        if o.triggered:  # a triggered stop order works as a limit or market order
            ot = OrderType.LIMIT if ot is OrderType.SL else OrderType.MARKET
            trigger = None
        req = OrderRequest(
            o.account_id,
            o.token,
            o.side,
            new.qty,
            order_type=ot,
            product=o.product,
            validity=o.validity,
            price=new.price,
            trigger=trigger,
            ttl_offset=o.ttl_offset,
            exits=self._exits.get(o.id),
            tag=o.tag,
            amo=o.status is OrderStatus.AMO,
        )
        inst = self._validate(req, now, o)
        self._check_funds(inst, replace(req, qty=new.remaining), now, o)

    def modify(
        self,
        order_id: str,
        now: datetime,
        *,
        price: Decimal | None = None,
        trigger: Decimal | None = None,
        qty: int | None = None,
        order_type: OrderType | None = None,
    ) -> Order:
        o = self.orders.get(order_id)
        if o is None or o.status.is_final:
            raise OrderError("order is not open")
        inst = self.instruments[o.token]
        new_qty = qty if qty is not None else o.qty
        if new_qty <= o.filled_qty:
            raise OrderError("quantity must exceed the filled quantity")
        if inst.is_derivative and new_qty % inst.lot_size:
            raise OrderError("quantity must be a multiple of lot size")
        for px in (price, trigger):
            if px is not None and (px <= 0 or (inst.tick_size > 0 and px % inst.tick_size)):
                raise OrderError("invalid price")
        new = replace(
            o,
            qty=new_qty,
            price=o.price if price is None else price,
            trigger=o.trigger if trigger is None else trigger,
            order_type=o.order_type if order_type is None else order_type,
        )
        self._check_change(o, new, now)  # raises before anything is changed
        o.qty, o.price, o.trigger, o.order_type = new.qty, new.price, new.trigger, new.order_type
        o.updated_at = now
        self._emit_order(o, now, note="modified")
        q = self.quotes.get(o.token)
        if q is not None and o.status in (
            OrderStatus.OPEN,
            OrderStatus.PARTIAL,
            OrderStatus.TRIGGER_PENDING,
        ):
            self._match_one(o, inst, q, now)
        return o

    def cancel(self, order_id: str, now: datetime, reason: str = "cancelled by user") -> Order:
        o = self.orders.get(order_id)
        if o is None or o.status.is_final:
            raise OrderError("order is not open")
        o.status = OrderStatus.CANCELLED
        o.reject_reason = reason
        o.updated_at = now
        self._exits.pop(o.id, None)
        self._emit_order(o, now)
        return o

    def cancel_all(self, account_id: str, now: datetime) -> int:
        n = 0
        for o in list(self.orders.values()):
            if o.account_id == account_id and not o.status.is_final:
                self.cancel(o.id, now)
                n += 1
        return n

    def _emit_order(self, o: Order, now: datetime, note: str = "") -> None:
        self._emit(
            "order",
            now,
            o.account_id,
            {
                "id": o.id,
                "token": o.token,
                "side": o.side.value,
                "qty": o.qty,
                "filled": o.filled_qty,
                "avg_price": str(o.avg_price),
                "status": o.status.value,
                "type": o.order_type.value,
                "product": o.product.value,
                "price": str(o.price) if o.price is not None else None,
                "trigger": str(o.trigger) if o.trigger is not None else None,
                "reason": o.reject_reason,
                "tag": o.tag,
                "parent": o.parent_id,
                "note": note,
            },
        )

    # ================================================================ baskets
    def place_basket(self, reqs: list[OrderRequest], now: datetime, combined: bool) -> list[Order]:
        """ISO: each leg independently. COMB: all-or-none funds check (hedge benefit applies),
        legs then go to market together."""
        if not combined:
            return [self.place(r, now) for r in reqs]
        if not reqs:
            raise OrderError("empty basket")
        acc_id = reqs[0].account_id
        if any(r.account_id != acc_id for r in reqs):
            raise OrderError("basket legs must use one account")
        acc = self.accounts[acc_id]
        day = now.astimezone(IST).date()
        try:
            insts = [self._validate(r, now) for r in reqs]
            # Delivery legs are not margin: sells need the shares, buys need the full cash.
            sells: dict[str, int] = {}
            delivery = ZERO
            for inst, r in zip(insts, reqs, strict=True):
                if inst.kind is Kind.EQ and r.product is Product.CNC:
                    if r.side is Side.SELL:
                        sells[inst.token] = sells.get(inst.token, 0) + r.qty
                    else:
                        delivery += inst.value(self._ref_price(inst, r), r.qty)
            for token, qty in sells.items():
                self._check_holdings(acc, token, qty)
            legs = self._legs(acc)
            for inst, r in zip(insts, reqs, strict=True):
                legs.append(
                    MarginLeg(inst, r.side.sign * r.qty, self._ref_price(inst, r), r.product)
                )
            und = self._underlyings(legs)
            after = portfolio_margin(legs, und, self.rules, day, self.mis_leverage).total
            premium = sum(
                (
                    i.value(self._ref_price(i, r), r.qty) * (1 if r.side is Side.BUY else -1)
                    for i, r in zip(insts, reqs, strict=True)
                    if i.is_option
                ),
                ZERO,
            )
            need = max(after - acc.margin_used, ZERO) + max(premium, ZERO) + delivery
            if need > self.available(acc_id):
                raise OrderError(
                    f"insufficient funds for basket: need {need.quantize(Decimal('0.01'))}"
                )
        except OrderError as e:
            out = []
            for r in reqs:
                o = Order(
                    id=self.next_id("PO"),
                    account_id=r.account_id,
                    token=r.token,
                    side=r.side,
                    qty=r.qty,
                    order_type=r.order_type,
                    product=r.product,
                    created_at=now,
                    status=OrderStatus.REJECTED,
                    reject_reason=str(e),
                    tag=r.tag,
                )
                self.orders[o.id] = o
                self._emit_order(o, now)
                out.append(o)
            return out
        # Buys first so hedges exist before shorts (as brokers advise).
        ordered = sorted(
            zip(insts, reqs, strict=True), key=lambda x: 0 if x[1].side is Side.BUY else 1
        )
        placed = []
        for inst, r in ordered:
            oid = self.next_id("PO")
            o = Order(
                id=oid,
                account_id=r.account_id,
                token=r.token,
                side=r.side,
                qty=r.qty,
                order_type=r.order_type,
                product=r.product,
                created_at=now,
                price=r.price,
                trigger=r.trigger,
                tag=r.tag or "BASKET",
                updated_at=now,
            )
            self.orders[oid] = o
            if r.exits:
                self._exits[oid] = r.exits
            self._activate(o, inst, now)
            placed.append(o)
        return placed

    # ================================================================ GTT
    def create_gtt(
        self,
        account_id: str,
        token: str,
        legs: list[tuple[Decimal, OrderRequest]],
        now: datetime,
        expires_at: datetime,
    ) -> Gtt:
        if token not in self.instruments or account_id not in self.accounts:
            raise OrderError("unknown instrument or account")
        if not 1 <= len(legs) <= 2:
            raise OrderError("GTT needs one trigger (single) or two (OCO)")
        g = Gtt(self.next_id("GT"), account_id, token, now, expires_at, legs, self.ltp(token))
        self.gtts[g.id] = g
        self._emit("gtt", now, account_id, {"id": g.id, "status": g.status, "token": token})
        return g

    def cancel_gtt(self, gtt_id: str, now: datetime) -> None:
        g = self.gtts.get(gtt_id)
        if g is None or g.status != "ACTIVE":
            raise OrderError("GTT is not active")
        g.status = "CANCELLED"
        self._emit("gtt", now, g.account_id, {"id": g.id, "status": g.status})

    def _check_gtts(self, token: str, ltp: Decimal, now: datetime) -> None:
        for g in self.gtts.values():
            if g.token != token or g.status != "ACTIVE":
                continue
            if now >= g.expires_at:
                g.status = "EXPIRED"
                self._emit("gtt", now, g.account_id, {"id": g.id, "status": g.status})
                continue
            prev = g.last_ltp
            g.last_ltp = ltp
            if prev is None:
                continue
            for trg, req in g.legs:
                crossed = (prev < trg <= ltp) or (prev > trg >= ltp)
                if crossed:
                    g.status = "TRIGGERED"
                    o = self.place(replace(req, tag=req.tag or f"GTT:{g.id}"), now)
                    self._emit(
                        "gtt", now, g.account_id, {"id": g.id, "status": g.status, "order": o.id}
                    )
                    break

    # ================================================================ market data
    def on_quote(self, quote: Quote, now: datetime) -> None:
        """New quote: update marks, trailing stops, GTTs; match open orders for this token."""
        self.quotes[quote.token] = quote
        inst = self.instruments.get(quote.token)
        if inst is None:
            return
        self._update_trails(quote.token, quote.ltp, now)
        self._check_gtts(quote.token, quote.ltp, now)
        for o in sorted(
            (
                o
                for o in self.orders.values()
                if o.token == quote.token
                and o.status in (OrderStatus.OPEN, OrderStatus.PARTIAL, OrderStatus.TRIGGER_PENDING)
            ),
            key=lambda o: o.created_at,
        ):
            self._match_one(o, inst, quote, now)

    def _match(
        self, o: Order, inst: Instrument, q: Quote, now: datetime, arriving: bool = False
    ) -> None:
        if o.status.is_final or o.status is OrderStatus.AMO or o.remaining <= 0:
            return
        if self.use_quote_staleness and F.is_stale(q, now, self.rules):
            return
        if not self._session_open(inst, now):
            return
        if o.status is OrderStatus.TRIGGER_PENDING:
            if not F.stop_triggered(o, q.ltp):
                return
            o.triggered = True
            o.status = OrderStatus.OPEN
            self._emit_order(o, now, note="triggered")
        ot = o.order_type
        slices: list[F.FillSlice]
        if ot is OrderType.MARKET or (ot is OrderType.SL_M and o.triggered):
            slices = F.market_slices(inst, q, o.side, o.remaining, self.rules)
        elif ot is OrderType.TTL:
            o.price = F.ttl_limit(o, q.ltp, inst.tick_size)
            slices = (
                F.market_slices(inst, q, o.side, o.remaining, self.rules, limit=o.price)
                if (
                    (o.side is Side.BUY and q.best_ask is not None and q.best_ask <= o.price)
                    or (o.side is Side.SELL and q.best_bid is not None and q.best_bid >= o.price)
                )
                else []
            )
        else:  # LIMIT, or SL after trigger (acts as limit)
            if o.price is None:
                raise ValueError("o.price is required")
            if arriving or (o.triggered and o.filled_qty == 0):
                slices = F.market_slices(inst, q, o.side, o.remaining, self.rules, limit=o.price)
            else:
                slices = F.resting_limit_slices(inst, o, q, self.rules)
        for sl in slices:
            if o.remaining <= 0:
                break
            if not arriving:
                try:
                    self._check_fill(o, inst, sl, now)
                except OrderError as e:
                    self._stop_order(o, str(e), now)
                    return
            self._fill(o, inst, F.FillSlice(sl.price, min(sl.qty, o.remaining)), q.mid, now)
        if o.validity is Validity.IOC and not o.status.is_final:
            o.status = OrderStatus.CANCELLED
            o.reject_reason = "IOC remainder cancelled"
            self._emit_order(o, now)

    def on_bar(self, bar: Bar, now: datetime) -> None:
        """Backtest mode: match open orders against one OHLC bar, then mark at the close."""
        inst = self.instruments.get(bar.token)
        if inst is None:
            return
        for o in sorted(
            (
                o
                for o in self.orders.values()
                if o.token == bar.token
                and o.status in (OrderStatus.OPEN, OrderStatus.PARTIAL, OrderStatus.TRIGGER_PENDING)
            ),
            key=lambda o: o.created_at,
        ):
            sl = F.bar_fill(inst, o, bar, self.rules)
            if sl is not None:
                if o.status is OrderStatus.TRIGGER_PENDING:
                    o.triggered = True
                try:
                    self._check_fill(o, inst, sl, now)
                except OrderError as e:
                    self._stop_order(o, str(e), now)
                    continue
                self._fill(o, inst, sl, bar.open, now)
        self.quotes[bar.token] = Quote(bar.token, now, bar.close, volume=bar.volume, oi=bar.oi)
        self._update_trails(bar.token, bar.close, now)

    # ================================================================ fills
    def _fill(
        self, o: Order, inst: Instrument, sl: F.FillSlice, ref: Decimal, now: datetime
    ) -> Fill:
        acc = self.accounts[o.account_id]
        day = now.astimezone(IST).date()
        ch = fill_charges(
            self.rules,
            inst,
            side=o.side,
            qty=sl.qty,
            price=sl.price,
            product=o.product,
            day=day,
            broker=acc.broker,
            order_value_before=o.value_filled,
            brokerage_before=o.brokerage_charged,
        )
        dp_due = (
            inst.kind is Kind.EQ
            and o.product is Product.CNC
            and o.side is Side.SELL
            and (inst.token, day) not in acc.dp_charged
        )
        if dp_due:  # DP charge once per scrip per sell day
            acc.dp_charged.add((inst.token, day))
            for k, v in dp_charge(self.rules, acc.broker, day).items():
                ch[k] = ch.get(k, ZERO) + v
        f = Fill(
            self.next_id("PF"),
            o.id,
            o.account_id,
            o.token,
            o.side,
            sl.qty,
            sl.price,
            now,
            o.product,
            ref,
            ch,
            o.tag,
        )
        acc.apply_fill(inst, f)
        o.brokerage_charged += ch.get("brokerage", ZERO)
        o.avg_price = (o.avg_price * o.filled_qty + sl.price * sl.qty) / (o.filled_qty + sl.qty)
        o.filled_qty += sl.qty
        o.value_filled += inst.value(sl.price, sl.qty)
        o.status = OrderStatus.FILLED if o.remaining == 0 else OrderStatus.PARTIAL
        o.updated_at = now
        self.refresh_margin(acc, now)
        self._emit(
            "fill",
            now,
            o.account_id,
            {
                "id": f.id,
                "order": o.id,
                "token": o.token,
                "side": o.side.value,
                "qty": sl.qty,
                "price": str(sl.price),
                "ref": str(ref),
                "product": o.product.value,
                "tag": o.tag,
                "charges": {k: str(v) for k, v in ch.items()},
            },
        )
        self._emit_order(o, now)
        self._after_fill(o, inst, f, now)
        return f

    def _after_fill(self, o: Order, inst: Instrument, f: Fill, now: datetime) -> None:
        # OCO: an exit filled -> shrink / cancel its sibling(s)
        if o.oco_group:
            for s in self.orders.values():
                if s.oco_group == o.oco_group and s.id != o.id and not s.status.is_final:
                    s.qty = max(s.qty - f.qty, s.filled_qty)
                    if s.remaining <= 0:
                        s.status = OrderStatus.CANCELLED
                        s.reject_reason = "OCO sibling filled"
                    self._emit_order(s, now)
            if o.status is OrderStatus.FILLED:
                self._trails.pop(o.oco_group, None)
        ex = self._exits.get(o.id)
        if ex is not None:
            self._arm_exits(o, inst, f, ex, now)
        self._fit_exits(o, now)

    def _fit_exits(self, o: Order, now: datetime) -> None:
        """Targets and stops never cover more than the open position, else a stop that fires after
        a part sale would open a short. The oldest entry gives way first (FIFO)."""
        acc = self.accounts[o.account_id]
        if o.product is Product.CNC:
            h = acc.holdings.get(o.token)
            held = h.qty if h else 0
        else:
            p = acc.positions.get((o.token, o.product))
            held = p.qty if p else 0
        groups: dict[tuple[Side, str], list[Order]] = {}
        for s in self.orders.values():
            if (
                s.account_id == o.account_id
                and s.token == o.token
                and s.product is o.product
                and s.tag in ENGINE_EXITS
                and not s.status.is_final
            ):
                groups.setdefault((s.side, s.oco_group or s.id), []).append(s)
        for side in Side:
            covers = max(held if side is Side.SELL else -held, 0)
            mine = [g for (sd, _), g in groups.items() if sd is side]
            excess = sum(max(s.remaining for s in g) for g in mine) - covers
            for g in mine:
                if excess <= 0:
                    break
                size = max(s.remaining for s in g)
                left = max(size - excess, 0)
                excess -= size - left
                for s in g:
                    if s.remaining <= left:
                        continue
                    s.qty = s.filled_qty + left
                    s.updated_at = now
                    if left == 0:
                        s.status = OrderStatus.CANCELLED
                        s.reject_reason = "position closed"
                    self._emit_order(s, now, note="" if left == 0 else "exit resized")

    def _arm_exits(self, entry: Order, inst: Instrument, f: Fill, ex: Exits, now: datetime) -> None:
        group = entry.id
        existing = [
            s for s in self.orders.values() if s.oco_group == group and not s.status.is_final
        ]
        if existing:  # partial entry fill: grow exits
            for s in existing:
                s.qty += f.qty
                self._emit_order(s, now, note="exit resized")
            return
        side = entry.side.opposite
        if ex.target is not None:
            t = Order(
                self.next_id("PO"),
                entry.account_id,
                entry.token,
                side,
                f.qty,
                OrderType.LIMIT,
                entry.product,
                now,
                price=ex.target,
                tag="TARGET",
                parent_id=entry.id,
                oco_group=group,
                updated_at=now,
            )
            self.orders[t.id] = t
            self._emit_order(t, now)
        stop = ex.stop
        if stop is None and ex.trail is not None:
            stop = f.price - entry.side.sign * ex.trail
        if stop is not None:
            stop = F.round_to_tick(stop, inst.tick_size, side)
            s = Order(
                self.next_id("PO"),
                entry.account_id,
                entry.token,
                side,
                f.qty,
                OrderType.SL_M,
                entry.product,
                now,
                trigger=stop,
                tag="STOP",
                parent_id=entry.id,
                oco_group=group,
                status=OrderStatus.TRIGGER_PENDING,
                updated_at=now,
            )
            self.orders[s.id] = s
            self._emit_order(s, now)
            if ex.trail is not None:
                self._trails[group] = _Trail(best=f.price, points=ex.trail)

    def _update_trails(self, token: str, ltp: Decimal, now: datetime) -> None:
        for group, tr in self._trails.items():
            entry = self.orders.get(group)
            if entry is None or entry.token != token:
                continue
            better = (ltp > tr.best) if entry.side is Side.BUY else (ltp < tr.best)
            if not better:
                continue
            tr.best = ltp
            inst = self.instruments[token]
            new_trg = F.round_to_tick(
                ltp - entry.side.sign * tr.points, inst.tick_size, entry.side.opposite
            )
            for s in self.orders.values():
                if s.oco_group == group and s.tag == "STOP" and not s.status.is_final:
                    improves = (
                        (new_trg > (s.trigger or ZERO))
                        if entry.side is Side.BUY
                        else (new_trg < (s.trigger or new_trg + 1))
                    )
                    if improves:
                        s.trigger = new_trg
                        self._emit_order(s, now, note="trailing stop moved")

    # ================================================================ position helpers
    def close_position(
        self,
        account_id: str,
        token: str,
        product: Product,
        now: datetime,
        tag: str = "EXIT",
        qty: int | None = None,
    ) -> Order | None:
        acc = self.accounts[account_id]
        p = acc.positions.get((token, product))
        if product is Product.CNC:
            h = acc.holdings.get(token)
            have = h.qty if h else 0
            if have <= 0:
                return None
            return self.place(
                OrderRequest(account_id, token, Side.SELL, qty or have, product=product, tag=tag),
                now,
            )
        if p is None or p.qty == 0:
            return None
        side = Side.SELL if p.qty > 0 else Side.BUY
        return self.place(
            OrderRequest(account_id, token, side, qty or abs(p.qty), product=product, tag=tag), now
        )

    # ================================================================ session events
    def on_time(self, now: datetime) -> None:
        """Call at least once a minute (paper) or per bar (backtest)."""
        day = now.astimezone(IST).date()
        for exch in Exchange:
            s = self.rules.session(exch, day)
            if s is None:
                continue
            if s.open <= now < s.close:
                self._release_amo(exch, now)
            if s.mis_squareoff <= now < s.close:
                self._square_off(exch, now)
            if now >= s.close:
                self._force_flat_mis(exch, now)
                self._expire_day_orders(exch, now)
        self._rms_check(now)

    def _release_amo(self, exch: Exchange, now: datetime) -> None:
        for o in list(self.orders.values()):
            if o.status is OrderStatus.AMO and self.instruments[o.token].exchange is exch:
                o.is_amo = False
                try:
                    self._check_release(o, now)
                except OrderError as e:
                    self._stop_order(o, str(e), now)
                    continue
                self._activate(o, self.instruments[o.token], now)

    def _check_release(self, o: Order, now: datetime) -> None:
        """The night can change the account: kill switch, limits, cash and shares are checked again
        at the open. Prices are not: the last quote is from the day before."""
        req = OrderRequest(
            o.account_id,
            o.token,
            o.side,
            o.qty,
            order_type=o.order_type,
            product=o.product,
            validity=o.validity,
            price=o.price,
            trigger=o.trigger,
            ttl_offset=o.ttl_offset,
            tag=o.tag,
        )
        inst = self._validate(req, now, o, price_checks=False)
        # Without any price yet (engine just restarted) the check at the fill has to do.
        if o.price is not None or o.trigger is not None or self.ltp(o.token) is not None:
            self._check_funds(inst, req, now, o)

    def _square_off(self, exch: Exchange, now: datetime) -> None:
        for o in list(self.orders.values()):
            if (
                o.product is Product.MIS
                and not o.status.is_final
                and o.status is not OrderStatus.AMO
                and self.instruments[o.token].exchange is exch
                and not o.tag.startswith("AUTO")
            ):
                self.cancel(o.id, now, "MIS square-off")
        for acc in self.accounts.values():
            for (tok, prod), p in list(acc.positions.items()):
                if prod is Product.MIS and p.qty and self.instruments[tok].exchange is exch:
                    pending = any(
                        o.token == tok
                        and o.account_id == acc.id
                        and o.tag == "AUTO_SQOFF"
                        and not o.status.is_final
                        for o in self.orders.values()
                    )
                    if not pending:
                        self.close_position(acc.id, tok, prod, now, tag="AUTO_SQOFF")

    def _force_flat_mis(self, exch: Exchange, now: datetime) -> None:
        """At the close, any MIS position still open (no liquidity during square-off) is closed
        at the last traded price, as the broker would."""
        for acc in self.accounts.values():
            for (tok, prod), p in list(acc.positions.items()):
                inst = self.instruments[tok]
                px = self.ltp(tok)
                if prod is not Product.MIS or not p.qty or inst.exchange is not exch or px is None:
                    continue
                side = Side.SELL if p.qty > 0 else Side.BUY
                o = Order(
                    self.next_id("PO"),
                    acc.id,
                    tok,
                    side,
                    abs(p.qty),
                    OrderType.MARKET,
                    Product.MIS,
                    now,
                    tag="AUTO_SQOFF_CLOSE",
                    updated_at=now,
                )
                self.orders[o.id] = o
                self._fill(o, inst, F.FillSlice(px, abs(p.qty)), px, now)

    def _expire_day_orders(self, exch: Exchange, now: datetime) -> None:
        for o in list(self.orders.values()):
            if (
                not o.status.is_final
                and o.status is not OrderStatus.AMO
                and self.instruments[o.token].exchange is exch
                and not (o.oco_group and o.product is not Product.MIS)
            ):
                o.status = OrderStatus.EXPIRED
                o.reject_reason = "day order expired at close"
                o.updated_at = now
                self._emit_order(o, now)

    def _rms_check(self, now: datetime) -> None:
        """Broker-style RMS: if losses consume the margin (available < 0 and MTM loss >= threshold
        x margin), square off derivative and MIS positions. Also the daily loss limit."""
        prices = self.prices()
        for acc in self.accounts.values():
            lim = self.limits.get(acc.id, AccountLimits())
            if lim.daily_loss_limit is not None and lim.loss_breached_at is None:
                eq = self.equity(acc.id)
                start = self._day_start_equity.get(acc.id, eq)
                if start - eq >= lim.daily_loss_limit:
                    self._daily_loss_breach(acc, lim, start, eq, now)
            if acc.margin_used <= 0:
                continue
            mtm = acc.margin_style_mtm(self.instruments, prices)
            loss = -mtm if mtm < 0 else ZERO
            if (
                acc.available(self.instruments, prices) < 0
                and loss >= acc.margin_used * self.rules.margin.rms_squareoff_loss_pct
            ):
                self._emit("alert", now, acc.id, {"type": "rms_squareoff", "loss": str(loss)})
                for (tok, prod), p in list(acc.positions.items()):
                    if p.qty and prod is not Product.CNC:
                        self.close_position(acc.id, tok, prod, now, tag="AUTO_RMS")

    def _daily_loss_breach(
        self, acc: Account, lim: AccountLimits, start: Decimal, eq: Decimal, now: datetime
    ) -> None:
        """Daily loss = session-start equity - equity now. Equity is cash + MTM, so the loss covers
        realized P&L, unrealized P&L and every charge already debited.

        Response (rules ``[risk]``; knowledge 16-risk-and-portfolio/risk-of-ruin-and-drawdown-
        control.md "no new trades today"): block new entries for the rest of the session, cancel
        pending entry orders, keep exits (stops, targets, sells of holdings) working, alert. Open
        positions are never squared off here: there is no documented, tested liquidation policy.
        """
        lim.loss_breached_at = now
        cancelled: list[str] = []
        if self.rules.risk.cancel_pending_entries_on_daily_loss:
            for o in list(self.orders.values()):
                if (
                    o.account_id != acc.id
                    or o.status.is_final
                    or o.oco_group
                    or o.parent_id
                    or o.tag.startswith("AUTO")
                ):
                    continue
                inst = self.instruments[o.token]
                if self._is_exit(acc, inst, o.side, o.product, o.remaining):
                    continue
                self.cancel(o.id, now, reason="daily loss limit reached: pending entry cancelled")
                cancelled.append(o.id)
        self._emit(
            "alert",
            now,
            acc.id,
            {
                "type": "daily_loss_limit",
                "equity": str(eq),
                "day_start_equity": str(start),
                "loss": str(start - eq),
                "limit": str(lim.daily_loss_limit),
                "response": "block_new_entries" + (",cancel_pending_entries" if cancelled else ""),
                "cancelled": ",".join(cancelled),
            },
        )

    def equity(self, account_id: str) -> Decimal:
        """Cash + market value of premium-style holdings/positions + unsettled margin-style MTM."""
        acc = self.accounts[account_id]
        prices = self.prices()
        total = acc.cash + acc.margin_style_mtm(self.instruments, prices)
        for (tok, prod), p in acc.positions.items():
            inst = self.instruments[tok]
            if (
                p.qty
                and not is_margin_style(inst, prod)
                and prod is not Product.CNC
                and tok in prices
            ):
                total += inst.value(prices[tok], p.qty)
        for tok, h in acc.holdings.items():
            if h.qty and tok in prices:
                total += self.instruments[tok].value(prices[tok], h.qty)
        return total

    def end_of_day(self, now: datetime, settle_prices: dict[str, Decimal] | None = None) -> None:
        """After all sessions closed: futures MTM settlement at the settle price (default LTP)."""
        prices = dict(self.prices())
        if settle_prices:
            prices.update(settle_prices)
        for acc in self.accounts.values():
            acc.settle_mtm(now, self.instruments, prices)
            self.refresh_margin(acc, now)
            self._emit("ledger", now, acc.id, {"cash": str(acc.cash), "eod": True})

    def start_of_day(self, now: datetime) -> None:
        for acc in self.accounts.values():
            acc.roll_day()
            acc.dp_charged = {k for k in acc.dp_charged if k[1] >= now.astimezone(IST).date()}
            self._day_start_equity[acc.id] = self.equity(acc.id)
        for lim in self.limits.values():
            lim.loss_breached_at = None  # new session; a manual kill switch stays on

    def position(self, account_id: str, token: str, product: Product) -> Position | None:
        return self.accounts[account_id].positions.get((token, product))

    def post_cash(
        self, account_id: str, now: datetime, kind: Entry, amount: Decimal, note: str
    ) -> None:
        self.accounts[account_id].post(now, kind, amount, note=note)
        self._emit(
            "ledger", now, account_id, {"kind": kind.value, "amount": str(amount), "note": note}
        )
