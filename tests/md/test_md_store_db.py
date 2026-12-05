"""md store integration tests (TimescaleDB). Need TEST_DATABASE_URL (a disposable DB with the
timescaledb extension available); skipped otherwise."""

from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import Engine, create_engine, select, text

from retcom_market.md import db, store
from retcom_market.md.candles import MinuteBar
from retcom_market.md.smartapi import Candle
from retcom_market.sim.types import Exchange, Instrument, Kind, Settlement

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [pytest.mark.db, pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")]
D = Decimal
T0 = datetime(2026, 12, 8, 3, 45, tzinfo=UTC)


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    eng = create_engine(URL or "")
    with eng.begin() as c:
        c.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb"))
        c.execute(text("DROP SCHEMA IF EXISTS md CASCADE"))
        c.execute(text("CREATE SCHEMA md"))
    db.metadata.create_all(eng)
    yield eng
    with eng.begin() as c:
        c.execute(text("DROP SCHEMA IF EXISTS md CASCADE"))
    eng.dispose()


def test_instruments_upsert_and_deactivate(engine: Engine) -> None:
    i = Instrument(
        token="2885",
        exchange=Exchange.NSE,
        kind=Kind.EQ,
        symbol="RELIANCE-EQ",
        underlying="RELIANCE",
        lot_size=1,
        tick_size=D("0.1"),
        settlement=Settlement.NONE,
    )
    old = Instrument(
        token="1",
        exchange=Exchange.NFO,
        kind=Kind.FUT,
        symbol="OLDFUT",
        underlying="OLD",
        lot_size=10,
        tick_size=D("0.05"),
        expiry=date(2026, 12, 1),
        settlement=Settlement.PHYSICAL,
    )
    store.upsert_instruments(engine, [i, old], T0)
    store.upsert_instruments(engine, [i], T0 + timedelta(days=1))
    t = db.Instrument.__table__
    with engine.connect() as c:
        rows = {r.token: r.active for r in c.execute(select(t.c.token, t.c.active))}
    assert rows == {"2885": True, "1": False}


def test_hist_repairs_only_gapped_live_bars(engine: Engine) -> None:
    live = [
        MinuteBar("2885", T0, D(1), D(2), D(1), D(2), 5, 0, 3, gap=False),
        MinuteBar("2885", T0 + timedelta(minutes=1), D(1), D(2), D(1), D(2), 5, 0, 3, gap=True),
    ]
    store.upsert_live_bars(engine, {"2885": "NSE"}, live)
    hist = [Candle(T0 + timedelta(minutes=k), D(9), D(9), D(9), D(9), 99) for k in range(3)]
    store.upsert_hist_candles(engine, "2885", "NSE", hist, daily=False)
    t = db.Candle1m.__table__
    with engine.connect() as c:
        got = {r.ts: (r.close, r.source) for r in c.execute(select(t.c.ts, t.c.close, t.c.source))}
    assert got[T0] == (D(2), "live")
    assert got[T0 + timedelta(minutes=1)] == (D(9), "hist")
    assert got[T0 + timedelta(minutes=2)] == (D(9), "hist")


def test_sync_state(engine: Engine) -> None:
    assert store.get_sync(engine, "2885", "NSE", "ONE_DAY") is None
    store.set_sync(engine, "2885", "NSE", "ONE_DAY", T0, T0)
    store.set_sync(engine, "2885", "NSE", "ONE_DAY", T0 + timedelta(days=9), T0, failed=True)
    assert store.get_sync(engine, "2885", "NSE", "ONE_DAY") == T0


def test_load_instruments_roundtrip(engine: Engine) -> None:
    got = store.load_instruments(engine, tokens=["2885", "1"])
    assert [i.token for i in got] == ["2885"]
    assert got[0].tick_size == D("0.1") and got[0].kind is Kind.EQ
    assert store.load_instruments(engine, tokens=["1"], active_only=False)[0].expiry == date(
        2026, 12, 1
    )
