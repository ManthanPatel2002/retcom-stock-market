"""Historical candle backfill: split a range into SmartAPI-sized windows, download resumably,
store in Postgres and (optionally) export Parquet for the research/backtest engine.

Max days per request (SMARTAPI-NOTES §5): 1m 30, 3m 60, 5m/10m 100, 15m/30m 200, 1h 400, 1d 2000.
CDS has no historical API (we record it live instead, D6).
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import polars as pl

from retcom_market.md.candles import Candle
from retcom_market.md.smartapi import HIST_EXCHANGES, SmartApiError

log = logging.getLogger(__name__)

ROW_CAP = (
    8000  # SmartAPI returns at most ~8,000 rows and silently drops the EARLIEST bars beyond it
)
# (docs/data/HISTORICAL-DATA-REPORT.md §3, verified by probe). 1m windows: 20 calendar days
# (<= ~15 sessions x 375 bars = 5,625 rows), well under the cap; capped responses are split anyway.
MAX_DAYS = {
    "ONE_MINUTE": 20,
    "THREE_MINUTE": 60,
    "FIVE_MINUTE": 100,
    "TEN_MINUTE": 100,
    "FIFTEEN_MINUTE": 200,
    "THIRTY_MINUTE": 200,
    "ONE_HOUR": 400,
    "ONE_DAY": 2000,
}


def windows(start: datetime, end: datetime, interval: str) -> list[tuple[datetime, datetime]]:
    if interval not in MAX_DAYS:
        raise ValueError("unknown interval")
    if start >= end:
        return []
    step = timedelta(days=MAX_DAYS[interval])
    out = []
    cur = start
    while cur < end:
        nxt = min(cur + step, end)
        out.append((cur, nxt))
        cur = nxt
    return out


Fetch = Callable[[str, str, str, datetime, datetime], Awaitable[list[Candle]]]
Save = Callable[[str, str, list[Candle]], None]
SyncGet = Callable[[str, str, str], datetime | None]
SyncSet = Callable[[str, str, str, datetime, bool], None]


async def fetch_uncapped(
    fetch: Fetch, exchange: str, token: str, interval: str, a: datetime, b: datetime, depth: int = 0
) -> list[Candle]:
    """Fetch [a, b]; if the response hits the row cap, split the window in half and refetch both
    halves (the capped response is missing its earliest bars). Gives up splitting below 1 hour."""
    got = await fetch(exchange, token, interval, a, b)
    if len(got) < ROW_CAP or (b - a) <= timedelta(hours=1) or depth >= 8:
        return got
    mid = a + (b - a) / 2
    first = await fetch_uncapped(fetch, exchange, token, interval, a, mid, depth + 1)
    second = await fetch_uncapped(fetch, exchange, token, interval, mid, b, depth + 1)
    seen = {c.ts: c for c in [*first, *second]}
    return [seen[t] for t in sorted(seen)]


@dataclass
class BackfillResult:
    candles: int = 0
    windows: int = 0
    failures: int = 0


async def backfill(
    fetch: Fetch,
    save: Save,
    sync_get: SyncGet,
    sync_set: SyncSet,
    token: str,
    exchange: str,
    interval: str,
    start: datetime,
    end: datetime,
    sync_interval: str | None = None,
) -> BackfillResult:
    """Resume from ``sync_state`` and walk forward window by window. A failed window is recorded
    and the walk stops (retry next run) so ``done_until`` never skips a hole. ``sync_interval``
    keys the resume state separately (default: ``interval``)."""
    key = sync_interval or interval
    if exchange not in HIST_EXCHANGES:
        raise ValueError("no historical API for this exchange")
    res = BackfillResult()
    done = sync_get(token, exchange, key)
    if done is not None and done > start:
        start = done
    for a, b in windows(start, end, interval):
        try:
            candles = await fetch_uncapped(fetch, exchange, token, interval, a, b)
        except SmartApiError as e:
            log.warning("backfill %s %s %s failed: %s", exchange, token, interval, e.kind)
            sync_set(token, exchange, key, a, True)
            res.failures += 1
            break
        save(token, exchange, candles)
        sync_set(token, exchange, key, b, False)
        res.candles += len(candles)
        res.windows += 1
    return res


def to_parquet(candles: list[Candle], path: Path) -> int:
    """Write candles to Parquet (prices as Decimal(18,6) -> exact; ts UTC)."""
    if not candles:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pl.DataFrame(
        {
            "ts": [c.ts.astimezone(UTC) for c in candles],
            "open": [c.open for c in candles],
            "high": [c.high for c in candles],
            "low": [c.low for c in candles],
            "close": [c.close for c in candles],
            "volume": [c.volume for c in candles],
        },
        schema={
            "ts": pl.Datetime("us", "UTC"),
            "open": pl.Decimal(18, 6),
            "high": pl.Decimal(18, 6),
            "low": pl.Decimal(18, 6),
            "close": pl.Decimal(18, 6),
            "volume": pl.Int64,
        },
    )
    df.write_parquet(path)
    return df.height
