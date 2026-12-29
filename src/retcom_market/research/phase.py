"""Which market phase it is (IST) and which session's data is complete.

Holidays come from ``advisor/defaults/rules.toml``; a year without a verified list is labelled
``calendar unverified`` (a holiday could be missing). Never presents an older session as live."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from retcom_market.advisor.rules import Rules

IST = ZoneInfo("Asia/Kolkata")
OPEN, CLOSE = time(9, 15), time(15, 30)
BAR_FINAL = time(16, 0)  # the vendor's daily bar is final from here (md/bulk.py)
INTRADAY_FROM, INTRADAY_TO = time(9, 30), time(14, 30)  # window for 1-minute strategies
Phase = Literal["pre_market", "market_open", "post_market", "weekend", "holiday"]
LABEL: dict[Phase, str] = {
    "pre_market": "Before market open",
    "market_open": "Market open",
    "post_market": "After market close",
    "weekend": "Weekend: past data only",
    "holiday": "Market holiday: past data only",
}


@dataclass(frozen=True)
class Market:
    phase: Phase
    today: date
    session_day: date  # last session whose daily bars are final
    calendar_note: str

    @property
    def trading_day(self) -> bool:
        return self.phase in ("pre_market", "market_open", "post_market")

    def publish_block(self) -> str | None:
        """Why ideas stay a watchlist now, or None when they may go to paper trading."""
        if not self.trading_day:
            return f"{LABEL[self.phase].lower()}, ideas stay on the watchlist"
        if self.phase == "post_market" and self.session_day != self.today:
            return "today's final daily bars are not ready before 16:00"
        return None


def market(now: datetime, rules: Rules, calendar_note: str = "") -> Market:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    local = now.astimezone(IST)
    today, t = local.date(), local.time()
    phase: Phase
    if today.weekday() >= 5:
        phase = "weekend"
    elif not rules.is_trading_day(today):
        phase = "holiday"
    elif t < OPEN:
        phase = "pre_market"
    elif t < CLOSE:
        phase = "market_open"
    else:
        phase = "post_market"
    done = phase == "post_market" and t >= BAR_FINAL
    return Market(phase, today, today if done else rules.previous_trading_day(today), calendar_note)


def current(now: datetime | None = None) -> Market:
    from retcom_market.advisor.rules import default_rules
    from retcom_market.gateway.calendar import calendar_status
    from retcom_market.sim.rules import load_rules

    now = now or datetime.now(UTC)
    rules = default_rules()
    day = now.astimezone(IST).date()
    return market(now, rules, calendar_status(load_rules(), rules).label(day) or "")


def intraday_window(m: Market, now: datetime) -> bool:
    t = now.astimezone(IST).time()
    return m.phase == "market_open" and INTRADAY_FROM <= t <= INTRADAY_TO
