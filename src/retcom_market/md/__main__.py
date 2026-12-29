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
import json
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
from retcom_market.safety import require_paper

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


async def cmd_repair(s: MdSettings, a: argparse.Namespace) -> int:
    """Full download for shares whose stored history mixes prices from before and after a split."""
    import json

    from retcom_market.md import adjust, bulk
    from retcom_market.md.registry import Registry

    root, now = s.data_dir() / "hist", datetime.now(UTC)
    jobs = bulk.universe(_engine(s))
    if a.check:
        led = adjust.find(root, jobs, now, a.scan_minutes)
        print(led.model_dump_json(indent=1))
        return 0
    redis = _redis(s)
    c = _client(s, redis)
    reg = Registry(root)
    try:
        await c.login()
        r = await adjust.repair(
            jobs,
            c.candles,
            root,
            bulk.ParquetSink(root, "ONE_DAY", registry=reg),
            bulk.ParquetSink(root, "ONE_MINUTE", registry=reg),
            now,
            scan_minutes=a.scan_minutes,
            deadline=deadline_epoch(a.stop_at, now) if a.stop_at else None,
        )
    finally:
        await c.close()
        await redis.aclose()
    print(json.dumps(r.as_dict()))
    return 0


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
    from retcom_market.md.registry import Registry

    root = s.data_dir() / "hist"
    sink = bulk.ParquetSink(root, a.interval, registry=Registry(root))  # versions on rewrite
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
            refetch_days=a.refetch_days,
        )
    finally:
        await c.close()
        await redis.aclose()
    print(
        f"bulk {a.interval}: {len(r.done)}/{len(jobs)} done, {len(r.failed)} failed, "
        f"{r.candles} candles, stopped_at_deadline={r.stopped_at_deadline}, "
        f"unfinished_bars_skipped={sink.dropped_unfinished}"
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


def cmd_dataset(a: argparse.Namespace) -> int:
    """Dataset registry (md/registry.py): snapshots, verification, checkouts, derived datasets,
    change log. Local files only: no broker, no database, no network."""
    from retcom_market.md.registry import Registry, RegistryError, drop_bad_bars, now_utc

    store = Path(a.root) if a.root else MdSettings().data_dir() / "hist"
    reg = Registry(store, Path(a.registry) if a.registry else None)
    try:
        if a.action == "snapshot":
            m = reg.snapshot(
                now=now_utc(),
                note=a.note,
                intervals=a.interval or None,
                tokens=set(a.token) if a.token else None,
            )
            out: Any = {k: m[k] for k in ("id", "created_at", "note", "summary", "scope")}
        elif a.action == "verify":
            out = reg.verify(a.ref)
        elif a.action == "list":
            out = [
                {k: m[k] for k in ("id", "created_at", "note", "summary")} for m in reg.snapshots()
            ]
        elif a.action == "log":
            out = reg.changes()[-a.limit :]
        elif a.action == "checkout":
            out = reg.checkout(a.ref, Path(a.dest))
        else:
            d = reg.derive(a.ref, "validated-bars", "v1", drop_bad_bars, now=now_utc())
            out = {k: d[k] for k in ("id", "parents", "transform", "created_at")}
            out["files_with_drops"] = len(d["notes"])
    except RegistryError as e:
        print(f"dataset {a.action}: {e}")
        return 2
    print(json.dumps(out, indent=1))
    return 0 if a.action != "verify" or out["recoverable"] else 1


def cmd_adjustment(a: argparse.Namespace) -> int:
    """Read-only adjustment report (md/adjustment.py): status per series from corporate-action
    files you downloaded by hand, plus a vintage check against the advisor bar cache."""
    from retcom_market.hist.importers import corp_action_rows
    from retcom_market.md import adjustment

    store = Path(a.root) if a.root else MdSettings().data_dir() / "hist"
    cache = (
        Path(a.cache) if a.cache else MdSettings().data_dir().parent / "advisor/cache/universe.json"
    )
    acts = [
        x for f in a.actions or [] for x in adjustment.actions_from_rows(corp_action_rows(Path(f)))
    ]
    rep = adjustment.report(store, now=datetime.now(UTC), cache=cache, actions=acts)
    if a.out:
        Path(a.out).write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(
        json.dumps({k: rep[k] for k in ("report_version", "cache", "actions", "summary")}, indent=1)
    )
    return 0


def cmd_options(a: argparse.Namespace) -> int:
    from retcom_market.md import fobhav, optioncheck, optionhist

    root = MdSettings().data_dir()
    if a.options_cmd == "fetch":
        out = optionhist.fetch(root)
    elif a.options_cmd == "check":
        out = optioncheck.check(root)
    else:
        out = fobhav.import_folder(root, sorted(Path(a.folder).expanduser().glob("*.zip")))
    print(json.dumps(out, indent=1))
    return 1 if out.get("failed") else 0


def main(argv: Sequence[str] | None = None) -> int:
    require_paper()  # TRADING_MODE=paper or refuse to start (retcom_market/safety.py)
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
    bk.add_argument(
        "--refetch-days",
        type=int,
        default=None,
        help="re-download this many days before the resume point (default: 5 daily, 0 minute); "
        "replaced bars are kept and logged by the dataset registry",
    )
    rp = sub.add_parser("repair", help="re-download shares whose stored prices mix two scales")
    rp.add_argument("--stop-at", default="", help="IST HH:MM: start no new symbol after this")
    rp.add_argument("--scan-minutes", action="store_true", help="also check every 1-minute file")
    rp.add_argument("--check", action="store_true", help="only list what needs a repair")
    sv = sub.add_parser("serve")
    sv.add_argument("--record", default="", help="underlyings for the F&O recorder")
    sv.add_argument("--holdings", action="store_true", help="poll read-only demat holdings")
    r = sub.add_parser("replay")
    r.add_argument("file")
    r.add_argument("--speed", type=float, default=0.0)
    ds = sub.add_parser("dataset", help="dataset registry: snapshot / verify / list / log ...")
    ds.add_argument("--root", default="", help="bar store (default: md data dir hist/)")
    ds.add_argument("--registry", default="", help="registry dir (default: <store>_registry)")
    dsa = ds.add_subparsers(dest="action", required=True)
    sn = dsa.add_parser("snapshot")
    sn.add_argument("--interval", action="append", choices=["ONE_DAY", "ONE_MINUTE"])
    sn.add_argument("--token", action="append", help="numeric token (repeatable)")
    sn.add_argument("--note", default="")
    dsa.add_parser("verify").add_argument("ref")
    dsa.add_parser("list")
    lg = dsa.add_parser("log")
    lg.add_argument("--limit", type=int, default=50)
    co = dsa.add_parser("checkout")
    co.add_argument("ref")
    co.add_argument("dest")
    dsa.add_parser("derive-validated").add_argument("ref")
    from retcom_market.gateway import cli as gw_cli

    gw_cli.add_parsers(sub)
    op = sub.add_parser("options", help="history of expired index options: fetch / check / import")
    ops = op.add_subparsers(dest="options_cmd", required=True)
    ops.add_parser("fetch", help="download what is missing (personal, non-commercial use)")
    ops.add_parser("check", help="clean new files and compare them with our index prices")
    im = ops.add_parser("import-nse", help="read NSE daily F&O zips you downloaded by hand")
    im.add_argument("folder")
    aj = sub.add_parser("adjustment", help="read-only price adjustment / vintage report")
    aj.add_argument("--root", default="")
    aj.add_argument("--cache", default="", help="advisor bar cache (universe.json)")
    aj.add_argument("--actions", action="append", help="NSE corporate actions CSV (repeatable)")
    aj.add_argument("--out", default="")
    a = p.parse_args(argv)
    if a.cmd == "options":
        return cmd_options(a)
    if a.cmd == "adjustment":
        return cmd_adjustment(a)
    if a.cmd in ("providers", "coverage"):
        return gw_cli.run(get_settings(), a)
    if a.cmd == "dataset":
        if any(not t.isdigit() for t in getattr(a, "token", None) or []):
            p.error("token must be numeric")
        return cmd_dataset(a)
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
        if a.refetch_days is not None and not 0 <= a.refetch_days <= 400:
            p.error("--refetch-days must be 0..400")
        return asyncio.run(cmd_bulk(s, a))
    if a.cmd == "repair":
        if a.stop_at and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", a.stop_at):
            p.error("--stop-at must be HH:MM")
        return asyncio.run(cmd_repair(s, a))
    if a.cmd == "serve":
        return asyncio.run(cmd_serve(s, a))
    return asyncio.run(cmd_replay(s, a))


if __name__ == "__main__":
    raise SystemExit(main())
