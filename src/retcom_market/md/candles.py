"""Tick -> 1-minute candles (and roll-ups). Bars are keyed by the exchange timestamp floored to the
minute (UTC). Volume is the delta of the cumulative day volume in the feed (never negative; resets
at a new trading day). A bar that spans a feed reconnect is flagged ``gap=True`` so research can
skip or repair it from historical candles.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from decimal import Decimal

from retcom_market.md.ws import Tick


@dataclass(frozen=True)
class Candle:
    ts: datetime  # UTC, bar open
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


@dataclass(frozen=True)
class MinuteBar:
    token: str
    ts: datetime  # UTC minute start
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    oi: int
    ticks: int
    gap: bool = False


def floor_minute(ts: datetime) -> datetime:
    return ts.replace(second=0, microsecond=0)


class CandleBuilder:
    """Per-token builder. ``on_tick`` returns any bars completed by that tick."""

    def __init__(self) -> None:
        self._cur: dict[str, MinuteBar] = {}
        self._cum_vol: dict[str, tuple[datetime, int]] = {}
        self._gap: set[str] = set()

    def mark_gap(self) -> None:
        self._gap.update(self._cur)
        self._gap.add("*")

    def _vol_delta(self, t: Tick) -> int:
        day = t.exch_ts.date()
        prev = self._cum_vol.get(t.token)
        self._cum_vol[t.token] = (t.exch_ts, t.volume)
        if prev is None or prev[0].date() != day:
            return 0
        return max(t.volume - prev[1], 0)

    def on_tick(self, t: Tick) -> list[MinuteBar]:
        if t.ltp <= 0:
            return []
        m = floor_minute(t.exch_ts)
        dv = self._vol_delta(t) if t.mode >= 2 else 0
        cur = self._cur.get(t.token)
        done: list[MinuteBar] = []
        if cur is not None and m < cur.ts:
            return []  # late tick for a closed minute: ignore (bars are immutable once emitted)
        if cur is not None and m > cur.ts:
            done.append(cur)
            cur = None
        gap = t.token in self._gap or "*" in self._gap
        self._gap.discard(t.token)
        if cur is None:
            cur = MinuteBar(t.token, m, t.ltp, t.ltp, t.ltp, t.ltp, dv, t.oi, 1, gap)
        else:
            cur = replace(
                cur,
                high=max(cur.high, t.ltp),
                low=min(cur.low, t.ltp),
                close=t.ltp,
                volume=cur.volume + dv,
                oi=t.oi or cur.oi,
                ticks=cur.ticks + 1,
                gap=cur.gap or gap,
            )
        self._cur[t.token] = cur
        return done

    def flush(self, now: datetime) -> list[MinuteBar]:
        """Emit bars whose minute has ended (call every second from a timer)."""
        out = []
        for tok, bar in list(self._cur.items()):
            if bar.ts + timedelta(minutes=1) <= now:
                out.append(bar)
                del self._cur[tok]
        return out


def roll_up(bars: list[MinuteBar], minutes: int, anchor: datetime) -> list[MinuteBar]:
    """Aggregate 1m bars (one token, sorted) into N-minute bars aligned to ``anchor``
    (session open, e.g. 09:15 IST in UTC)."""
    if minutes <= 0:
        raise ValueError("minutes must be positive")
    out: list[MinuteBar] = []
    for b in bars:
        k = int((b.ts - anchor).total_seconds() // 60) // minutes
        start = anchor + timedelta(minutes=k * minutes)
        if out and out[-1].ts == start:
            o = out[-1]
            out[-1] = replace(
                o,
                high=max(o.high, b.high),
                low=min(o.low, b.low),
                close=b.close,
                volume=o.volume + b.volume,
                oi=b.oi or o.oi,
                ticks=o.ticks + b.ticks,
                gap=o.gap or b.gap,
            )
        else:
            out.append(replace(b, ts=start))
    return out
