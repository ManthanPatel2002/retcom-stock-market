"""md CLI.

    python -m retcom_market.md check                      # live SmartAPI check ([Verify] items)
    python -m retcom_market.md sync-master                # instrument master -> md.instruments
    python -m retcom_market.md backfill --token 2885 --exchange NSE --interval ONE_DAY --days 365
    python -m retcom_market.md serve [--record NIFTY,BANKNIFTY]
    python -m retcom_market.md replay data/md/ticks/ticks-20261208.jsonl.gz [--speed 10]

Output never contains credentials or tokens.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import re
import signal
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from retcom_market.md import store
from retcom_market.md.instruments import build_universe
from retcom_market.md.ratelimit import MemoryLimiter, RedisLimiter
from retcom_market.md.service import MdService, TickTee, replay_file
from retcom_market.md.settings import MdSettings, get_settings
from retcom_market.md.smartapi import SmartApiClient, SmartApiError
from retcom_market.md.ws import FeedClient

log = logging.getLogger("retcom_market.md")


def _engine(s: MdSettings) -> Any:
    from sqlalchemy import create_engine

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


def _client(s: MdSettings, redis: Any = None) -> SmartApiClient:
    if not s.has_angel_credentials():
        raise SystemExit("ANGEL_* credentials are not set in stock-market/.env")
    limiter = RedisLimiter(redis) if redis is not None else MemoryLimiter()
    return SmartApiClient(s, limiter=limiter)


async def cmd_check(s: MdSettings) -> int:
    """Login, profile capabilities, one daily candle, one quote with depth. Prints facts only."""
    c = _client(s)
    try:
        await c.login()
        print("login: ok")
        prof = await c.profile()
        print("exchanges enabled:", prof.get("exchanges"))
        now = datetime.now(UTC)
        candles = await c.candles("NSE", "2885", "ONE_DAY", now - timedelta(days=10), now)
        print(
            f"daily candles RELIANCE (10d): {len(candles)}; last close "
            f"{candles[-1].close if candles else '-'}"
        )
        q = await c.quotes("FULL", {"NSE": ["2885"]})
        if q:
            d = q[0].depth
            print(
                f"quote ltp {q[0].ltp} depth levels buy={len(d.buy) if d else 0} "
                f"sell={len(d.sell) if d else 0}"
            )
        print("feed token: present" if c.feed_token else "feed token: missing")
        await c.logout()
        return 0
    except SmartApiError as e:
        print("check failed:", e.kind, file=sys.stderr)
        return 1
    finally:
        await c.close()


async def cmd_sync_master(s: MdSettings) -> int:
    c = _client(s)
    try:
        rows = await c.scrip_master()
    finally:
        await c.close()
    now = datetime.now(UTC)
    load = build_universe(rows, today=now.date())
    n = store.upsert_instruments(_engine(s), load.instruments, now)
    by: dict[str, int] = {}
    for i in load.instruments:
        by[i.exchange.value] = by.get(i.exchange.value, 0) + 1
    print(f"instruments: {n} stored, {load.rejected} rejected, {load.skipped} skipped; {by}")
    return 0


async def cmd_backfill(s: MdSettings, a: argparse.Namespace) -> int:
    from retcom_market.md.backfill import backfill, to_parquet

    eng = _engine(s)
    c = _client(s)
    end = datetime.now(UTC)
    start = end - timedelta(days=a.days)
    daily = a.interval == "ONE_DAY"
    all_candles: list[Any] = []

    def save(tok: str, ex: str, cs: list[Any]) -> None:
        store.upsert_hist_candles(eng, tok, ex, cs, daily)
        all_candles.extend(cs)

    try:
        r = await backfill(
            c.candles,
            save,
            lambda t, e, i: store.get_sync(eng, t, e, i),
            lambda t, e, i, u, f: store.set_sync(eng, t, e, i, u, datetime.now(UTC), f),
            a.token,
            a.exchange,
            a.interval,
            start,
            end,
        )
    finally:
        await c.close()
    if a.parquet and all_candles:
        p = s.data_dir() / "hist" / a.exchange / a.interval / f"{a.token}.parquet"
        to_parquet(all_candles, p)
    print(f"backfill: {r.candles} candles in {r.windows} windows, failures {r.failures}")
    return 0 if r.failures == 0 else 2


def deadline_epoch(stop_at: str, now: datetime) -> float:
    """Next occurrence of ``HH:MM`` IST after ``now`` as epoch seconds."""
    from zoneinfo import ZoneInfo

    ist = ZoneInfo("Asia/Kolkata")
    hh, mm = (int(x) for x in stop_at.split(":"))
    local = now.astimezone(ist)
    stop = local.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if stop <= local:
        stop += timedelta(days=1)
    return stop.timestamp()


async def cmd_bulk(s: MdSettings, a: argparse.Namespace) -> int:
    """Resumable bulk history -> Parquet for the whole research universe (indices + F&O stocks)."""
    from retcom_market.md import bulk

    eng = _engine(s)
    # Shared Redis budget: the history backfill (retcom_market.hist) and the live service call the
    # same Angel account, and Angel's limits are per client code (ratelimit.py docstring).
    redis = _redis(s)
    c = _client(s, redis)
    now = datetime.now(UTC)
    start = datetime.fromisoformat(a.since).replace(tzinfo=UTC)
    jobs = bulk.universe(eng)
    if a.limit:
        jobs = jobs[: a.limit]
    sink = bulk.ParquetSink(s.data_dir() / "hist", a.interval)
    try:
        await c.login()
        r = await bulk.run(
            jobs,
            c.candles,
            sink,
            lambda t, e, i: store.get_sync(eng, t, e, i),
            lambda t, e, i, u, f: store.set_sync(eng, t, e, i, u, datetime.now(UTC), f),
            a.interval,
            start,
            now,
            deadline=deadline_epoch(a.stop_at, now) if a.stop_at else None,
        )
    finally:
        await c.close()
        await redis.aclose()
    print(
        f"bulk {a.interval}: {len(r.done)}/{len(jobs)} done, {len(r.failed)} failed, "
        f"{r.candles} candles, stopped_at_deadline={r.stopped_at_deadline}"
    )
    if r.failed:
        print("failed (retried next run):", ",".join(r.failed[:30]))
    return 0


async def cmd_serve(s: MdSettings, a: argparse.Namespace) -> int:
    redis = _redis(s)
    eng = _engine(s)
    c = _client(s, redis)
    await c.login()
    from sqlalchemy import select

    from retcom_market.md import db

    with eng.connect() as conn:
        ex_of = {
            r.token: r.exchange
            for r in conn.execute(
                select(db.Instrument.token, db.Instrument.exchange).where(db.Instrument.active)
            )
        }
    svc = MdService(
        redis=redis,
        bar_sink=lambda bars: store.upsert_live_bars(eng, ex_of, bars),
        tee=TickTee(s.data_dir() / "ticks"),
    )
    key = s.angel_api_key
    code = s.angel_client_code
    if key is None or code is None:
        raise SystemExit("ANGEL_* credentials are not set")

    def headers() -> dict[str, str]:
        return {
            "Authorization": c.jwt or "",
            "x-api-key": key.get_secret_value(),
            "x-client-code": code.get_secret_value(),
            "x-feed-token": c.feed_token or "",
        }

    svc.feeds = [FeedClient(s.angel_ws_url, headers, svc.on_tick, svc.on_gap) for _ in range(3)]
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    tasks = [asyncio.create_task(f.run()) for f in svc.feeds]
    tasks.append(asyncio.create_task(svc.control_loop(stop)))
    if a.record:
        from retcom_market.md.recorder_task import recorder_loop

        tasks.append(asyncio.create_task(recorder_loop(svc, eng, redis, a.record.split(","), stop)))
    if a.holdings:
        from retcom_market.md.holdings import holdings_loop

        tasks.append(asyncio.create_task(holdings_loop(c, redis, stop)))
    print("md-service running (Ctrl+C to stop)")
    await stop.wait()
    for f in svc.feeds:
        f.stop()
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    if svc.tee:
        svc.tee.close()
    await c.logout()
    await c.close()
    await redis.aclose()
    return 0


async def cmd_replay(s: MdSettings, a: argparse.Namespace) -> int:
    redis = _redis(s)
    svc = MdService(redis=redis)
    n = await svc.run_replay(replay_file(Path(a.file), a.speed))
    await redis.aclose()
    print(f"replayed {n} ticks")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="retcom_market.md")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("sync-master")
    b = sub.add_parser("backfill")
    b.add_argument("--token", required=True)
    b.add_argument("--exchange", required=True, choices=["NSE", "NFO", "BSE", "BFO", "MCX"])
    b.add_argument("--interval", default="ONE_DAY")
    b.add_argument("--days", type=int, default=365)
    b.add_argument("--parquet", action="store_true")
    bk = sub.add_parser("bulk")
    bk.add_argument(
        "--interval", default="ONE_DAY", choices=["ONE_DAY", "ONE_MINUTE", "FIVE_MINUTE"]
    )
    bk.add_argument("--since", default="2000-01-01", help="UTC date; resumes from sync state")
    bk.add_argument("--stop-at", default="", help="IST HH:MM: start no new symbol after this")
    bk.add_argument("--limit", type=int, default=0, help="first N jobs only (testing)")
    sv = sub.add_parser("serve")
    sv.add_argument("--record", default="", help="underlyings for the F&O recorder")
    sv.add_argument("--holdings", action="store_true", help="poll read-only demat holdings")
    r = sub.add_parser("replay")
    r.add_argument("file")
    r.add_argument("--speed", type=float, default=0.0)
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if a.cmd == "backfill" and not a.token.isdigit():
        p.error("token must be numeric")
    s = get_settings()
    if a.cmd == "check":
        return asyncio.run(cmd_check(s))
    if a.cmd == "sync-master":
        return asyncio.run(cmd_sync_master(s))
    if a.cmd == "backfill":
        return asyncio.run(cmd_backfill(s, a))
    if a.cmd == "bulk":
        if a.stop_at and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", a.stop_at):
            p.error("--stop-at must be HH:MM")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.since):
            p.error("--since must be YYYY-MM-DD")
        return asyncio.run(cmd_bulk(s, a))
    if a.cmd == "serve":
        return asyncio.run(cmd_serve(s, a))
    return asyncio.run(cmd_replay(s, a))


if __name__ == "__main__":
    raise SystemExit(main())
