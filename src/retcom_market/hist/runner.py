"""Nightly job runner: takes pending jobs in plan order, downloads them through SmartAPI (shared
Redis rate limit), stores bars and stops at the deadline. Resumable: a stopped or failed job is
simply pending again next run (writes are idempotent upserts)."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.engine import Engine

from retcom_market.hist import store
from retcom_market.hist.prices import (
    MINUTE_WINDOW_DAYS,
    BarRow,
    daily_windows,
    listed_inside,
    minute_windows,
    quality_flags,
    to_rows,
)
from retcom_market.md.backfill import fetch_uncapped
from retcom_market.md.candles import Candle
from retcom_market.md.smartapi import SmartApiError

log = logging.getLogger(__name__)

Fetch = Callable[[str, str, str, datetime, datetime], Awaitable[list[Candle]]]

FATAL = {"auth", "missing_credentials"}
RATE_PAUSE_S = 45.0  # Angel minute window resets in 60 s; the client already backed off ~30 s
STREAK_PAUSE_S = 300.0
STREAK_PAUSE_AT = 10
STREAK_ABORT_AT = 30


@dataclass
class RunStats:
    jobs: int = 0
    done: int = 0
    failed: int = 0
    calls: int = 0
    rows: int = 0
    stopped: str = ""  # deadline | empty | fatal:<kind> | streak
    errors: dict[str, int] = field(default_factory=dict)


class Counter:
    """Wraps fetch to count API calls for the current job."""

    def __init__(self, fetch: Fetch) -> None:
        self._fetch = fetch
        self.calls = 0

    async def __call__(
        self, ex: str, token: str, interval: str, a: datetime, b: datetime
    ) -> list[Candle]:
        self.calls += 1
        return await self._fetch(ex, token, interval, a, b)


async def download_daily(fetch: Fetch, sec: store.Sec, today: date) -> list[BarRow]:
    """Full daily history, newest window first. Stops once the listing window is reached (first
    bar well after the window start) or a window is empty after data was found. Empty windows
    before any data (delisted securities) keep walking back."""
    out: list[BarRow] = []
    for a, b in daily_windows(today):
        got, _ = to_rows(await fetch(sec.exchange, sec.token, "ONE_DAY", a, b))
        if not got:
            if out:
                break
            continue
        out = got + out
        if listed_inside(a, got):
            break
    return out


async def run(
    engine: Engine,
    fetch: Fetch,
    deadline: float,
    today: date,
    *,
    clock: Callable[[], float] = time.time,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    disk_ok: Callable[[], bool] = lambda: True,
) -> RunStats:
    st = RunStats()
    streak = 0
    while True:
        if clock() >= deadline:
            st.stopped = "deadline"
            return st
        if st.jobs % 25 == 0 and not disk_ok():
            st.stopped = "disk"
            return st
        job = store.next_job(engine)
        if job is None:
            st.stopped = "empty"
            return st
        st.jobs += 1
        with engine.connect() as c:
            sec = store.get_security(c, job.security_id)
        counter = Counter(fetch)
        try:
            if job.period.startswith(store.INC_PREFIX):
                n, rounded, flags_total = await _incremental(engine, counter, sec, job, today)
                fl = None
            elif job.interval == "ONE_DAY":
                rows = await download_daily(counter, sec, today)
                n = store.upsert_bars(engine, sec.security_id, rows, True, today)
                rounded = 0
                fl = quality_flags(rows, intraday=False)
            else:
                n = rounded = 0
                flags_total = 0
                for a, b in minute_windows(int(job.period), sec.kind, today, sec.first_bar_1d):
                    if clock() >= deadline:
                        raise _Deadline
                    got = await fetch_uncapped(counter, sec.exchange, sec.token, "ONE_MINUTE", a, b)
                    rows, r = to_rows(got)
                    rounded += r
                    flags_total += quality_flags(rows, intraday=True).total
                    n += store.upsert_bars(engine, sec.security_id, rows, False, today)
                if n:
                    y = int(job.period)
                    store.rollup(
                        engine,
                        sec.security_id,
                        datetime(y, 1, 1, tzinfo=UTC),
                        datetime(y + 1, 1, 1, tzinfo=UTC),
                    )
                fl = None
            flags = fl.total if fl is not None else flags_total
            store.finish_job(
                engine,
                job.id,
                "done" if n else "nodata",
                calls=counter.calls,
                rows=n,
                rounded=rounded,
                flags=flags,
            )
            st.done += 1
            st.rows += n
            streak = 0
        except _Deadline:
            store.release_job(engine, job.id)
            st.stopped = "deadline"
            st.calls += counter.calls
            return st
        except SmartApiError as e:
            st.errors[e.kind] = st.errors.get(e.kind, 0) + 1
            if e.kind in FATAL:
                store.release_job(engine, job.id)
                st.stopped = f"fatal:{e.kind}"
                st.calls += counter.calls
                return st
            if e.kind == "rate_limited":
                store.release_job(engine, job.id)
                log.warning("rate limited; pausing %.0fs", RATE_PAUSE_S)
                await sleep(RATE_PAUSE_S)
            else:
                store.fail_job(engine, job, e.kind, counter.calls)
                st.failed += 1
            streak += 1
            if streak >= STREAK_ABORT_AT:
                st.stopped = "streak"
                st.calls += counter.calls
                return st
            if streak % STREAK_PAUSE_AT == 0:
                await sleep(STREAK_PAUSE_S)
        st.calls += counter.calls
        if st.jobs % 50 == 0:
            log.info("hist: %d jobs, %d calls, %d rows", st.jobs, st.calls, st.rows)


class _Deadline(Exception):
    pass


ADJUST_TOLERANCE = Decimal("0.005")  # stored vs fresh close differs > 0.5% -> source re-adjusted


async def _incremental(
    engine: Engine, fetch: Fetch, sec: store.Sec, job: store.JobRow, today: date
) -> tuple[int, int, int]:
    """Daily top-up. ONE_DAY: last 30 days in one call; if older stored closes no longer match,
    the source re-adjusted for a corporate action -> re-queue the full history. ONE_MINUTE: from
    the last stored bar (max 28 days back) to now."""
    now = datetime.now(UTC)
    if job.interval == "ONE_DAY":
        a = now - timedelta(days=30)
        rows, rounded = to_rows(await fetch(sec.exchange, sec.token, "ONE_DAY", a, now))
        old = store.closes_since(engine, sec.security_id, a)
        changed = [
            r
            for r in rows[:-1]
            if r.ts in old
            and old[r.ts]
            and abs(Decimal(r.close_p - old[r.ts]) / old[r.ts]) > ADJUST_TOLERANCE
        ]
        if changed:
            log.info("hist: %s re-adjusted by source; re-queueing history", sec.symbol)
            store.reset_history(engine, sec.security_id, job.night)
        n = store.upsert_bars(engine, sec.security_id, rows, True, today)
        return n, rounded, quality_flags(rows, intraday=False).total
    last = store.last_minute_ts(engine, sec.security_id)
    a = max(last or now - timedelta(days=5), now - timedelta(days=MINUTE_WINDOW_DAYS))
    got = await fetch_uncapped(fetch, sec.exchange, sec.token, "ONE_MINUTE", a, now)
    rows, rounded = to_rows(got)
    n = store.upsert_bars(engine, sec.security_id, rows, False, today)
    if rows:
        store.rollup(engine, sec.security_id, rows[0].ts, rows[-1].ts + timedelta(minutes=1))
    return n, rounded, quality_flags(rows, intraday=True).total
