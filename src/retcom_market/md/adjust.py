"""Keep stored prices on one scale after a split or bonus.

The broker rewrites a share's whole history when it splits, but the nightly download only asks for
the last few days. The stored file then holds old prices on the old scale and new ones on the new
scale, and every average over it is wrong (seen live 2026-12-29: BOSCHLTD, TECHM).

Two signs are used:

- ``rescaled``: re-downloaded bars differ from the stored ones by one common factor (any ratio,
  also a small bonus). ``ParquetSink`` sees this the night it happens.
- ``scale_breaks``: a day that opens and closes far away from the day before (old files).

``repair`` then downloads that share's full daily history again, and its 1-minute history when that
is on another scale than the daily prices. The registry keeps every replaced file. A break that is
still there after a full download is a real move: it is remembered and not downloaded again.

Knowledge: 23-financial-data/data-engineering.md (corporate-action adjustment).
"""

from __future__ import annotations

import os
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl
from pydantic import BaseModel, ConfigDict, Field

from retcom_market.md import bulk
from retcom_market.md.backfill import Fetch, backfill

LEDGER = ".adjust.json"
JUMP_DOWN, JUMP_UP = 0.6, 1.7  # same limits as specialists.inputs.unadjusted_jump
RESCALE_MIN = 0.02  # a revision smaller than this is a correction, not a new scale
RESCALE_SPREAD = 0.01  # every overlapping bar must move by the same factor
MINUTE_TOLERANCE = 0.05  # last minute close against the daily close (closing auction differs)
DAILY_SINCE = datetime(2000, 1, 1, tzinfo=UTC)


class Ledger(BaseModel):
    """``<store>/.adjust.json``: work left and answers already found, per ``exchange:token``."""

    model_config = ConfigDict(extra="forbid")

    daily: dict[str, str] = Field(default_factory=dict)  # full daily download needed: why
    minute: dict[str, str] = Field(default_factory=dict)  # full 1-minute download needed: why
    real_moves: dict[str, list[date]] = Field(default_factory=dict)  # breaks the broker confirms
    minute_unresolved: dict[str, str] = Field(default_factory=dict)  # still off after a download


def load_ledger(root: Path) -> Ledger:
    p = root / LEDGER
    return Ledger.model_validate_json(p.read_text(encoding="utf-8")) if p.exists() else Ledger()


def save_ledger(root: Path, led: Ledger) -> None:
    root.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=root, prefix=".adjust-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(led.model_dump_json(indent=1))
    os.replace(tmp, root / LEDGER)


def key(exchange: str, token: str) -> str:
    return f"{exchange}:{token}"


def flag_daily(root: Path, exchange: str, token: str, why: str) -> None:
    """Saved at once: tomorrow the overlapping bars agree again and the sign would be lost."""
    led = load_ledger(root)
    led.daily[key(exchange, token)] = why[:200]
    save_ledger(root, led)


