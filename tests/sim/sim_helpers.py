from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal

from retcom_market.sim.rules import IST
from retcom_market.sim.types import (
    Exchange,
    Instrument,
    Kind,
    Level,
    Quote,
    Settlement,
)

D = Decimal
DAY = date(2026, 12, 8)  # Tuesday, trading day; NIFTY weekly expiry
EXP = date(2026, 12, 8)
STOCK_EXP = date(2026, 12, 29)


def at(hh: int, mm: int, ss: int = 0, day: date = DAY) -> datetime:
    return datetime.combine(day, time(hh, mm, ss), tzinfo=IST)


def instruments() -> list[Instrument]:
    return [
        Instrument("2885", Exchange.NSE, Kind.EQ, "RELIANCE-EQ", "RELIANCE", name="Reliance"),
        Instrument("26000", Exchange.NSE, Kind.IDX, "NIFTY", "NIFTY", tick_size=D("0.05")),
        Instrument(
            "F1",
            Exchange.NFO,
            Kind.FUT,
            "NIFTY29DEC26FUT",
            "NIFTY",
            lot_size=65,
            expiry=date(2026, 12, 29),
            settlement=Settlement.CASH,
            underlying_token="26000",
            is_index_underlying=True,
            freeze_qty=1755,
        ),
        Instrument(
            "C25700",
            Exchange.NFO,
            Kind.CE,
            "NIFTY08DEC2625700CE",
            "NIFTY",
            lot_size=65,
            expiry=EXP,
            strike=D("25700"),
            settlement=Settlement.CASH,
            underlying_token="26000",
            is_index_underlying=True,
        ),
        Instrument(
            "C25800",
            Exchange.NFO,
            Kind.CE,
            "NIFTY08DEC2625800CE",
            "NIFTY",
            lot_size=65,
            expiry=EXP,
            strike=D("25800"),
            settlement=Settlement.CASH,
            underlying_token="26000",
            is_index_underlying=True,
        ),
        Instrument(
            "P25600",
            Exchange.NFO,
            Kind.PE,
            "NIFTY08DEC2625600PE",
            "NIFTY",
            lot_size=65,
            expiry=EXP,
            strike=D("25600"),
            settlement=Settlement.CASH,
            underlying_token="26000",
            is_index_underlying=True,
        ),
        Instrument(
            "P25500",
            Exchange.NFO,
            Kind.PE,
            "NIFTY08DEC2625500PE",
            "NIFTY",
            lot_size=65,
            expiry=EXP,
            strike=D("25500"),
            settlement=Settlement.CASH,
            underlying_token="26000",
            is_index_underlying=True,
        ),
        Instrument(
            "RC1500",
            Exchange.NFO,
            Kind.CE,
            "RELIANCE29DEC261500CE",
            "RELIANCE",
            lot_size=500,
            expiry=STOCK_EXP,
            strike=D("1500"),
            settlement=Settlement.PHYSICAL,
            underlying_token="2885",
        ),
        Instrument(
            "RF",
            Exchange.NFO,
            Kind.FUT,
            "RELIANCE29DEC26FUT",
            "RELIANCE",
            lot_size=500,
            expiry=STOCK_EXP,
            settlement=Settlement.PHYSICAL,
            underlying_token="2885",
        ),
        Instrument(
            "GOLDF",
            Exchange.MCX,
            Kind.FUT,
            "GOLD05FEB27FUT",
            "GOLD",
            lot_size=1,
            tick_size=D("1"),
            multiplier=D("100"),
            expiry=date(2027, 2, 5),
            settlement=Settlement.PHYSICAL,
        ),
        Instrument(
            "GOLDC",
            Exchange.MCX,
            Kind.CE,
            "GOLD26JAN27130000CE",
            "GOLD",
            lot_size=1,
            tick_size=D("0.5"),
            multiplier=D("100"),
            expiry=date(2026, 12, 8),
            strike=D("130000"),
            settlement=Settlement.DEVOLVE,
            underlying_token="GOLDF",
        ),
        Instrument(
            "USDF",
            Exchange.CDS,
            Kind.FUT,
            "USDINR29DEC26FUT",
            "USDINR",
            lot_size=1,
            tick_size=D("0.0025"),
            multiplier=D("1000"),
            expiry=date(2026, 12, 29),
            settlement=Settlement.CASH,
        ),
    ]


def quote(
    token: str,
    ltp: str,
    ts: datetime,
    bid: str | None = None,
    ask: str | None = None,
    qty: int = 100_000,
    **kw: object,
) -> Quote:
    bids = (Level(D(bid), qty),) if bid else ()
    asks = (Level(D(ask), qty),) if ask else ()
    return Quote(token, ts, D(ltp), bids, asks, **kw)  # type: ignore[arg-type]
