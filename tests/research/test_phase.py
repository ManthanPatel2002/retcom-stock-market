"""Market phase and the last complete session, in IST, for any time the button is pressed."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from retcom_market.advisor.rules import default_rules
from retcom_market.research import phase as ph

RULES = default_rules()
HOLIDAY = next(d for d in RULES.holidays.dates if d.weekday() < 5)


def at(day: date, hh: int, mm: int) -> ph.Market:
    return ph.market(datetime(day.year, day.month, day.day, hh, mm, tzinfo=ph.IST), RULES)


FRI, THU = date(2026, 12, 18), date(2026, 12, 17)


@pytest.mark.parametrize(
    ("hh", "mm", "phase", "session", "publishes"),
    [
        (8, 0, "pre_market", THU, True),
        (9, 14, "pre_market", THU, True),
        (9, 15, "market_open", THU, True),
        (11, 30, "market_open", THU, True),
        (14, 0, "market_open", THU, True),
        (15, 29, "market_open", THU, True),
        (15, 30, "post_market", THU, False),  # today's daily bar is not final yet
        (16, 0, "post_market", FRI, True),
        (20, 0, "post_market", FRI, True),
    ],
)
def test_trading_day(hh: int, mm: int, phase: str, session: date, publishes: bool) -> None:
    m = at(FRI, hh, mm)
    assert (m.phase, m.session_day, m.trading_day) == (phase, session, True)
    assert (m.publish_block() is None) is publishes


def test_weekend_and_holiday_use_the_last_session_and_never_publish() -> None:
    sat, sun = at(date(2026, 12, 19), 11, 0), at(date(2026, 12, 20), 20, 0)
    assert (sat.phase, sun.phase) == ("weekend", "weekend")
    assert sat.session_day == sun.session_day == FRI
    h = at(HOLIDAY, 11, 0)
    assert h.phase == "holiday" and h.session_day == RULES.previous_trading_day(HOLIDAY)
    assert sat.publish_block() and h.publish_block()


def test_utc_input_is_converted_and_naive_time_is_refused() -> None:
    # 19:00 UTC on Thursday is 00:30 on Friday in India
    assert ph.market(datetime(2026, 12, 17, 19, 0, tzinfo=UTC), RULES).today == FRI
    with pytest.raises(ValueError, match="timezone"):
        ph.market(datetime(2026, 12, 18, 10, 0), RULES)


def test_a_year_without_a_checked_holiday_list_is_labelled() -> None:
    assert ph.current(datetime(2028, 1, 15, 5, 0, tzinfo=UTC)).calendar_note


def test_intraday_window() -> None:
    for hh, mm, ok in ((9, 20, False), (9, 45, True), (14, 30, True), (15, 0, False)):
        now = datetime(2026, 12, 18, hh, mm, tzinfo=ph.IST)
        assert ph.intraday_window(ph.market(now, RULES), now) is ok
