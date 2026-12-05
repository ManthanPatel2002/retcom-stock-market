"""Daily market history from Yahoo Finance.

Free, unofficial, ~15 min delayed; personal research use only.

Used for: Indian daily OHLCV (regime, swing/long-term scans), India VIX, and global cues (indices,
futures, commodities, FX, yields). Not used for intraday decisions (needs a broker API; see
ARCHITECTURE.md#6). Rows that fail validation are dropped and counted, never patched.
"""

from __future__ import annotations

import csv
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from importlib import resources
from typing import Any

from retcom_market.advisor.indicators import Bar
from retcom_market.providers.yahoo import float_to_price

INDEX_TICKERS = {
    "NIFTY": "^NSEI",
    "BANKNIFTY": "^NSEBANK",
    "INDIAVIX": "^INDIAVIX",
    "SENSEX": "^BSESN",
}

# Global cues (global-factors-india.md).
# [Uncertain] GIFT Nifty has no confirmed free feed: not listed.
GLOBAL_TICKERS: dict[str, tuple[str, str]] = {
    "SP500": ("^GSPC", "us"),
    "NASDAQ": ("^IXIC", "us"),
    "DOW": ("^DJI", "us"),
    "US_VIX": ("^VIX", "us"),
    "SP500_FUT": ("ES=F", "us_futures"),
    "NASDAQ_FUT": ("NQ=F", "us_futures"),
    "NIKKEI": ("^N225", "asia"),
    "HANGSENG": ("^HSI", "asia"),
    "KOSPI": ("^KS11", "asia"),
    "FTSE": ("^FTSE", "europe"),
    "DAX": ("^GDAXI", "europe"),
}
MACRO_TICKERS: dict[str, tuple[str, str]] = {
    "BRENT": ("BZ=F", "energy"),
    "WTI": ("CL=F", "energy"),
    "GOLD": ("GC=F", "metals"),
    "SILVER": ("SI=F", "metals"),
    "COPPER": ("HG=F", "metals"),
    "USDINR": ("INR=X", "fx"),
    "DXY": ("DX-Y.NYB", "fx"),
    "US10Y": ("^TNX", "rates"),
}


@dataclass(frozen=True)
class UniverseMember:
    symbol: str
    name: str
    sector: str


@dataclass
class History:
    key: str
    ticker: str
    bars: list[Bar]
    dropped: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def last(self) -> Bar | None:
        return self.bars[-1] if self.bars else None


def load_universe() -> list[UniverseMember]:
    """Seed universe = news symbol map (Nifty 50-style).

    [Changes often] The approved Nifty 200 universe needs a constituents CSV (not loaded yet).
    """
    text = resources.files("retcom_market.news").joinpath("defaults/symbols.csv").read_text()
    rows = csv.DictReader(line for line in text.splitlines() if not line.startswith("#"))
    return [
        UniverseMember(r["symbol"].strip().upper(), r["name"].strip(), r["sector"].strip())
        for r in rows
        if r.get("exchange", "").strip() == "NSE"
    ]


def _price(v: Any) -> Decimal | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f) or f <= 0:
        return None
    return float_to_price(f)


def frame_to_bars(frame: Any) -> tuple[list[Bar], int]:
    """Convert a yfinance OHLCV DataFrame to validated Bars. Returns (bars, dropped)."""
    bars: list[Bar] = []
    dropped = 0
    if frame is None or len(frame) == 0:
        return bars, 0
    for ts, row in frame.iterrows():
        o, h, lo, c = (_price(row.get(k)) for k in ("Open", "High", "Low", "Close"))
        vol_raw = row.get("Volume")
        try:
            vol = 0 if vol_raw is None or math.isnan(float(vol_raw)) else int(vol_raw)
        except (TypeError, ValueError):
            vol = 0
        if o is None or h is None or lo is None or c is None:
            dropped += 1
            continue
        when = ts.to_pydatetime()
        when = when.replace(tzinfo=UTC) if when.tzinfo is None else when.astimezone(UTC)
        try:
            bars.append(Bar(when, o, h, lo, c, max(vol, 0)))
        except ValueError:
            dropped += 1
    return bars, dropped


Downloader = Callable[..., Any]


def _default_downloader() -> Downloader:
    import yfinance

    dl: Downloader = yfinance.download
    return dl


class YahooDaily:
    """Batched daily history. One request per batch; threads off; no retries (politeness)."""

    def __init__(self, downloader: Downloader | None = None, batch: int = 25) -> None:
        self._dl = downloader or _default_downloader()
        self._batch = batch

    def histories(self, tickers: Mapping[str, str], period: str = "2y") -> dict[str, History]:
        out: dict[str, History] = {}
        items = list(tickers.items())
        for i in range(0, len(items), self._batch):
            chunk = items[i : i + self._batch]
            syms = [t for _, t in chunk]
            try:
                frame = self._dl(
                    syms,
                    period=period,
                    interval="1d",
                    group_by="ticker",
                    auto_adjust=False,
                    actions=False,
                    threads=False,
                    progress=False,
                )
            except Exception as exc:  # provider/network failure: report, never fake data
                for key, t in chunk:
                    out[key] = History(key, t, [], errors=[f"download_failed:{type(exc).__name__}"])
                continue
            for key, t in chunk:
                try:
                    sub = frame[t] if len(syms) > 1 else frame
                    if hasattr(sub, "columns") and getattr(sub.columns, "nlevels", 1) > 1:
                        sub = sub[t]
                    sub = sub.dropna(how="all")
                except (KeyError, AttributeError):
                    out[key] = History(key, t, [], errors=["missing_in_response"])
                    continue
                bars, dropped = frame_to_bars(sub)
                out[key] = History(key, t, bars, dropped, [] if bars else ["empty"])
        return out


def nse_tickers(symbols: Iterable[str]) -> dict[str, str]:
    return {s: f"{s}.NS" for s in symbols}


def change_pct(bars: Sequence[Bar], n: int = 1) -> Decimal | None:
    if len(bars) <= n:
        return None
    prev = bars[-1 - n].close
    return ((bars[-1].close / prev) - 1) * 100


def age_minutes(bar: Bar | None, now: datetime) -> Decimal | None:
    if bar is None:
        return None
    # daily bars can carry an end-of-session stamp later than 'now': clamp, never negative
    return Decimal(max(0, int((now - bar.ts).total_seconds() // 60)))
