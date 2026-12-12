"""Look-ahead guards a backtest context must keep (docs/BACKTEST_BIAS_AUDIT.md). Test data only."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from retcom_market.advisor.data.fundamentals_yahoo import filed_on
from retcom_market.advisor.indicators import Bar
from retcom_market.strategies import engine

IST = ZoneInfo("Asia/Kolkata")
RESULTS = date(2024, 5, 6)  # a Monday: results announced (time of day unknown)


def _daily(d: date, c: int) -> Bar:
    ts = datetime.combine(d, time(0), IST).astimezone(UTC)
    return Bar(ts, Decimal(c), Decimal(c + 1), Decimal(c - 1), Decimal(c), 1000)


def _minute(d: date, hh: int, mm: int) -> Bar:
    ts = datetime.combine(d, time(hh, mm), IST).astimezone(UTC)
    return Bar(ts, Decimal(10), Decimal(11), Decimal(9), Decimal(10), 5)


class Intraday:
    id = "bias_probe"
    style = "intraday"
    timeframe = "1m"
    needs = frozenset({"fundamentals", "intraday"})
    decide_at = time(9, 30)
    params = ()


def dataset() -> engine.Dataset:
    days = [date(2024, 5, d) for d in (2, 3, 6, 7, 8)]
    row = {
        "symbol": "ABC",
        "period_end": "2024-03-31",
        "filed_on": filed_on(date(2024, 3, 31), [RESULTS]),
    }
    minutes = {d: [_minute(d, 9, m) for m in range(15, 45)] for d in days}
    return engine.Dataset(
        {"ABC": [_daily(d, 100 + i) for i, d in enumerate(days)]},
        {"NIFTY": [_daily(d, 18000 + i) for i, d in enumerate(days)]},
        minute=lambda _s, d: minutes.get(d, []),
        fundamentals={"ABC": [row]},
    )


def ctx(day: date) -> engine.Context:
    decide = datetime.combine(day, Intraday.decide_at, IST).astimezone(UTC)
    return engine._context(Intraday(), dataset(), day, decide, intraday=True)  # type: ignore[arg-type]


def test_results_are_usable_only_from_the_day_after_the_results_date() -> None:
    assert filed_on(date(2024, 3, 31), [RESULTS]) == RESULTS + timedelta(days=1)
    assert ctx(RESULTS).fundamentals == {}  # 09:30 on the results day: not yet public here
    assert "ABC" in ctx(RESULTS + timedelta(days=1)).fundamentals


def test_intraday_context_sees_yesterdays_daily_bar_and_only_closed_minutes() -> None:
    c = ctx(date(2024, 5, 7))
    assert engine.ist_day(c.bars["ABC"][-1]) == date(2024, 5, 6)  # never today's daily bar
    seen = c.intraday("ABC")
    decide = datetime.combine(date(2024, 5, 7), time(9, 30), IST).astimezone(UTC)
    assert seen and all(b.ts < decide for b in seen)
    assert c.open_today("ABC") == Decimal(103)  # the open is public at 09:15
