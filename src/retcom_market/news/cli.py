"""CLI: ``python -m retcom_market.news <command>``. See README "News sync"."""

from __future__ import annotations

import argparse
import asyncio
import json
import signal
import sys
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from retcom_market.news import db, query
from retcom_market.news.config import (
    NewsConfig,
    SourceConfig,
    load_config,
    load_manual_calendar,
)
from retcom_market.news.http import Fetcher, FetchError, make_client
from retcom_market.news.logjson import configure_logging
from retcom_market.news.models import Category, Impact, Region
from retcom_market.news.pipeline import SourcePoller
from retcom_market.news.scheduler import Scheduler
from retcom_market.news.service import NewsService
from retcom_market.news.settings import get_settings, require_database_url
from retcom_market.news.store import SqlNewsStore
from retcom_market.news.tagging import SECTOR_KEYWORDS, SymbolIndex

IST = query.IST


def _decimal(text: str) -> Decimal:
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("not a decimal number") from exc
    if not value.is_finite():
        raise argparse.ArgumentTypeError("not a finite number")
    return value


def _aware(text: str) -> datetime:
    try:
        value = datetime.fromisoformat(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use ISO format, e.g. 2026-12-05T08:00+05:30") from exc
    return value if value.tzinfo else value.replace(tzinfo=IST)


def _event_key(text: str) -> str:
    if not text.isascii() or not text.replace("_", "").isalnum() or not 2 <= len(text) <= 40:
        raise argparse.ArgumentTypeError("event key like IN_CPI")
    return text.upper()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m retcom_market.news", description="Market news sync")
    p.add_argument("--config", type=Path, help="sources TOML (default: packaged)")
    p.add_argument("--calendar-file", type=Path, help="manual calendar TOML (default: packaged)")
    p.add_argument("--symbols", type=Path, help="symbols CSV (default: packaged seed)")
    sub = p.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="run the scheduler (08:00-17:00 IST fast, slower overnight)")
    run.add_argument("--always", action="store_true", help="24/7 at full speed, ignore the window")
    sub.add_parser("once", help="one pass over all sources + calendar, then exit")

    latest = sub.add_parser("latest", help="latest news")
    latest.add_argument("--impact", choices=[i.value for i in Impact])
    latest.add_argument("--min-impact", choices=[i.value for i in Impact])
    latest.add_argument("--region", choices=[r.value for r in Region])
    latest.add_argument("--symbol", help="e.g. INFY or NSE:INFY")
    latest.add_argument("--sector", choices=sorted(SECTOR_KEYWORDS))
    latest.add_argument("--category", choices=[c.value for c in Category])
    latest.add_argument(
        "--hours", type=int, default=24, choices=range(1, 24 * 31 + 1), metavar="1..744"
    )
    latest.add_argument(
        "--limit", type=int, default=30, choices=range(1, query.MAX_LIMIT + 1), metavar="1..500"
    )
    latest.add_argument("--with-duplicates", action="store_true")
    latest.add_argument("--json", action="store_true")

    ev = sub.add_parser("events", help="upcoming calendar events")
    ev.add_argument("--days", type=int, default=14, choices=range(1, 367), metavar="1..366")
    ev.add_argument("--min-impact", choices=[i.value for i in Impact], default="high")
    ev.add_argument("--country", choices=["IN", "US", "GLOBAL"])
    ev.add_argument("--json", action="store_true")

    dg = sub.add_parser("digest", help="news since the last Indian close (morning check)")
    dg.add_argument("--since", type=_aware, help="ISO time (IST if no offset)")
    dg.add_argument("--json", action="store_true")

    cal = sub.add_parser("calendar", help="calendar maintenance")
    cal_sub = cal.add_subparsers(dest="cal_cmd", required=True)
    cal_sub.add_parser("sync", help="load manual events + BLS ICS now")
    sv = cal_sub.add_parser("set", help="set actual/previous/consensus for an event")
    sv.add_argument("--key", type=_event_key, required=True)
    sv.add_argument("--date", type=date.fromisoformat, required=True, help="IST date, YYYY-MM-DD")
    sv.add_argument("--actual", type=_decimal)
    sv.add_argument("--previous", type=_decimal)
    sv.add_argument("--consensus", type=_decimal)

    sub.add_parser("prune", help="apply the retention policy now")
    pr = sub.add_parser("probe", help="try each disabled source once (no DB); report reachability")
    pr.add_argument("--all", action="store_true", help="probe enabled sources too")
    pr.add_argument("--json", action="store_true")
    src = sub.add_parser("sources", help="source health")
    src.add_argument("--json", action="store_true")
    return p


