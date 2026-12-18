"""IST schedule → queued jobs. Each slot is queued once (dedupe key ``sched:<name>:<slot>``),
so a restart or two schedulers never double-queue. Trading days come from the advisor holiday
list; while that year is unverified the scan result carries the "calendar unverified" label."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.engine import Engine

from retcom_market.jobs import queue
from retcom_market.jobs.config import DAY_NAMES, Entry, JobsCfg, ScheduleCfg

IST = ZoneInfo("Asia/Kolkata")


def day_matches(e: Entry, d: date, is_trading: Callable[[date], bool]) -> bool:
    if e.days == "daily":
        return True
    if e.days == "weekdays":
        return d.weekday() < 5
    if e.days == "trading":
        return is_trading(d)
    return DAY_NAMES[d.weekday()] in e.days


def due(
    cfg: ScheduleCfg, since: datetime, until: datetime, is_trading: Callable[[date], bool]
) -> list[tuple[Entry, datetime]]:
    """Slots in (since, until], oldest first, as IST datetimes."""
    a, b = since.astimezone(IST), until.astimezone(IST)
    out: list[tuple[Entry, datetime]] = []
    d = a.date()
    while d <= b.date():
        for e in cfg.job:
            if not day_matches(e, d, is_trading):
                continue
            for t in e.times():
                slot = datetime.combine(d, t, IST)
                if a < slot <= b:
                    out.append((e, slot))
        d += timedelta(days=1)
    return sorted(out, key=lambda x: (x[1], x[0].name))


def tick(
    engine: Engine,
    jobs: JobsCfg,
    cfg: ScheduleCfg,
    since: datetime,
    until: datetime,
    is_trading: Callable[[date], bool],
) -> list[int]:
    ids: list[int] = []
    for e, slot in due(cfg, since, until, is_trading):
        jid = queue.enqueue(
            engine, jobs, e.kind, dict(e.payload), now=until, requested_by="scheduler",
            dedupe_key=f"sched:{e.name}:{slot.strftime('%Y-%m-%dT%H:%M')}", once=True,
        )  # fmt: skip
        if jid is not None:
            ids.append(jid)
    return ids


def default_is_trading() -> Callable[[date], bool]:
    from retcom_market.advisor.rules import default_rules

    return default_rules().is_trading_day
