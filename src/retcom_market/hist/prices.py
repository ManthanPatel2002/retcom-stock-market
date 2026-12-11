"""Pure helpers: rupees -> paise, download windows, quality flags. No I/O."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from retcom_market.md.candles import Candle

IST = ZoneInfo("Asia/Kolkata")
PAISE = Decimal(100)

DAILY_START = date(2000, 1, 1)
DAILY_WINDOW_DAYS = 2000  # SmartAPI max days per ONE_DAY request
# 28 calendar days = 4 weeks = at most 20 weekday sessions (+ rare special sessions) x 375 bars
# = 7,875 rows, under the ~8,000-row response cap. Capped responses are split anyway.
MINUTE_WINDOW_DAYS = 28
# First intraday data on SmartAPI (probed 2026-12-07: none before these for any timeframe).
INTRADAY_START = {"EQ": date(2017, 1, 1), "IDX": date(2015, 1, 1)}
JUMP_LIMIT = Decimal("0.20")  # |close-to-close| above this is flagged (not dropped)
SESSION_UTC = (time(3, 30), time(10, 30))  # 09:00-16:00 IST incl. pre-open/closing margins


def to_paise(px: Decimal) -> tuple[int, bool]:
    """Rupees -> integer paise, HALF_UP. Returns (paise, was_rounded)."""
    scaled = px * PAISE
    q = scaled.quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return int(q), q != scaled


@dataclass(frozen=True)
class BarRow:
    ts: datetime
    open_p: int
    high_p: int
    low_p: int
    close_p: int
    volume: int


def to_rows(candles: Sequence[Candle]) -> tuple[list[BarRow], int]:
    """Candles -> paise rows, de-duplicated by ts (last wins), sorted. Returns (rows, rounded)."""
    rounded = 0
    by_ts: dict[datetime, BarRow] = {}
    for c in candles:
        vals = []
        for px in (c.open, c.high, c.low, c.close):
            p, r = to_paise(px)
            vals.append(p)
            rounded += int(r)
        by_ts[c.ts.astimezone(UTC)] = BarRow(
            c.ts.astimezone(UTC), vals[0], vals[1], vals[2], vals[3], int(c.volume)
        )
    return [by_ts[t] for t in sorted(by_ts)], rounded


def ist_midnight(d: date) -> datetime:
    return datetime.combine(d, time(0, 0), IST)


def daily_windows(today: date, start: date = DAILY_START) -> list[tuple[datetime, datetime]]:
    """Newest first: [(from, to)] covering start..today in DAILY_WINDOW_DAYS steps."""
    out = []
    hi = today + timedelta(days=1)
    while hi > start:
        lo = max(start, hi - timedelta(days=DAILY_WINDOW_DAYS))
        out.append((ist_midnight(lo), ist_midnight(hi) - timedelta(minutes=1)))
        hi = lo
    return out


def listed_inside(window_from: datetime, rows: Sequence[BarRow], slack_days: int = 10) -> bool:
    """True when the first bar is well after the window start: the security listed inside this
    window, so older windows would be empty (stop walking back)."""
    if not rows:
        return True
    return rows[0].ts - window_from.astimezone(UTC) > timedelta(days=slack_days)


def minute_windows(
    year: int, kind: str, today: date, first_bar: date | None
) -> list[tuple[datetime, datetime]]:
    """Oldest first: 28-day windows of one calendar year, clipped to intraday start, listing date
    (first daily bar) and today. Empty when nothing can exist."""
    lo = max(date(year, 1, 1), INTRADAY_START.get(kind, INTRADAY_START["EQ"]))
    if first_bar is not None:
        lo = max(lo, first_bar)
    hi = min(date(year + 1, 1, 1), today + timedelta(days=1))
    out = []
    cur = lo
    while cur < hi:
        nxt = min(cur + timedelta(days=MINUTE_WINDOW_DAYS), hi)
        out.append(
            (ist_midnight(cur) + timedelta(hours=9), ist_midnight(nxt) - timedelta(minutes=1))
        )
        cur = nxt
    return out


@dataclass
class Flags:
    jumps: int = 0
    off_session: int = 0
    zero_price: int = 0

    @property
    def total(self) -> int:
        return self.jumps + self.off_session + self.zero_price


def quality_flags(rows: Sequence[BarRow], intraday: bool) -> Flags:
    """Count suspicious bars (kept, only flagged): price jumps > 20% close-to-close between
    consecutive bars (unadjusted corporate action or bad tick), intraday bars outside the session
    window (special/Muhurat sessions also land here) and zero prices."""
    f = Flags()
    prev: int | None = None
    for r in rows:
        if min(r.open_p, r.high_p, r.low_p, r.close_p) <= 0:
            f.zero_price += 1
        if intraday:
            t = r.ts.astimezone(UTC).time()
            if not (SESSION_UTC[0] <= t <= SESSION_UTC[1]):
                f.off_session += 1
        if prev and r.close_p > 0 and abs(Decimal(r.close_p - prev) / prev) > JUMP_LIMIT:
            f.jumps += 1
        prev = r.close_p if r.close_p > 0 else prev
    return f
