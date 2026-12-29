"""Data handed to the specialists. Specialists are pure: they never open a DB or a network
connection.
The caller (backend tool layer) loads the data, gives each input a ``snapshot_id``, and the
specialist checks it again here (market data is untrusted: order, future timestamps, gaps, stale
sessions)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from typing import Any, Literal
from zoneinfo import ZoneInfo

from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.options import Chain

IST = ZoneInfo("Asia/Kolkata")
Horizon = Literal["intraday", "swing", "long_term"]
# One session outside these ratios is a scale change (1:1 bonus = 0.5), not a normal move.
JUMP_LOOKBACK = 260
JUMP_DOWN, JUMP_UP = Decimal("0.6"), Decimal("1.7")


@dataclass(frozen=True)
class Request:
    instrument: str  # NSE symbol, e.g. RELIANCE
    horizon: Horizon
    now: datetime  # decision time (UTC-aware)
    last_session: date | None = None  # last completed trading session (IST), from the calendar


@dataclass(frozen=True)
class PriceSeries:
    symbol: str
    bars: tuple[Bar, ...]  # daily, oldest first; ts = session start (UTC-aware)
    snapshot_id: str
    source: str
    fetched_at: datetime


@dataclass(frozen=True)
class FundamentalsInput:
    rows: tuple[Mapping[str, Any], ...]  # annual rows with period_end and filed_on (dates)
    snapshot_id: str
    source: str


@dataclass(frozen=True)
class NewsItem:
    id: int
    title: str
    url: str
    published_at: datetime
    tier: int  # source credibility tier (1 = official/primary)
    impact: str  # high / medium / low (feed classification)
    categories: tuple[str, ...] = ()


@dataclass(frozen=True)
class EventItem:
    at: datetime
    title: str
    impact: str
    country: str


@dataclass(frozen=True)
class NewsInput:
    feed_ok: bool
    items: tuple[NewsItem, ...]
    events: tuple[EventItem, ...]
    snapshot_id: str
    sources_down: tuple[str, ...] = ()


@dataclass(frozen=True)
class ChainInput:
    chain: Chain
    expiry: date
    fetched_at: datetime
    snapshot_id: str
    iv_history: tuple[Decimal, ...] = field(default=())  # daily ATM IV history (%), oldest first


def session_day(b: Bar) -> date:
    return b.ts.astimezone(IST).date()


def bar_problems(bars: Sequence[Bar], now: datetime) -> list[str]:
    """Order, duplicates, future timestamps, unadjusted splits. (Bar checks OHLC and timezone.)"""
    out: list[str] = []
    days = [session_day(b) for b in bars]
    if any(b.ts > now for b in bars):
        out.append("bars dated after the decision time")
    if any(d2 <= d1 for d1, d2 in pairwise(days)):
        out.append("bars not in strictly increasing session order")
    jump = unadjusted_jump(bars)
    if jump is not None:
        out.append(f"price scale changes on {jump}: a split or bonus is not adjusted")
    return out


def unadjusted_jump(bars: Sequence[Bar]) -> date | None:
    """The latest session (within ``JUMP_LOOKBACK``) that opened and closed at a new price scale:
    older bars were stored before a split or bonus, so averages and ATR over it are meaningless."""
    for prev, b in reversed(list(pairwise(bars[-JUMP_LOOKBACK:]))):
        if all(x < JUMP_DOWN * prev.close or x > JUMP_UP * prev.close for x in (b.open, b.close)):
            return session_day(b)
    return None


def bars_age(
    bars: Sequence[Bar], now: datetime, last_session: date | None, fallback_days: int
) -> tuple[bool, Decimal]:
    """(fresh, age in minutes). Fresh = the last bar is the last completed session (calendar), or
    without a calendar at most ``fallback_days`` calendar days old."""
    last = bars[-1]
    age_min = Decimal(int((now - last.ts).total_seconds() // 60))
    if last_session is not None:
        return session_day(last) >= last_session, age_min
    return now.astimezone(IST).date() - session_day(last) <= timedelta(days=fallback_days), age_min
