"""Core value types: instruments, quotes, orders, fills."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

ZERO = Decimal(0)


class Exchange(StrEnum):
    NSE = "NSE"
    BSE = "BSE"
    NFO = "NFO"
    BFO = "BFO"
    MCX = "MCX"
    CDS = "CDS"


class Kind(StrEnum):
    EQ = "EQ"  # cash equity / ETF
    IDX = "IDX"  # index (not tradable; underlying only)
    FUT = "FUT"
    CE = "CE"
    PE = "PE"


class AssetClass(StrEnum):
    EQUITY = "equity"  # NSE/BSE cash + NFO/BFO
    COMMODITY = "commodity"  # MCX
    CURRENCY = "currency"  # CDS


class Settlement(StrEnum):
    CASH = "cash"
    PHYSICAL = "physical"
    DEVOLVE = "devolve"  # MCX options devolve into futures
    NONE = "none"


class Side(StrEnum):
    BUY = "BUY"
    SELL = "SELL"

    @property
    def sign(self) -> int:
        return 1 if self is Side.BUY else -1

    @property
    def opposite(self) -> Side:
        return Side.SELL if self is Side.BUY else Side.BUY


class OrderType(StrEnum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    SL = "SL"  # stop-limit: trigger, then limit
    SL_M = "SL_M"  # stop-market
    TTL = "TTL"  # trailing/auto limit: limit tracks LTP by an offset until filled


class Product(StrEnum):
    CNC = "CNC"  # equity delivery
    MIS = "MIS"  # intraday, auto square-off
    NRML = "NRML"  # derivatives carry-forward


class Validity(StrEnum):
    DAY = "DAY"
    IOC = "IOC"


class OrderStatus(StrEnum):
    OPEN = "OPEN"  # resting (limit) or waiting for trigger
    TRIGGER_PENDING = "TRIGGER_PENDING"
    PARTIAL = "PARTIAL"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    AMO = "AMO"  # queued for the next session open

    @property
    def is_final(self) -> bool:
        return self in {
            OrderStatus.FILLED,
            OrderStatus.CANCELLED,
            OrderStatus.REJECTED,
            OrderStatus.EXPIRED,
        }


@dataclass(frozen=True)
class Instrument:
    token: str
    exchange: Exchange
    kind: Kind
    symbol: str  # trading symbol, e.g. NIFTY08DEC2625700CE
    underlying: str  # e.g. NIFTY, RELIANCE, GOLD, USDINR
    lot_size: int = 1
    tick_size: Decimal = Decimal("0.05")
    expiry: date | None = None
    strike: Decimal | None = None
    multiplier: Decimal = Decimal(1)  # value per (price unit x qty unit); MCX/CDS contract factors
    freeze_qty: int | None = None
    settlement: Settlement = Settlement.NONE
    underlying_token: str | None = None
    is_index_underlying: bool = False
    name: str = ""

    @property
    def asset_class(self) -> AssetClass:
        if self.exchange is Exchange.MCX:
            return AssetClass.COMMODITY
        if self.exchange is Exchange.CDS:
            return AssetClass.CURRENCY
        return AssetClass.EQUITY

    @property
    def is_option(self) -> bool:
        return self.kind in (Kind.CE, Kind.PE)

    @property
    def is_derivative(self) -> bool:
        return self.kind in (Kind.FUT, Kind.CE, Kind.PE)

    def value(self, price: Decimal, qty: int) -> Decimal:
        """Rupee value of ``qty`` units at ``price`` (premium value for options)."""
        return price * qty * self.multiplier


@dataclass(frozen=True)
class Level:
    price: Decimal
    qty: int


@dataclass(frozen=True)
class Quote:
    """Market snapshot for one instrument. ``bids``/``asks`` best first; may be empty."""

    token: str
    ts: datetime
    ltp: Decimal
    bids: tuple[Level, ...] = ()
    asks: tuple[Level, ...] = ()
    volume: int = 0
    oi: int = 0
    upper_circuit: Decimal | None = None
    lower_circuit: Decimal | None = None
    close: Decimal | None = None  # previous close

    @property
    def best_bid(self) -> Decimal | None:
        return self.bids[0].price if self.bids else None

    @property
    def best_ask(self) -> Decimal | None:
        return self.asks[0].price if self.asks else None

    @property
    def mid(self) -> Decimal:
        if self.bids and self.asks:
            return (self.bids[0].price + self.asks[0].price) / 2
        return self.ltp


@dataclass(frozen=True)
class Bar:
    token: str
    ts: datetime  # bar open time (UTC)
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int = 0
    oi: int = 0


@dataclass
class Order:
    id: str
    account_id: str
    token: str
    side: Side
    qty: int
    order_type: OrderType
    product: Product
    created_at: datetime
    validity: Validity = Validity.DAY
    price: Decimal | None = None  # limit price
    trigger: Decimal | None = None  # SL / SL-M trigger
    ttl_offset: Decimal | None = None  # TTL: limit = LTP +/- offset
    status: OrderStatus = OrderStatus.OPEN
    filled_qty: int = 0
    avg_price: Decimal = ZERO
    reject_reason: str = ""
    tag: str = ""  # e.g. AUTO_SQOFF, TARGET, STOP, GTT, BASKET:<id>, ADVISOR:<rec>
    parent_id: str | None = None  # attached exits point to their entry order
    oco_group: str | None = None  # cancel siblings when one fills
    is_amo: bool = False
    triggered: bool = False
    updated_at: datetime | None = None
    brokerage_charged: Decimal = ZERO  # cumulative, so partial fills don't double-charge
    value_filled: Decimal = ZERO

    @property
    def remaining(self) -> int:
        return self.qty - self.filled_qty


@dataclass(frozen=True)
class Fill:
    id: str
    order_id: str
    account_id: str
    token: str
    side: Side
    qty: int
    price: Decimal
    ts: datetime
    product: Product
    reference_price: Decimal  # mid (or LTP) at the time, for slippage audit
    charges: dict[str, Decimal] = field(default_factory=dict)
    tag: str = ""

    @property
    def charges_total(self) -> Decimal:
        return sum(self.charges.values(), ZERO)