@contextmanager
def _session() -> Iterator[Session]:
    engine = db.make_engine(require_database_url())
    try:
        with db.make_session_factory(engine)() as s:
            yield s
    finally:
        engine.dispose()


def _build_service(
    args: argparse.Namespace, cfg: NewsConfig, fetcher: Fetcher
) -> tuple[NewsService, Any]:
    engine = db.make_engine(require_database_url())
    store = SqlNewsStore(db.make_session_factory(engine))
    store.sync_sources(cfg.sources)
    key = get_settings().bls_api_key
    svc = NewsService(
        cfg=cfg,
        fetcher=fetcher,
        store=store,
        poller=SourcePoller(fetcher, store, SymbolIndex.load(args.symbols)),
        manual_events=load_manual_calendar(args.calendar_file),
        bls_api_key=key.get_secret_value() if key else None,
    )
    return svc, engine


async def _run(args: argparse.Namespace, cfg: NewsConfig, *, once: bool) -> int:
    async with make_client(cfg.http) as client:
        fetcher = Fetcher(client, cfg.http)
        svc, engine = _build_service(args, cfg, fetcher)
        try:
            if once:
                results = await svc.run_all_once()
                print(json.dumps(results, indent=2))
                return 0 if any(v == "ok" for v in results.values()) else 1
            sched = Scheduler(svc.jobs(), cfg.schedule, always_on=args.always)
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGINT, signal.SIGTERM):
                loop.add_signal_handler(sig, sched.stop)
            await sched.run()
            return 0
        finally:
            engine.dispose()


def _fmt_time(value: datetime) -> str:
    return value.astimezone(IST).strftime("%d %b %H:%M IST")


def _print_news(records: Sequence[query.NewsRecord]) -> None:
    if not records:
        print("(no items)")
    for r in records:
        tags = ",".join(r.symbols or r.sectors[:3])
        print(f"[{r.impact.upper():6}] {_fmt_time(r.published_at)}  {r.source:<16} {r.title}")
        print(f"          {r.url}" + (f"   ({tags})" if tags else ""))


def _print_events(events: Sequence[query.EventRecord]) -> None:
    if not events:
        print("(no events)")
    for e in events:
        vals = " ".join(
            f"{n}={v}"
            for n, v in (("actual", e.actual), ("prev", e.previous), ("cons", e.consensus))
            if v is not None
        )
        flag = "" if e.status == "scheduled" else f" [{e.status}]"
        when = _fmt_time(e.scheduled_at)
        print(f"{when}  {e.impact.upper():6} {e.country:3} {e.title}{flag} {vals}".rstrip())


def _cmd_set(args: argparse.Namespace) -> int:
    start = datetime.combine(args.date, time.min, tzinfo=IST)
    if args.actual is None and args.previous is None and args.consensus is None:
        print("nothing to set: give --actual, --previous and/or --consensus", file=sys.stderr)
        return 2
    engine = db.make_engine(require_database_url())
    try:
        store = SqlNewsStore(db.make_session_factory(engine))
        with db.make_session_factory(engine)() as s:
            ids = s.scalars(
                select(db.CalendarEvent.id).where(
                    db.CalendarEvent.event_key == args.key,
                    db.CalendarEvent.scheduled_at >= start,
                    db.CalendarEvent.scheduled_at < start + timedelta(days=1),
                )
            ).all()
        if len(ids) != 1:
            print(
                f"expected one event for {args.key} on {args.date}, found {len(ids)}",
                file=sys.stderr,
            )
            return 1
        store.set_values(
            ids[0],
            actual=args.actual,
            previous=args.previous,
            consensus=args.consensus,
            released=args.actual is not None,
        )
    finally:
        engine.dispose()
    print("updated")
    return 0