def rescaled(old: pl.DataFrame, new: pl.DataFrame) -> float | None:
    """The common factor new/old over the bars both frames hold, or None when they agree."""
    j = old.select("ts", "close").join(
        new.select("ts", pl.col("close").alias("fresh")), on="ts", how="inner"
    )
    j = j.filter(pl.col("close") > 0)
    if j.is_empty():
        return None
    r = [float(b) / float(a) for a, b in j.select("close", "fresh").iter_rows()]
    mid = sorted(r)[len(r) // 2]
    if abs(mid - 1) < RESCALE_MIN or mid <= 0:
        return None
    return mid if all(abs(x / mid - 1) <= RESCALE_SPREAD for x in r) else None


def scale_breaks(daily: pl.DataFrame) -> list[date]:
    """IST days whose open and close are both far away from the previous close."""
    if daily.height < 2:
        return []
    f = (
        daily.sort("ts")
        .with_columns(
            pl.col("open").cast(pl.Float64).alias("o"),
            pl.col("close").cast(pl.Float64).alias("c"),
        )
        .with_columns(pl.col("c").shift(1).alias("prev"))
        .filter(pl.col("prev") > 0)
    )
    far = pl.all_horizontal(
        *((pl.col(x) / pl.col("prev") < JUMP_DOWN) | (pl.col(x) / pl.col("prev") > JUMP_UP)
          for x in ("o", "c"))
    )  # fmt: skip
    days = f.filter(far).select(pl.col("ts").dt.convert_time_zone("Asia/Kolkata").dt.date())
    return [d for (d,) in days.iter_rows()]


def minute_off(daily: pl.DataFrame, minute: pl.DataFrame) -> list[date]:
    """Days whose last 1-minute close is not near the daily close, when they are the majority of
    a month: one odd day is a bad tick, a whole month is another price scale."""
    if daily.is_empty() or minute.is_empty():
        return []
    day = pl.col("ts").dt.convert_time_zone("Asia/Kolkata").dt.date().alias("d")
    m = minute.sort("ts").group_by(day).agg(pl.col("close").last().cast(pl.Float64).alias("m"))
    d = daily.select(day, pl.col("close").cast(pl.Float64).alias("c")).filter(pl.col("c") > 0)
    j = m.join(d, on="d", how="inner").with_columns(
        ((pl.col("m") / pl.col("c") - 1).abs() > MINUTE_TOLERANCE).alias("off")
    )
    bad = (
        j.group_by(pl.col("d").dt.truncate("1mo").alias("mon"))
        .agg(pl.col("off").mean(), pl.len().alias("n"))
        .filter((pl.col("off") > 0.5) & (pl.col("n") >= 3))
    )
    months = set(bad["mon"].to_list())
    return sorted(
        x for x, off in j.select("d", "off").iter_rows() if off and x.replace(day=1) in months
    )


def _span(root: Path, j: bulk.Job, interval: str, year: int, now: datetime) -> pl.DataFrame:
    return bulk.load(root, j.exchange, interval, j.token, date(year, 1, 1), now.date())


def minute_scan(root: Path, j: bulk.Job, now: datetime) -> list[date]:
    """``minute_off`` over every stored year, one year file at a time (they are large)."""
    out: list[date] = []
    for y in range(bulk.INTRADAY_START[j.is_index].year, now.year + 1):
        p = bulk.path_for(root, j.exchange, "ONE_MINUTE", j.token, y)
        if not p.exists():
            continue
        m = pl.read_parquet(p, columns=["ts", "close"])
        d = bulk.load(root, j.exchange, "ONE_DAY", j.token, date(y, 1, 1), date(y, 12, 31))
        out += minute_off(d, m)
    return out


@dataclass
class RepairResult:
    daily: list[str] = field(default_factory=list)
    minute: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    real_moves: dict[str, list[str]] = field(default_factory=dict)
    minute_unresolved: list[str] = field(default_factory=list)
    left: int = 0  # not reached before the deadline: done next night

    def as_dict(self) -> dict[str, object]:
        return dict(self.__dict__)


def find(root: Path, jobs: Sequence[bulk.Job], now: datetime, scan_minutes: bool) -> Ledger:
    """Add newly found breaks to the ledger and return it."""
    led = load_ledger(root)
    for j in jobs:
        if j.is_index:
            continue  # an index is never split
        k = key(j.exchange, j.token)
        known = set(led.real_moves.get(k, []))
        fresh = [d for d in scale_breaks(_span(root, j, "ONE_DAY", 2000, now)) if d not in known]
        if fresh and k not in led.daily:
            led.daily[k] = f"price scale changes on {fresh[-1].isoformat()}"
        if scan_minutes and k not in led.minute_unresolved and (off := minute_scan(root, j, now)):
            led.minute.setdefault(k, f"{len(off)} days on another scale, first {off[0]}")
    save_ledger(root, led)
    return led


async def repair(
    jobs: Sequence[bulk.Job],
    fetch: Fetch,
    root: Path,
    daily_sink: bulk.ParquetSink,
    minute_sink: bulk.ParquetSink,
    now: datetime,
    *,
    scan_minutes: bool = False,
    deadline: float | None = None,
    clock: Callable[[], float] = time.time,
) -> RepairResult:
    out = RepairResult()
    led = find(root, jobs, now, scan_minutes)
    by_key = {key(j.exchange, j.token): j for j in jobs}

    async def refetch(j: bulk.Job, interval: str, sink: bulk.ParquetSink, since: datetime) -> bool:
        r = await backfill(
            fetch, sink, lambda *_: None, lambda *_: None, j.token, j.exchange, interval,
            since, now,
        )  # fmt: skip
        return r.failures == 0 and r.candles > 0

    def late() -> bool:
        return deadline is not None and clock() >= deadline

    for k in [k for k in led.daily if k in by_key]:
        if late():
            break
        j = by_key[k]
        if not await refetch(j, "ONE_DAY", daily_sink, DAILY_SINCE):
            out.failed.append(j.name)
            continue
        left = scale_breaks(_span(root, j, "ONE_DAY", 2000, now))
        if left:
            led.real_moves[k] = left
            out.real_moves[j.name] = [d.isoformat() for d in left]
        else:
            led.real_moves.pop(k, None)
        led.daily.pop(k)
        led.minute_unresolved.pop(k, None)  # new daily scale: look at the minutes again
        if off := minute_scan(root, j, now):
            led.minute[k] = f"{len(off)} days on another scale, first {off[0]}"
        save_ledger(root, led)
        out.daily.append(j.name)
    for k in [k for k in led.minute if k in by_key]:
        if late():
            break
        j = by_key[k]
        if not await refetch(j, "ONE_MINUTE", minute_sink, bulk.INTRADAY_START[False]):
            out.failed.append(j.name)
            continue
        if off := minute_scan(root, j, now):
            led.minute_unresolved[k] = f"{len(off)} days still off, first {off[0]}"
            out.minute_unresolved.append(j.name)
        led.minute.pop(k)
        save_ledger(root, led)
        out.minute.append(j.name)
    out.left = sum(k in by_key for k in (*led.daily, *led.minute))
    return out
