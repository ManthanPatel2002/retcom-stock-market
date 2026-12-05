"""NSE equity market clock: which phase the market is in at a given instant, and when it next opens.

Times come from knowledge `02-official-sources/trading-hours-and-sessions.md` (all IST):
pre-open order entry 09:00-09:08, pre-open matching/buffer 09:08-09:15, normal market 09:15-15:30,
closing auction session (F&O stocks, from 7 Dec 2026) 15:30-15:45, post-close 15:50-16:00
[Changes often]. Holidays come from the dated rules file (`SimRules.holidays.EQ`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum

from retcom_market.sim.rules import IST, SimRules
from retcom_market.sim.types import Exchange

CAS_START = date(2026, 12, 7)
PRE_OPEN = time(9, 0)
PRE_OPEN_MATCH = time(9, 8)
OPEN = time(9, 15)
CLOSE = time(15, 30)
CAS_END = time(15, 45)
POST_CLOSE_START = time(15, 50)
POST_CLOSE_END = time(16, 0)


class Phase(StrEnum):
    WEEKEND = "weekend"
    HOLIDAY = "holiday"
    CLOSED = "closed"
    PRE_OPEN = "pre_open"
    PRE_OPEN_MATCH = "pre_open_match"
    OPEN = "open"
    CLOSING_AUCTION = "closing_auction"
    POST_CLOSE = "post_close"


LIVE_PHASES = frozenset({Phase.PRE_OPEN, Phase.PRE_OPEN_MATCH, Phase.OPEN, Phase.CLOSING_AUCTION})


@dataclass(frozen=True, slots=True)
class MarketStatus:
    phase: Phase
    now: datetime  # UTC
    trading_day: bool
    next_open: datetime  # UTC, start of the next normal-market session (09:15 IST)
    last_close: datetime  # UTC, end of the most recent completed normal-market session (15:30 IST)
    holiday_list_verified: bool  # False when this year's list is not checked against the circular

    @property
    def is_live(self) -> bool:
        return self.phase in LIVE_PHASES


def _at(day: date, t: time) -> datetime:
    return datetime.combine(day, t, tzinfo=IST).astimezone(UTC)


def _phase_on_trading_day(day: date, t: time) -> Phase:
    if t < PRE_OPEN:
        return Phase.CLOSED
    if t < PRE_OPEN_MATCH:
        return Phase.PRE_OPEN
    if t < OPEN:
        return Phase.PRE_OPEN_MATCH
    if t < CLOSE:
        return Phase.OPEN
    if day >= CAS_START and t < CAS_END:
        return Phase.CLOSING_AUCTION
    if POST_CLOSE_START <= t < POST_CLOSE_END:
        return Phase.POST_CLOSE
    return Phase.CLOSED


def market_status(rules: SimRules, now: datetime) -> MarketStatus:
    """Phase of the NSE equity market at ``now`` (must be timezone-aware)."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    local = now.astimezone(IST)
    day, t = local.date(), local.time()
    trading = rules.is_trading_day(Exchange.NSE, day)
    if trading:
        phase = _phase_on_trading_day(day, t)
    elif day.weekday() >= 5:
        phase = Phase.WEEKEND
    else:
        phase = Phase.HOLIDAY

    if trading and t < OPEN:
        next_open = _at(day, OPEN)
    else:
        next_open = _at(rules.next_trading_day(Exchange.NSE, day), OPEN)

    if trading and t >= CLOSE:
        last_close = _at(day, CLOSE)
    else:
        prev = day - timedelta(days=1)
        for _ in range(30):
            if rules.is_trading_day(Exchange.NSE, prev):
                break
            prev -= timedelta(days=1)
        last_close = _at(prev, CLOSE)

    return MarketStatus(
        phase=phase,
        now=now.astimezone(UTC),
        trading_day=trading,
        next_open=next_open,
        last_close=last_close,
        holiday_list_verified=day.year in rules.holidays.EQ_VERIFIED_YEARS,
    )
