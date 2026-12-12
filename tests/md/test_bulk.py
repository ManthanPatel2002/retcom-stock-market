"""Bulk history -> Parquet: F&O universe, year files with merge/dedup, resume, deadline."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, event, insert

from retcom_market.md import bulk
from retcom_market.md import db as mdb
from retcom_market.md.__main__ import deadline_epoch
from retcom_market.md.candles import Candle

D = Decimal
NOW = datetime(2026, 12, 7, tzinfo=UTC)


@pytest.fixture
def eng() -> Iterator[Engine]:
    e = create_engine("sqlite://")

    @event.listens_for(e, "connect")
    def _attach(conn: Any, _rec: Any) -> None:
        conn.execute("ATTACH DATABASE ':memory:' AS md")

    mdb.Instrument.__table__.create(e)  # type: ignore[attr-defined]
    rows = [
        ("2885", "NSE", "EQ", "RELIANCE-EQ", "RELIANCE", False, True),
        ("1594", "NSE", "EQ", "INFY-EQ", "INFY", False, True),
        ("500", "NSE", "EQ", "SMALLCO-EQ", "SMALLCO", False, True),  # no F&O
        ("f1", "NFO", "FUT", "RELIANCE26DECFUT", "RELIANCE", False, True),
        ("f2", "NFO", "FUT", "INFY26DECFUT", "INFY", False, True),
        ("f3", "NFO", "FUT", "NIFTY26DECFUT", "NIFTY", True, True),  # index future: excluded
        ("f4", "NFO", "FUT", "OLDCO26DECFUT", "OLDCO", False, False),  # inactive
    ]
    with e.begin() as c:
        for tok, ex, kind, sym, und, is_idx, active in rows:
            c.execute(
                insert(mdb.Instrument),
                {
                    "token": tok,
                    "exchange": ex,
                    "kind": kind,
                    "symbol": sym,
                    "underlying": und,
                    "name": und,
                    "lot_size": 1,
                    "tick_size": D("0.05"),
                    "multiplier": D(1),
                    "settlement": "none",
                    "is_index_underlying": is_idx,
                    "active": active,
                    "updated_at": NOW,
                },
            )
    yield e
    e.dispose()


def test_universe_indices_plus_fo_stocks(eng: Engine) -> None:
    jobs = bulk.universe(eng)
    names = [j.name for j in jobs]
    assert names[:6] == ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "INDIAVIX", "SENSEX"]
    assert names[6:] == ["INFY", "RELIANCE"] and jobs[-1] == bulk.Job("RELIANCE", "NSE", "2885")
    assert jobs[0].is_index and not jobs[-1].is_index
    since = datetime(2000, 1, 1, tzinfo=UTC)
    assert bulk.job_start(jobs[0], "ONE_MINUTE", since).year == 2015
    assert bulk.job_start(jobs[-1], "ONE_MINUTE", since).year == 2017
    assert bulk.job_start(jobs[-1], "ONE_DAY", since) == since


def c(ts: datetime, px: str) -> Candle:
    p = D(px)
    return Candle(ts, p, p + 1, p - 1, p, 100)


def test_sink_splits_years_merges_and_dedups(tmp_path: Path) -> None:
    sink = bulk.ParquetSink(tmp_path, "ONE_DAY")
    d1, d2 = datetime(2025, 12, 31, 18, 30, tzinfo=UTC), datetime(2026, 1, 1, 18, 30, tzinfo=UTC)
    sink("2885", "NSE", [c(d1, "100"), c(d2, "101")])
    sink("2885", "NSE", [c(d2, "102"), c(d2 + timedelta(days=1), "103")])  # d2 rewritten
    assert bulk.path_for(tmp_path, "NSE", "ONE_DAY", "2885", 2025).exists()
    df = bulk.load(tmp_path, "NSE", "ONE_DAY", "2885", date(2025, 1, 1), date(2026, 12, 31))
    assert df["close"].to_list() == [D(100), D(102), D(103)]  # sorted, last write wins
    assert df["ts"].dtype.time_zone == "UTC"  # type: ignore[attr-defined]
    part = bulk.load(tmp_path, "NSE", "ONE_DAY", "2885", date(2026, 1, 1), date(2026, 1, 1))
    assert part.height == 1
    assert (
        bulk.load(tmp_path, "NSE", "ONE_DAY", "9", date(2026, 1, 1), date(2026, 2, 1)).height == 0
    )


def test_run_resumes_and_stops_at_deadline(tmp_path: Path) -> None:
    sync: dict[tuple[str, str, str], datetime] = {}
    calls: list[str] = []
    froms: dict[str, list[datetime]] = {}

    async def fetch(ex: str, tok: str, iv: str, a: datetime, b: datetime) -> list[Candle]:
        calls.append(tok)
        froms.setdefault(tok, []).append(a)
        return [c(a, "10")]

    def sget(t: str, e: str, i: str) -> datetime | None:
        return sync.get((t, e, i))

    def sset(t: str, e: str, i: str, until: datetime, failed: bool) -> None:
        sync[(t, e, i)] = until

    jobs = [bulk.Job("A", "NSE", "1"), bulk.Job("B", "NSE", "2"), bulk.Job("C", "NSE", "3")]
    sink = bulk.ParquetSink(tmp_path, "ONE_DAY")
    start, end = datetime(2020, 1, 1, tzinfo=UTC), datetime(2026, 1, 1, tzinfo=UTC)
    ticks = iter([0.0, 0.0, 100.0])  # third job starts after the deadline
    r = asyncio.run(
        bulk.run(jobs, fetch, sink, sget, sset, "ONE_DAY", start, end, 50.0, lambda: next(ticks), 0)
    )
    assert r.done == ["A", "B"] and r.stopped_at_deadline and calls.count("1") == 2  # 2 windows
    calls.clear()
    froms.clear()
    r2 = asyncio.run(
        bulk.run(jobs, fetch, sink, sget, sset, "ONE_DAY", start, end, retry_pause_s=0)
    )
    # A and B are complete: they only re-fetch the last REFETCH_DAYS (Milestone E: a provisional
    # recent bar is replaced by the final one); C starts from the beginning (2 windows)
    assert r2.done == ["A", "B", "C"] and calls == ["1", "2", "3", "3"]
    back = timedelta(days=bulk.REFETCH_DAYS["ONE_DAY"])
    assert froms["1"] == [end - back] and froms["2"] == [end - back]
    assert froms["3"][0] == start
    assert set(sync) == {(t, "NSE", "pq:ONE_DAY") for t in ("1", "2", "3")}  # own resume key


def test_deadline_epoch_is_next_ist_time() -> None:
    now = datetime(2026, 12, 7, 15, 0, tzinfo=UTC)  # 20:30 IST
    got = datetime.fromtimestamp(deadline_epoch("08:00", now), UTC)
    assert got == datetime(2026, 12, 8, 2, 30, tzinfo=UTC)  # next day 08:00 IST
    same_day = datetime.fromtimestamp(deadline_epoch("23:00", now), UTC)
    assert same_day == datetime(2026, 12, 7, 17, 30, tzinfo=UTC)


def test_capped_response_is_split_and_refetched() -> None:
    from retcom_market.md.backfill import ROW_CAP, fetch_uncapped

    t0 = datetime(2020, 1, 1, tzinfo=UTC)
    all_bars = [c(t0 + timedelta(minutes=i), "10") for i in range(12_000)]
    calls: list[tuple[datetime, datetime]] = []

    async def fetch(ex: str, tok: str, iv: str, a: datetime, b: datetime) -> list[Candle]:
        calls.append((a, b))
        rows = [x for x in all_bars if a <= x.ts < b]
        return rows[-ROW_CAP:]  # like SmartAPI: keep the latest rows, drop the earliest

    got = asyncio.run(fetch_uncapped(fetch, "NSE", "1", "ONE_MINUTE", t0, t0 + timedelta(days=9)))
    assert len(got) == 12_000 and got[0].ts == t0 and len(calls) == 3  # whole + two halves
    assert [x.ts for x in got] == sorted(x.ts for x in got)


def test_failed_job_gets_a_second_pass(tmp_path: Path) -> None:
    from retcom_market.md.smartapi import SmartApiError

    sync: dict[tuple[str, str, str], datetime] = {}
    calls = {"n": 0}

    async def fetch(ex: str, tok: str, iv: str, a: datetime, b: datetime) -> list[Candle]:
        calls["n"] += 1
        if tok == "2" and calls["n"] == 2:
            raise SmartApiError("rate_limited")  # transient: fails once
        return [c(a, "10")]

    def sset(t: str, e: str, i: str, until: datetime, failed: bool) -> None:
        if not failed:
            sync[(t, e, i)] = until

    jobs = [bulk.Job("A", "NSE", "1"), bulk.Job("B", "NSE", "2")]
    start, end = datetime(2025, 1, 1, tzinfo=UTC), datetime(2026, 1, 1, tzinfo=UTC)
    r = asyncio.run(
        bulk.run(
            jobs,
            fetch,
            bulk.ParquetSink(tmp_path, "ONE_DAY"),
            lambda t, e, i: sync.get((t, e, i)),
            sset,
            "ONE_DAY",
            start,
            end,
            retry_pause_s=0,
        )
    )
    assert r.done == ["A", "B"] and r.failed == []


def test_a_daily_bar_still_forming_is_never_stored(tmp_path: Path) -> None:
    # the 2026-12-07 case: a 13:00 IST run got the session's bar so far
    session = datetime(2026, 12, 6, 18, 30, tzinfo=UTC)  # IST midnight of 2026-12-07
    midday = datetime(2026, 12, 7, 7, 30, tzinfo=UTC)  # 13:00 IST
    evening = datetime(2026, 12, 7, 11, 0, tzinfo=UTC)  # 16:30 IST
    assert bulk.unfinished(session, "ONE_DAY", midday)
    assert not bulk.unfinished(session, "ONE_DAY", evening)
    assert not bulk.unfinished(session - timedelta(days=1), "ONE_DAY", midday)
    sink = bulk.ParquetSink(tmp_path, "ONE_DAY", now=lambda: midday)
    sink("1", "NSE", [c(session - timedelta(days=1), "10"), c(session, "11")])
    df = bulk.load(tmp_path, "NSE", "ONE_DAY", "1", date(2026, 12, 1), date(2026, 12, 31))
    assert df.height == 1 and sink.dropped_unfinished == 1


def test_the_current_minute_is_not_stored_but_closed_minutes_are(tmp_path: Path) -> None:
    now = datetime(2026, 12, 7, 5, 0, 30, tzinfo=UTC)
    assert bulk.unfinished(datetime(2026, 12, 7, 5, 0, tzinfo=UTC), "ONE_MINUTE", now)
    assert not bulk.unfinished(datetime(2026, 12, 7, 4, 59, tzinfo=UTC), "ONE_MINUTE", now)