async def probe_sources(
    sources: Sequence[SourceConfig], fetcher: Fetcher
) -> list[dict[str, str | bool]]:
    """One polite GET per source (honest UA, host spacing). Never retries or evades blocks."""
    results: list[dict[str, str | bool]] = []
    for src in sources:
        try:
            res = await fetcher.get(src.url)
            ok = res.not_modified or b"<rss" in res.body[:2048] or b"<feed" in res.body[:2048]
            results.append({"key": src.key, "reachable": ok, "error": "" if ok else "not_a_feed"})
        except FetchError as exc:
            results.append({"key": src.key, "reachable": False, "error": exc.kind})
    return results


async def _probe(args: argparse.Namespace, cfg: NewsConfig) -> int:
    targets = [s for s in cfg.sources if args.all or not s.enabled]
    async with make_client(cfg.http) as client:
        results = await probe_sources(targets, Fetcher(client, cfg.http))
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            print(f"{r['key']:<28} {'OK' if r['reachable'] else 'blocked'} {r['error']}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging(get_settings().log_level)
    cfg = load_config(args.config)
    if args.cmd in ("run", "once"):
        return asyncio.run(_run(args, cfg, once=args.cmd == "once"))
    if args.cmd == "calendar" and args.cal_cmd == "set":
        return _cmd_set(args)
    if args.cmd == "calendar":
        return asyncio.run(_calendar_sync(args, cfg))
    if args.cmd == "probe":
        return asyncio.run(_probe(args, cfg))
    if args.cmd == "prune":
        engine = db.make_engine(require_database_url())
        try:
            r = cfg.retention
            raw, runs = SqlNewsStore(db.make_session_factory(engine)).prune(
                datetime.now(UTC), r.raw_days, r.fetch_runs_days
            )
        finally:
            engine.dispose()
        print(f"deleted raw_items={raw} fetch_runs={runs}")
        return 0
    with _session() as s:
        return _read_command(args, s)


async def _calendar_sync(args: argparse.Namespace, cfg: NewsConfig) -> int:
    async with make_client(cfg.http) as client:
        svc, engine = _build_service(args, cfg, Fetcher(client, cfg.http))
        try:
            n = await svc.sync_calendar()
        finally:
            engine.dispose()
    print(f"calendar events upserted: {n}")
    return 0


def _read_command(args: argparse.Namespace, s: Session) -> int:
    if args.cmd == "latest":
        try:
            records = query.latest_news(
                s,
                impact=Impact(args.impact) if args.impact else None,
                min_impact=Impact(args.min_impact) if args.min_impact else None,
                region=Region(args.region) if args.region else None,
                symbol=args.symbol,
                sector=args.sector,
                category=Category(args.category) if args.category else None,
                since=datetime.now(UTC) - timedelta(hours=args.hours),
                limit=args.limit,
                include_duplicates=args.with_duplicates,
            )
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps([r.to_dict() for r in records], indent=2, ensure_ascii=False))
        else:
            _print_news(records)
        return 0
    if args.cmd == "events":
        events = query.upcoming_events(
            s, days=args.days, min_impact=Impact(args.min_impact), country=args.country
        )
        if args.json:
            print(json.dumps([e.to_dict() for e in events], indent=2))
        else:
            _print_events(events)
        return 0
    if args.cmd == "digest":
        d = query.overnight_digest(s, since=args.since)
        if args.json:
            print(json.dumps(d.to_dict(), indent=2, ensure_ascii=False))
            return 0
        print(f"News digest {_fmt_time(d.since)} → {_fmt_time(d.until)}")
        print(f"\nHIGH impact ({len(d.high)})")
        _print_news(d.high)
        print(f"\nMEDIUM impact ({len(d.medium)})")
        _print_news(d.medium)
        print(f"\nlow-impact items: {d.low_count}")
        print("\nCalendar events in this window")
        _print_events(d.released)
        print("\nNext 48 h (medium+)")
        _print_events(d.upcoming)
        return 0
    if args.cmd == "sources":
        health = query.source_health(s)
        if args.json:
            print(json.dumps([h.to_dict() for h in health], indent=2))
            return 0
        for h in health:
            ok = _fmt_time(h.last_success_at) if h.last_success_at else "never"
            state = "off" if not h.enabled else ("FAILING" if h.consecutive_failures else "ok")
            err = f" last_error={h.last_error}" if h.consecutive_failures else ""
            print(f"{h.key:<20} {state:<8} every {h.interval_s:>4}s  last ok: {ok}{err}")
        return 0
    raise AssertionError(args.cmd)
