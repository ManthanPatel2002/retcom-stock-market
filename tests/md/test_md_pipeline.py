from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from retcom_market.md import bus
from retcom_market.md.backfill import backfill, to_parquet, windows
from retcom_market.md.candles import CandleBuilder, MinuteBar, roll_up
from retcom_market.md.recorder import chain_window, feed_live, nearest_expiries, snapshot_rows
from retcom_market.md.service import MdService, TickTee, replay_file
from retcom_market.md.smartapi import Candle, SmartApiError
from retcom_market.md.subs import SubRequest, plan
from retcom_market.md.ws import QUOTE, SNAP, Tick
from retcom_market.sim.types import Exchange, Instrument, Kind, Level, Settlement

D = Decimal
T0 = datetime(2026, 12, 8, 3, 45, tzinfo=UTC)  # 09:15 IST


def tick(tok: str, sec: int, px: str, vol: int = 0, mode: int = QUOTE) -> Tick:
    return Tick(
        mode=mode,
        exchange_type=1,
        token=tok,
        seq=sec,
        exch_ts=T0 + timedelta(seconds=sec),
        ltp=D(px),
        volume=vol,
        bids=(Level(D(px) - D("0.05"), 10),),
        asks=(Level(D(px) + D("0.05"), 10),),
    )


# ------------------------------------------------------------------ candles
def test_candle_builder_ohlcv_and_volume_delta() -> None:
    b = CandleBuilder()
    assert b.on_tick(tick("1", 0, "100", 1000)) == []
    b.on_tick(tick("1", 20, "102", 1500))
    b.on_tick(tick("1", 40, "99", 1400))  # cumulative volume never goes backwards
    done = b.on_tick(tick("1", 61, "101", 2000))
    assert len(done) == 1
    bar = done[0]
    assert (bar.open, bar.high, bar.low, bar.close) == (D(100), D(102), D(99), D(99))
    assert bar.volume == 500 and bar.ticks == 3
    assert b.on_tick(tick("1", 30, "500", 2100)) == []  # late tick ignored
    flushed = b.flush(T0 + timedelta(minutes=2))
    assert flushed[0].volume == 600


def test_gap_flag_and_rollup() -> None:
    b = CandleBuilder()
    b.on_tick(tick("1", 0, "100"))
    b.mark_gap()
    b.on_tick(tick("1", 10, "101"))
    bars = b.flush(T0 + timedelta(minutes=1))
    assert bars[0].gap
    ones = [
        MinuteBar(
            "1", T0 + timedelta(minutes=i), D(100 + i), D(101 + i), D(99 + i), D(100 + i), 10, 0, 1
        )
        for i in range(10)
    ]
    fives = roll_up(ones, 5, T0)
    assert len(fives) == 2 and fives[0].volume == 50 and fives[0].high == D(105)
    assert fives[1].open == D(105) and fives[1].close == D(109)
    with pytest.raises(ValueError):
        roll_up(ones, 0, T0)


# ------------------------------------------------------------------ subscriptions
def test_plan_priorities_and_budget() -> None:
    reqs = [SubRequest(str(i), 2, 1, 3) for i in range(30)]
    reqs += [SubRequest("5", 2, 3, 0), SubRequest("999", 1, 2, 0)]
    p = plan(reqs, connections=2, per_conn=10)
    assert p.total() == 20 and len(p.dropped) == 11
    first = p.conns[0]
    assert "5" in first[SNAP][2] and "999" in first[2][1]  # priority 0 kept, richest mode


# ------------------------------------------------------------------ bus codec
def test_tick_json_roundtrip_and_validation() -> None:
    t = tick("2885", 5, "1000.05", 77, mode=SNAP)
    back = bus.tick_from_json(bus.tick_to_json(t))
    assert back.ltp == t.ltp and back.bids == t.bids and back.exch_ts == t.exch_ts
    with pytest.raises(ValueError):
        bus.tick_from_json('{"k":"abc","p":"1","m":1,"x":1,"s":1,"ts":"2026-12-08T00:00:00+00:00"}')
    with pytest.raises(ValueError):
        bus.want_from_json('[["1", 99, 1, 0]]')
    assert bus.want_from_json(bus.want_to_json([SubRequest("1", 2, 3, 1)])) == [
        SubRequest("1", 2, 3, 1)
    ]


