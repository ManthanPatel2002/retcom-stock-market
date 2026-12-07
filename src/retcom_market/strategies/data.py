"""Build backtest ``Dataset``s from the Parquet history store (``md bulk``) and the point-in-time
fundamentals file (``strategies fundamentals-history``)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

import polars as pl
from sqlalchemy.engine import Engine

from retcom_market.advisor.indicators import Bar
from retcom_market.md import bulk
from retcom_market.strategies.engine import IST, Dataset

FUND_FILE = "fundamentals_hist.json"
INDEX_NAMES = {j[0] for j in bulk.INDEX_JOBS}


def to_bars(df: pl.DataFrame) -> list[Bar]:
    out = []
    for ts, o, h, lo, c, v in df.select("ts", "open", "high", "low", "close", "volume").iter_rows():
        if h < max(o, c, lo) or lo > min(o, c) or lo <= 0:
            continue  # defensive: the store only holds parser-validated bars
        out.append(Bar(ts, Decimal(o), Decimal(h), Decimal(lo), Decimal(c), int(v or 0)))
    return out


def load_daily(
    root: Path, jobs: Sequence[bulk.Job], start: date, end: date
) -> dict[str, list[Bar]]:
    out = {}
    for j in jobs:
        bars = to_bars(bulk.load(root, j.exchange, "ONE_DAY", j.token, start, end))
        if bars:
            out[j.name] = bars
    return out


class MinuteStore:
    """1-minute bars per (symbol, IST day), reading one Parquet year file at a time (LRU cached)."""

    def __init__(self, root: Path, tokens: dict[str, tuple[str, str]]) -> None:
        self.root, self.tokens = root, tokens
        self._year = lru_cache(maxsize=24)(self._load_year)

    def _load_year(self, sym: str, year: int) -> pl.DataFrame:
        ex, tok = self.tokens[sym]
        p = bulk.path_for(self.root, ex, "ONE_MINUTE", tok, year)
        if not p.exists():
            return pl.DataFrame(schema=bulk.SCHEMA)
        df = pl.read_parquet(p)
        return df.with_columns(
            pl.col("ts").dt.convert_time_zone("Asia/Kolkata").dt.date().alias("d")
        )

    def __call__(self, sym: str, d: date) -> list[Bar]:
        if sym not in self.tokens:
            return []
        df = self._year(sym, d.year)
        if df.is_empty():
            return []
        return to_bars(df.filter(pl.col("d") == d).sort("ts"))


def load_fundamentals(path: Path) -> dict[str, list[dict[str, Any]]]:
    """``{symbol: [row, ...]}`` with ``filed_on`` as a date (rows from ``history_rows``)."""
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, list[dict[str, Any]]] = {}
    for sym, rows in raw.get("rows", {}).items():
        out[sym] = [{**r, "filed_on": date.fromisoformat(r["filed_on"])} for r in rows]
    return out


def build(
    engine: Engine,
    data_dir: Path,
    start: date,
    end: date,
    with_minute: bool = False,
    fundamentals_mode: str = "require",
    lots: dict[str, int] | None = None,
) -> Dataset:
    root = data_dir / "hist"
    jobs = bulk.universe(engine)
    idx = [j for j in jobs if j.is_index]
    stk = [j for j in jobs if not j.is_index]
    # 400 extra calendar days before ``start`` so 200-day / 12-month indicators are ready.
    warm = date(start.year - 2, start.month, 1)
    tokens = {j.name: (j.exchange, j.token) for j in jobs}
    return Dataset(
        daily=load_daily(root, stk, warm, end),
        index=load_daily(root, idx, warm, end),
        minute=MinuteStore(root, tokens) if with_minute else (lambda _s, _d: ()),
        fundamentals=load_fundamentals(data_dir / FUND_FILE),
        lots=lots or {},
        fundamentals_mode="ignore" if fundamentals_mode == "ignore" else "require",
    )


def coverage(data: Dataset) -> dict[str, Any]:
    """What the dataset actually holds — shown in every report (honest limits)."""

    def span(series: dict[str, list[Bar]] | Any) -> list[str] | None:
        firsts = [s[0].ts for s in series.values() if s]
        lasts = [s[-1].ts for s in series.values() if s]
        if not firsts:
            return None
        return [
            min(firsts).astimezone(IST).date().isoformat(),
            max(lasts).astimezone(IST).date().isoformat(),
        ]

    filed = [r["filed_on"] for rows in data.fundamentals.values() for r in rows]
    return {
        "stocks": len(data.daily),
        "indices": sorted(data.index),
        "daily_span": span(data.daily),
        "fundamentals_symbols": len(data.fundamentals),
        "fundamentals_from": min(filed).isoformat() if filed else None,
        "fundamentals_mode": data.fundamentals_mode,
        "news_mode": data.news_mode,
        "built_at": datetime.now(UTC).isoformat(),
    }
