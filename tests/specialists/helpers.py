"""Synthetic, deterministic test data (never used outside tests)."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal as D

from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.options import Chain, Quote, Strike
from retcom_market.specialists.inputs import PriceSeries, Request, session_day

T0 = datetime(2025, 1, 1, 3, 45, tzinfo=UTC)


def bars(n: int, drift: float = 0.002, start: float = 100.0, amp: float = 3.0) -> tuple[Bar, ...]:
    out = []
    for i in range(n):
        c = start * (1 + drift) ** i + amp * math.sin(i / 3)
        close = D(str(round(c, 2)))
        out.append(
            Bar(
                ts=T0 + timedelta(days=i),
                open=close - D("0.5"),
                high=close + D(1),
                low=close - D(1),
                close=close,
                volume=100_000,
            )
        )
    return tuple(out)


def series(bs: tuple[Bar, ...], sym: str = "TEST", snap: str = "snap:bars:1") -> PriceSeries:
    return PriceSeries(
        symbol=sym,
        bars=bs,
        snapshot_id=snap,
        source="test",
        fetched_at=bs[-1].ts + timedelta(hours=12),
    )


def request(bs: tuple[Bar, ...], horizon: str = "swing", fresh: bool = True) -> Request:
    last = session_day(bs[-1])
    return Request(
        instrument="TEST",
        horizon=horizon,  # type: ignore[arg-type]
        now=bs[-1].ts + timedelta(hours=12),
        last_session=last if fresh else last + timedelta(days=3),
    )


def quote(oi: int, bid: str = "10", ask: str = "10.5", iv: str | None = "15") -> Quote:
    return Quote(
        bid=D(bid),
        ask=D(ask),
        oi=oi,
        oi_change=oi // 10,
        volume=5000,
        iv=None if iv is None else D(iv),
    )


def chain(spot: str = "100") -> Chain:
    strikes = []
    for k, coi, poi in (
        (90, 100, 900),
        (95, 200, 700),
        (100, 500, 500),
        (105, 800, 200),
        (110, 1200, 100),
    ):
        strikes.append(Strike(strike=D(k), call=quote(coi, "6", "6.2"), put=quote(poi, "3", "3.1")))
    return Chain(underlying="TEST", spot=D(spot), lot_size=50, strikes=tuple(strikes))


EXPIRY = date(2025, 6, 26)