# ------------------------------------------------------------------ backfill
def test_windows_and_resumable_backfill() -> None:
    a, b = T0, T0 + timedelta(days=75)
    ws = windows(a, b, "ONE_MINUTE")
    # 20-day 1m windows keep each response under the ~8,000-row cap (backfill.ROW_CAP)
    assert len(ws) == 4 and ws[0][1] - ws[0][0] == timedelta(days=20) and ws[-1][1] == b
    state: dict[str, datetime] = {}
    saved: list[int] = []
    calls = {"n": 0}

    async def fetch(ex: str, tok: str, iv: str, s: datetime, e: datetime) -> list[Candle]:
        calls["n"] += 1
        if calls["n"] == 2:
            raise SmartApiError("timeout")
        return [Candle(s, D(1), D(1), D(1), D(1), 1)]

    def sync_set(tok: str, ex: str, iv: str, until: datetime, failed: bool) -> None:
        if not failed:
            state["d"] = until

    r = asyncio.run(
        backfill(
            fetch,
            lambda t, e, c: saved.append(len(c)),
            lambda t, e, i: state.get("d"),
            sync_set,
            "1",
            "NSE",
            "ONE_MINUTE",
            a,
            b,
        )
    )
    assert r.windows == 1 and r.failures == 1 and state["d"] == ws[0][1]
    r2 = asyncio.run(
        backfill(
            fetch,
            lambda t, e, c: saved.append(len(c)),
            lambda t, e, i: state.get("d"),
            sync_set,
            "1",
            "NSE",
            "ONE_MINUTE",
            a,
            b,
        )
    )
    assert r2.windows == 3 and state["d"] == b  # the 3 windows left after the failure
    with pytest.raises(ValueError):
        asyncio.run(
            backfill(
                fetch,
                lambda *x: None,
                lambda *x: None,
                lambda *x: None,
                "1",
                "CDS",
                "ONE_DAY",
                a,
                b,
            )
        )


def test_parquet_export(tmp_path: Path) -> None:
    n = to_parquet([Candle(T0, D("1.5"), D(2), D(1), D("1.75"), 9)], tmp_path / "x.parquet")
    import polars as pl

    df = pl.read_parquet(tmp_path / "x.parquet")
    assert n == 1 and df["close"][0] == D("1.75")


# ------------------------------------------------------------------ recorder
def _opt(tok: str, strike: int, kind: Kind, exp: date) -> Instrument:
    return Instrument(
        token=tok,
        exchange=Exchange.NFO,
        kind=kind,
        symbol=f"N{strike}{kind.value}",
        underlying="NIFTY",
        lot_size=65,
        tick_size=D("0.05"),
        expiry=exp,
        strike=D(strike),
        settlement=Settlement.CASH,
        is_index_underlying=True,
    )


def test_recorder_window_and_rows() -> None:
    e1, e2 = date(2026, 12, 8), date(2026, 12, 15)
    opts = [
        _opt(f"{k}{s}", s, k, e)
        for e in (e1, e2)
        for s in range(25000, 26501, 100)
        for k in (Kind.CE, Kind.PE)
    ]
    assert nearest_expiries(opts, "NIFTY", date(2026, 12, 9)) == [e2]
    win = chain_window(opts, "NIFTY", e1, D(25740), strikes_each_side=2)
    assert sorted({o.strike for o in win}) == [D(s) for s in (25500, 25600, 25700, 25800, 25900)]
    ce = next(o for o in win if o.strike == D(25700) and o.kind is Kind.CE)
    now = T0 - timedelta(days=3)
    t = Tick(
        mode=SNAP,
        exchange_type=2,
        token=ce.token,
        seq=1,
        exch_ts=now,
        ltp=D("120"),
        volume=10,
        oi=5,
        bids=(Level(D("119.9"), 65),),
        asks=(Level(D("120.1"), 130),),
    )
    rows = snapshot_rows(now, win, {ce.token: t}, D(25740), date(2026, 12, 5))
    assert len(rows) == 1 and rows[0]["bid"] == D("119.9") and rows[0]["iv"] is not None
    # yesterday's last price under today's time would be false history
    assert snapshot_rows(T0, win, {ce.token: t}, D(25740), date(2026, 12, 8)) == []


