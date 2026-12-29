"""Bulk history download to Parquet for research/backtests (strategies/PLAN-5-STYLES.md P2).

Universe: the main indices + India VIX + every stock that has F&O contracts today (from the
instrument master). [Survivorship] today's F&O list is used for the whole history, so results on it
carry a "survivorship-biased" label until point-in-time membership is loaded (DATA-AUDIT §4).

Storage: ``<root>/<exchange>/<interval>/<token>/<year>.parquet`` (UTC ``ts``, Decimal OHLC). Writes
merge with what is already there (de-duplicated by ``ts``), so re-runs are safe. Resume state is
the existing ``md.sync_state`` table (one row per token/exchange/interval), so a run that stops at
its deadline continues where it left off next night. Probed depth (2026-12-07): daily from 2005,
1-minute from ~2017.
"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from datetime import time as dtime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

import polars as pl
from sqlalchemy import select
from sqlalchemy.engine import Engine

from retcom_market.md import db
from retcom_market.md.backfill import Fetch, backfill

if TYPE_CHECKING:
    from retcom_market.md.registry import Registry

INDEX_JOBS: tuple[tuple[str, str, str], ...] = (
    ("NIFTY", "NSE", "99926000"),
    ("BANKNIFTY", "NSE", "99926009"),
    ("FINNIFTY", "NSE", "99926037"),
    ("MIDCPNIFTY", "NSE", "99926074"),
    ("INDIAVIX", "NSE", "99926017"),
    ("SENSEX", "BSE", "99919000"),
)
IST_TZ = ZoneInfo("Asia/Kolkata")
SCHEMA: dict[str, pl.DataType] = {
    "ts": pl.Datetime("us", "UTC"),
    "open": pl.Decimal(18, 6),
    "high": pl.Decimal(18, 6),
    "low": pl.Decimal(18, 6),
    "close": pl.Decimal(18, 6),
    "volume": pl.Int64(),
}


@dataclass(frozen=True, order=True)
class Job:
    name: str
    exchange: str
    token: str
    is_index: bool = False


# First intraday data seen per kind (docs/data/HISTORICAL-DATA-REPORT.md, probed 2026-12-07):
# 1m from Jan 2015 for indices, Jan 2017 for stocks. Earlier windows would only return empty.
INTRADAY_START = {True: datetime(2015, 1, 1, tzinfo=UTC), False: datetime(2017, 1, 1, tzinfo=UTC)}


def job_start(job: Job, interval: str, since: datetime) -> datetime:
    if interval == "ONE_DAY":
        return since
    return max(since, INTRADAY_START[job.is_index])


@dataclass
class BulkResult:
    done: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    candles: int = 0
    stopped_at_deadline: bool = False


def fo_stock_jobs(engine: Engine) -> list[Job]:
    """NSE cash tokens of every stock with an active NFO future (index futures excluded)."""
    i = db.Instrument
    with engine.connect() as c:
        unders = set(
            c.execute(
                select(i.underlying).where(
                    i.active, i.exchange == "NFO", i.kind == "FUT", i.is_index_underlying.is_(False)
                )
            ).scalars()
        )
        rows = c.execute(
            select(i.symbol, i.token).where(
                i.active,
                i.exchange == "NSE",
                i.kind == "EQ",
                i.symbol.in_({f"{u}-EQ" for u in unders}),
            )
        ).all()
    return sorted(Job(str(sym).removesuffix("-EQ"), "NSE", str(tok)) for sym, tok in rows)


def universe_indices() -> list[Job]:
    """The index jobs alone (no database needed)."""
    return [Job(n, ex, tok, is_index=True) for n, ex, tok in INDEX_JOBS]


def universe(engine: Engine) -> list[Job]:
    return universe_indices() + fo_stock_jobs(engine)


# A daily bar is final only after the session: before this IST time the vendor returns the
# session's bar so far (seen on 2026-12-07: a 13:00 IST run stored part-day bars that later runs
# never replaced, because they resume after the last fetch). Milestone E.
DAILY_FINAL_IST = dtime(16, 0)
# Each daily run re-fetches this many days before its resume point, so a provisional or revised
# recent bar is replaced by the vendor's final one (the registry keeps and logs the old file).
REFETCH_DAYS: dict[str, int] = {"ONE_DAY": 5}


def unfinished(ts: datetime, interval: str, now: datetime) -> bool:
    """True for a bar that is still forming at ``now``: today's daily bar before
    ``DAILY_FINAL_IST``, or the current (or a future) minute."""
    if interval == "ONE_DAY":
        n = now.astimezone(IST_TZ)
        day = ts.astimezone(IST_TZ).date()  # daily bars are stamped at IST midnight
        return day > n.date() or (day == n.date() and n.time() < DAILY_FINAL_IST)
    step = {"ONE_MINUTE": 60, "FIVE_MINUTE": 300}.get(interval, 60)
    return ts.astimezone(UTC) + timedelta(seconds=step) > now.astimezone(UTC)


def path_for(root: Path, exchange: str, interval: str, token: str, year: int) -> Path:
    return root / exchange / interval / token / f"{year}.parquet"


class ParquetSink:
    """Writes downloaded candles into the year files. With a ``registry`` (md/registry.py) every
    rewrite is logged and a file whose existing bars change is preserved before it is replaced;
    a download identical to what is stored is not written at all."""

    def __init__(
        self,
        root: Path,
        interval: str,
        registry: Registry | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.root, self.interval, self.registry, self.now = root, interval, registry, now
        self.dropped_unfinished = 0  # bars still forming at write time: never stored

    def _check_scale(self, token: str, exchange: str, old: pl.DataFrame, new: pl.DataFrame) -> None:
        """A split or bonus: queue a full download (md/adjust.py), or the file keeps two scales."""
        from retcom_market.md import adjust

        if (f := adjust.rescaled(old, new)) is not None:
            adjust.flag_daily(self.root, exchange, token, f"broker rescaled prices by {f:.4f}")

    def __call__(self, token: str, exchange: str, candles: Sequence[Any]) -> None:
        by_year: dict[int, list[Any]] = defaultdict(list)
        at = self.now()
        for c in candles:
            if unfinished(c.ts, self.interval, at):
                self.dropped_unfinished += 1
                continue
            by_year[c.ts.astimezone(UTC).year].append(c)
        for year, cs in by_year.items():
            p = path_for(self.root, exchange, self.interval, token, year)
            new = pl.DataFrame(
                {
                    "ts": [c.ts.astimezone(UTC) for c in cs],
                    "open": [c.open for c in cs],
                    "high": [c.high for c in cs],
                    "low": [c.low for c in cs],
                    "close": [c.close for c in cs],
                    "volume": [int(c.volume) for c in cs],
                },
                schema=SCHEMA,
            )
            merged = new
            old = pl.read_parquet(p) if p.exists() else None
            if old is not None:
                merged = pl.concat([old, new])
            merged = merged.unique(subset="ts", keep="last").sort("ts")
            if old is not None:
                if old.equals(merged):
                    continue  # nothing new: keep the file (and its hash) as it is
                if self.interval == "ONE_DAY":
                    self._check_scale(token, exchange, old, new)
                if self.registry is not None:
                    self.registry.record_rewrite(
                        p, old, merged, writer=f"md.bulk:{self.interval}", now=datetime.now(UTC)
                    )
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            merged.write_parquet(tmp)
            tmp.replace(p)


def load(
    root: Path, exchange: str, interval: str, token: str, start: date, end: date
) -> pl.DataFrame:
    """Bars in [start, end] (UTC dates) from the year files; empty frame if none."""
    files = [
        path_for(root, exchange, interval, token, y)
        for y in range(start.year, end.year + 1)
        if path_for(root, exchange, interval, token, y).exists()
    ]
    if not files:
        return pl.DataFrame(schema=SCHEMA)
    df = pl.concat([pl.read_parquet(f) for f in files])
    lo = datetime(start.year, start.month, start.day, tzinfo=UTC)
    hi = datetime(end.year, end.month, end.day, 23, 59, 59, tzinfo=UTC)
    return df.filter((pl.col("ts") >= lo) & (pl.col("ts") <= hi)).sort("ts")


SyncGet = Callable[[str, str, str], datetime | None]


def sync_key(interval: str) -> str:
    """Resume-state key for Parquet bulk runs, separate from the Postgres ``backfill`` command's
    rows, so a short test or manual backfill never makes the bulk run skip older history."""
    return f"pq:{interval}"


SyncSet = Callable[[str, str, str, datetime, bool], None]


RETRY_PAUSE_S = 30.0


async def run(
    jobs: Iterable[Job],
    fetch: Fetch,
    sink: ParquetSink,
    sync_get: SyncGet,
    sync_set: SyncSet,
    interval: str,
    start: datetime,
    end: datetime,
    deadline: float | None = None,
    clock: Callable[[], float] = time.time,
    retry_pause_s: float = RETRY_PAUSE_S,
    refetch_days: int | None = None,
) -> BulkResult:
    """Download each job in turn; once ``deadline`` (epoch s) passes, start no new job. Jobs that
    failed (usually transient rate limits) get one more pass at the end; each resumes where it
    stopped, so nothing already saved is fetched twice."""
    out = BulkResult()
    todo = list(jobs)
    back = timedelta(days=REFETCH_DAYS.get(interval, 0) if refetch_days is None else refetch_days)

    def refetch(token: str, exchange: str, key: str) -> datetime | None:
        done = sync_get(token, exchange, key)
        return None if done is None else done - back

    for attempt in (1, 2):
        failed: list[Job] = []
        if attempt == 2 and todo and retry_pause_s:
            await asyncio.sleep(retry_pause_s)
        for j in todo:
            if deadline is not None and clock() >= deadline:
                out.stopped_at_deadline = True
                break
            r = await backfill(
                fetch,
                sink,
                refetch,
                sync_set,
                j.token,
                j.exchange,
                interval,
                job_start(j, interval, start),
                end,
                sync_interval=sync_key(interval),
            )
            out.candles += r.candles
            if r.failures:
                failed.append(j)
            else:
                out.done.append(j.name)
        todo = failed
        if not todo or out.stopped_at_deadline:
            break
    out.failed = [j.name for j in todo]
    return out
