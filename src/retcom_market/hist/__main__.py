"""hist CLI (15-year history store; plan docs/data/BACKFILL-15Y-PLAN.md).

Manual workflow: the work is split into 15 chunks; each run does ONE chunk and stops.

    python -m retcom_market.hist chunk [--expect N]   # run the next (or unfinished) chunk
    python -m retcom_market.hist status               # where are we
    python -m retcom_market.hist import               # inbox files + md-bulk Parquet, no API calls
    python -m retcom_market.hist maintain             # rebuild roll-ups, compress, calendar

Output never contains credentials or tokens.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging
import shutil
import signal
import sys
import time as time_
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine

from retcom_market.hist import importers, report, runner, store
from retcom_market.hist.prices import IST
from retcom_market.hist.schedule import LAST_NIGHT
from retcom_market.md.ratelimit import RedisLimiter
from retcom_market.md.settings import PROJECT_ROOT, MdSettings, get_settings
from retcom_market.md.smartapi import SmartApiClient, SmartApiError

log = logging.getLogger("retcom_market.hist")
INBOX = PROJECT_ROOT / "data" / "raw" / "inbox"
REPORTS = PROJECT_ROOT / "reports" / "backfill"


def _engine(s: MdSettings) -> Any:
    if s.database_url is None:
        raise SystemExit("DATABASE_URL is not set in stock-market/.env")
    return create_engine(s.database_url.get_secret_value(), pool_pre_ping=True)


def _redis(s: MdSettings) -> Any:
    import redis.asyncio as aioredis

    if s.redis_url is None:
        raise SystemExit("REDIS_URL is not set in stock-market/.env")
    return aioredis.from_url(
        s.redis_url.get_secret_value(), decode_responses=True, socket_timeout=10
    )


MIN_FREE_BYTES = 25 * 10**9  # stop downloading below 25 GB free (DB shares the root disk)


def disk_ok(path: str = "/") -> bool:
    return shutil.disk_usage(path).free >= MIN_FREE_BYTES


def _bulk_root(s: MdSettings) -> Path:
    return s.data_dir() / "hist"


def next_chunk(planned: int, pending: int) -> int:
    """Chunk a run works on: the unfinished one, else the next; LAST_NIGHT + 1 = daily update."""
    if pending:
        return planned
    return min(planned + 1, LAST_NIGHT + 1)


async def run_chunk(s: MdSettings, expect: int | None) -> int:
    started = datetime.now(UTC)
    engine = _engine(s)
    lock_conn = engine.connect()
    if not store.try_lock(lock_conn):
        print("another hist run holds the lock; exiting")
        return 0
    # Stop request (Ctrl-C / SIGTERM / shutdown): finish the current API call, release the job,
    # write the report, skip slow maintenance. The next run resumes the same chunk.
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    def clock() -> float:
        return float("inf") if stop.is_set() else time_.time()

    async def nap(seconds: float) -> None:
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), seconds)

    today = store.ist_today(started)
    chunk = next_chunk(store.planned_nights(engine), store.pending_count(engine))
    if expect is not None and expect != chunk:
        print(f"next chunk is {chunk}, not {expect}; nothing run")
        lock_conn.close()
        return 2
    print(f"chunk {chunk}: starting")
    notes: list[str] = [f"chunk {chunk}"]
    sync = store.sync_securities(engine, today)
    notes.append(
        f"master: {sync['seen']} securities, +{sync['added']} new, "
        f"{sync['renamed']} renamed, {sync['inactive']} inactive"
    )
    lake = store.import_lake(engine, _bulk_root(s), today)
    store.refresh_first_bars(engine)
    inbox = importers.scan_inbox(engine, INBOX, today) if INBOX.exists() else []
    exclude = store.bulk_tokens(engine)
    redis = _redis(s)
    client = SmartApiClient(s, limiter=RedisLimiter(redis))
    total = runner.RunStats()
    try:
        if store.pending_count(engine) == 0:
            store.refresh_first_bars(engine)
            if chunk <= LAST_NIGHT:
                n = store.plan_night(engine, chunk, exclude)
            else:
                n = store.plan_incremental(engine, today, LAST_NIGHT + 1, exclude)
            log.info("hist: planned chunk %d (%d jobs)", chunk, n)
        st = await runner.run(
            engine, client.candles, float("inf"), today, clock=clock, sleep=nap, disk_ok=disk_ok
        )
        total.calls, total.rows, total.done, total.failed = st.calls, st.rows, st.done, st.failed
        total.errors = st.errors
        total.stopped = (
            "signal" if stop.is_set() else "complete" if st.stopped == "empty" else st.stopped
        )
    except SmartApiError as e:  # login failure etc.
        total.stopped = f"fatal:{e.kind}"
    finally:
        with contextlib.suppress(SmartApiError):
            await client.logout()
        await client.close()
        await redis.aclose()
    # Post-run maintenance (no API calls); skipped when stopped by a signal.
    if stop.is_set():
        notes.append("stopped by shutdown/signal: maintenance skipped (runs next time)")
    else:
        lake2 = store.import_lake(engine, _bulk_root(s), today)
        lake = {k: lake.get(k, 0) + lake2.get(k, 0) for k in set(lake) | set(lake2)}
        store.refresh_first_bars(engine)
        store.refresh_calendar(engine)
        try:
            notes.append(f"compressed {store.compress_old_chunks(engine)} chunk(s)")
        except Exception as e:
            log.exception("hist maintenance failed")
            notes.append(f"maintenance failed: {type(e).__name__} (see journal)")
    finished = datetime.now(UTC)
    text_ = report.render(
        day=today,
        started=started,
        finished=finished,
        stopped=total.stopped,
        calls=total.calls,
        rows=total.rows,
        summary=store.job_summary(engine),
        errors=store.recent_errors(engine, started),
        sizes=store.table_sizes(engine),
        coverage=store.coverage(engine),
        planned=store.planned_nights(engine),
        pending=store.pending_count(engine),
        lake=lake,
        inbox=inbox,
        notes=notes,
    )
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / f"chunk{chunk:02d}_{finished.astimezone(IST):%Y-%m-%d_%H%M}.md"
    out.write_text(text_, encoding="utf-8")
    left = store.pending_count(engine)
    print(
        f"chunk {chunk}: {total.stopped.upper()} - {total.done:,} jobs done, {total.failed:,} "
        f"failed, {total.calls:,} API calls, {total.rows:,} rows, {left:,} jobs left"
    )
    print(f"report: {out}")
    lock_conn.close()
    engine.dispose()
    return 0 if not total.stopped.startswith("fatal") else 1


def status(s: MdSettings) -> int:
    engine = _engine(s)
    planned, pending = store.planned_nights(engine), store.pending_count(engine)
    print(f"next chunk: {next_chunk(planned, pending)} of {LAST_NIGHT}; pending jobs {pending:,}")
    for n, iv, st, j, c, r in store.job_summary(engine):
        print(f"chunk {n:>2} {iv:<10} {st:<8} jobs {j:>6,} calls {c:>7,} rows {r:>12,}")
    for t, b in store.table_sizes(engine):
        print(f"hist.{t}: {b / 1e9:.2f} GB")
    return 0


def do_import(s: MdSettings) -> int:
    engine = _engine(s)
    today = store.ist_today()
    print(store.sync_securities(engine, today))
    print("lake:", store.import_lake(engine, _bulk_root(s), today))
    store.refresh_first_bars(engine)
    for f, o, n in importers.scan_inbox(engine, INBOX, today) if INBOX.exists() else []:
        print(f"{f}: {o} ({n} rows)")
    return 0


def maintain(s: MdSettings) -> int:
    engine = _engine(s)
    store.refresh_calendar(engine)
    print("roll-ups rebuilt for security-years:", store.rollup_all(engine))
    print("compressed chunks:", store.compress_old_chunks(engine))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="retcom_market.hist")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ch = sub.add_parser("chunk")
    ch.add_argument("--expect", type=int, help="refuse to run unless this is the next chunk")
    sub.add_parser("status")
    sub.add_parser("import")
    sub.add_parser("maintain")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per call is too noisy
    s = get_settings()
    if a.cmd == "chunk":
        return asyncio.run(run_chunk(s, a.expect))
    if a.cmd == "status":
        return status(s)
    if a.cmd == "import":
        return do_import(s)
    return maintain(s)


if __name__ == "__main__":
    sys.exit(main())