def test_recorder_stops_when_the_index_feed_is_old() -> None:
    spot = tick("99926000", 0, "25740")
    assert feed_live(spot, T0 + timedelta(seconds=90))
    assert not feed_live(spot, T0 + timedelta(seconds=150)) and not feed_live(None, T0)


# ------------------------------------------------------------------ service + replay
class FakePipe:
    def __init__(self, r: FakeRedis) -> None:
        self.r = r
        self.ops: list[tuple[str, Any]] = []

    def set(self, k: str, v: str, ex: int) -> None:
        self.ops.append(("set", (k, v)))

    def xadd(self, k: str, f: dict[str, str], maxlen: int, approximate: bool) -> None:
        self.ops.append(("xadd", (k, f)))

    async def execute(self) -> None:
        for op, (k, v) in self.ops:
            if op == "set":
                self.r.kv[k] = v
            else:
                self.r.streams.setdefault(k, []).append(v)


class FakeRedis:
    def __init__(self) -> None:
        self.kv: dict[str, str] = {}
        self.streams: dict[str, list[dict[str, str]]] = {}
        self.hashes: dict[str, dict[str, Any]] = {}

    def pipeline(self, transaction: bool = False) -> FakePipe:
        return FakePipe(self)

    async def hgetall(self, name: str) -> dict[str, Any]:
        return self.hashes.get(name, {})

    async def hset(self, name: str, mapping: dict[str, Any]) -> int:
        self.hashes.setdefault(name, {}).update(mapping)
        return len(mapping)


def test_tee_and_replay_publish(tmp_path: Path) -> None:
    tee = TickTee(tmp_path)
    for i in range(130):
        tee.write(tick("2885", i, str(1000 + i % 7), i * 10))
    tee.close()
    f = tmp_path / "ticks-20261208.jsonl.gz"
    assert f.exists()
    r = FakeRedis()
    bars: list[MinuteBar] = []
    svc = MdService(redis=r, bar_sink=bars.extend)
    n = asyncio.run(svc.run_replay(replay_file(f)))
    assert n == 130 and len(r.streams[bus.TICKS]) == 130
    assert bus.tick_from_json(r.kv[bus.qkey("2885")]).seq == 129
    assert [b.ts for b in bars] == [T0, T0 + timedelta(minutes=1), T0 + timedelta(minutes=2)]
    assert len(r.streams[bus.BARS]) == 3


def test_replay_writes_status_by_time(tmp_path: Path, monkeypatch: Any) -> None:
    """At real-time speed the status must refresh every few seconds, not only every 500 ticks."""
    from retcom_market.md import service as svc_mod

    tee = TickTee(tmp_path)
    for i in range(10):
        tee.write(tick("2885", i, "1000", i * 10))
    tee.close()
    clock = iter(T0 + timedelta(seconds=6 * i) for i in range(100))

    class FakeDT(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> datetime:  # type: ignore[override]
            return next(clock)

    monkeypatch.setattr(svc_mod, "datetime", FakeDT)
    r = FakeRedis()
    svc = MdService(redis=r)
    writes: list[datetime] = []
    orig = svc.write_status

    async def spy(now: datetime) -> None:
        writes.append(now)
        await orig(now)

    monkeypatch.setattr(svc, "write_status", spy)
    asyncio.run(svc.run_replay(replay_file(tmp_path / "ticks-20261208.jsonl.gz")))
    assert len(writes) >= 10  # one per tick (6 s apart) + the final write
