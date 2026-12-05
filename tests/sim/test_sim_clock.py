from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from retcom_market.sim.clock import Phase, market_status
from retcom_market.sim.rules import IST, SimRules


def ist(y: int, m: int, d: int, hh: int, mm: int) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=IST)


@pytest.mark.parametrize(
    ("when", "phase"),
    [
        (ist(2026, 12, 8, 8, 59), Phase.CLOSED),
        (ist(2026, 12, 8, 9, 0), Phase.PRE_OPEN),
        (ist(2026, 12, 8, 9, 7), Phase.PRE_OPEN),
        (ist(2026, 12, 8, 9, 8), Phase.PRE_OPEN_MATCH),
        (ist(2026, 12, 8, 9, 15), Phase.OPEN),
        (ist(2026, 12, 8, 15, 29), Phase.OPEN),
        (ist(2026, 12, 8, 15, 30), Phase.CLOSING_AUCTION),
        (ist(2026, 12, 8, 15, 44), Phase.CLOSING_AUCTION),
        (ist(2026, 12, 8, 15, 46), Phase.CLOSED),
        (ist(2026, 12, 8, 15, 50), Phase.POST_CLOSE),
        (ist(2026, 12, 8, 16, 0), Phase.CLOSED),
        # Before the closing auction starts (7 Dec 2026): 15:30 is closed.
        (ist(2026, 12, 4, 15, 35), Phase.CLOSED),
        (ist(2026, 12, 5, 11, 0), Phase.WEEKEND),
        (ist(2026, 12, 25, 11, 0), Phase.HOLIDAY),
    ],
)
def test_phase(rules: SimRules, when: datetime, phase: Phase) -> None:
    assert market_status(rules, when).phase is phase


def test_next_open_and_last_close_over_weekend(rules: SimRules) -> None:
    s = market_status(rules, ist(2026, 12, 5, 18, 0))  # Saturday
    assert s.next_open == ist(2026, 12, 7, 9, 15).astimezone(UTC)
    assert s.last_close == ist(2026, 12, 4, 15, 30).astimezone(UTC)
    assert not s.is_live and not s.trading_day


def test_next_open_skips_holiday(rules: SimRules) -> None:
    s = market_status(rules, ist(2026, 12, 24, 16, 30))  # Thu; Fri 25 Dec is a holiday
    assert s.next_open == ist(2026, 12, 28, 9, 15).astimezone(UTC)
    assert s.last_close == ist(2026, 12, 24, 15, 30).astimezone(UTC)


def test_same_day_open_before_session(rules: SimRules) -> None:
    s = market_status(rules, ist(2026, 12, 8, 7, 0))
    assert s.next_open == ist(2026, 12, 8, 9, 15).astimezone(UTC)
    assert s.last_close == ist(2026, 12, 7, 15, 30).astimezone(UTC)


def test_live_during_session_and_utc_output(rules: SimRules) -> None:
    s = market_status(rules, ist(2026, 12, 8, 10, 0))
    assert s.is_live and s.now.tzinfo is UTC


def test_unverified_holiday_list_is_flagged(rules: SimRules) -> None:
    assert market_status(rules, ist(2026, 12, 8, 10, 0)).holiday_list_verified is False


def test_naive_datetime_rejected(rules: SimRules) -> None:
    with pytest.raises(ValueError):
        market_status(rules, datetime(2026, 12, 8, 10, 0))


def test_holiday_in_rules(rules: SimRules) -> None:
    assert date(2026, 12, 25) in rules.holidays.EQ
