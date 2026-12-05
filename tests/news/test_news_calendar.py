from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from conftest import NOW, fixture_bytes

from retcom_market.news.calendar_sync import (
    actuals_from_response,
    compute,
    parse_bls_ics,
)
from retcom_market.news.config import load_manual_calendar
from retcom_market.news.http import FetchError
from retcom_market.news.models import Category, EventStatus, Impact


def test_bls_ics_maps_known_releases_with_utc_and_period():
    events = parse_bls_ics(fixture_bytes("bls.ics"), NOW)
    keys = [(e.event_key, e.scheduled_at, e.period) for e in events]
    assert keys == [
        ("US_CPI", datetime(2026, 12, 10, 13, 30, tzinfo=UTC), "2026-11"),  # 08:30 EST
        ("US_NFP", datetime(2027, 1, 8, 13, 30, tzinfo=UTC), "2026-12"),  # year rollover
        ("US_JOLTS", datetime(2027, 7, 7, 14, 0, tzinfo=UTC), "2027-05"),  # 10:00 EDT, 2-month lag
    ]
    cpi = events[0]
    assert cpi.impact is Impact.HIGH and cpi.category is Category.INFLATION
    assert cpi.status is EventStatus.SCHEDULED and cpi.source == "bls_ics"


def test_bls_ics_skips_unmapped_and_old_events():
    events = parse_bls_ics(fixture_bytes("bls.ics"), NOW)
    assert all(e.scheduled_at.year >= 2026 for e in events)
    assert "Metropolitan" not in " ".join(e.title for e in events)


@pytest.mark.parametrize(
    ("values", "calc", "expected"),
    [
        ({"2026-11": Decimal("330.000"), "2026-10": Decimal("329.010")}, "mom_pct", Decimal("0.3")),
        ({"2026-11": Decimal("100"), "2026-10": Decimal("100")}, "mom_pct", Decimal("0.0")),
        ({"2026-11": Decimal("99.5"), "2026-10": Decimal("100")}, "mom_pct", Decimal("-0.5")),
        (
            {"2026-11": Decimal("100.05"), "2026-10": Decimal("100")},
            "mom_pct",
            Decimal("0.1"),
        ),  # half-up
        ({"2026-11": Decimal("161250"), "2026-10": Decimal("161100")}, "diff", Decimal("150.0")),
        ({"2026-11": Decimal("161000"), "2026-10": Decimal("161100")}, "diff", Decimal("-100.0")),
        ({"2026-11": Decimal("5")}, "diff", None),  # previous month missing
        ({"2026-11": Decimal("5"), "2026-10": Decimal("0")}, "mom_pct", None),  # divide by zero
    ],
)
def test_compute(values, calc, expected):
    assert compute(values, "2026-11", calc) == expected


def test_compute_january_uses_december_of_previous_year():
    values = {"2027-01": Decimal("102"), "2026-12": Decimal("100")}
    assert compute(values, "2027-01", "mom_pct") == Decimal("2.0")


def test_actuals_from_response_updates_matching_events():
    pending = [
        (1, "US_CPI", NOW, "2026-11"),
        (2, "US_NFP", NOW, "2026-11"),
        (3, "US_PPI", NOW, "2026-11"),  # series not in response
        (4, "US_CPI", NOW, "2026-12"),  # not released yet
    ]
    updates = actuals_from_response(fixture_bytes("bls_api.json"), pending)
    assert [(u.event_id, u.actual, u.previous) for u in updates] == [
        (1, Decimal("0.3"), Decimal("0.4")),
        (2, Decimal("150.0"), Decimal("100.0")),
    ]


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b'{"status":"REQUEST_NOT_PROCESSED"}',
        b'{"status":"REQUEST_SUCCEEDED","Results":{"series":[{"seriesID":"X","data":[{"year":"20x6","period":"M01","value":"1"}]}]}}',
    ],
)
def test_actuals_rejects_bad_responses(body):
    with pytest.raises(FetchError):
        actuals_from_response(body, [(1, "US_CPI", NOW, "2026-11")])


def test_packaged_manual_calendar_is_valid():
    events = load_manual_calendar()
    assert any(e.event_key == "US_FOMC" for e in events)
    assert all(e.scheduled_at.tzinfo is not None for e in events)
    released = [e for e in events if e.status is EventStatus.RELEASED]
    assert all(e.actual is not None for e in released)
    fomc_dec = next(e for e in events if e.event_key == "US_FOMC")
    assert fomc_dec.scheduled_at == datetime(2026, 12, 9, 19, 0, tzinfo=UTC)  # 00:30 IST 10 Dec


def test_manual_calendar_rejects_naive_time_and_float_values(tmp_path: Path):
    bad_time = tmp_path / "a.toml"
    bad_time.write_text(
        '[[events]]\nevent_key="X_Y"\ntitle="t t"\ncountry="IN"\ncategory="growth"\nimpact="low"\n'
        'scheduled_at=2027-01-01T10:00:00\nsource_url="https://a.example.com/x"\n'
    )
    with pytest.raises(ValueError):
        load_manual_calendar(bad_time)
    bad_value = tmp_path / "b.toml"
    bad_value.write_text(
        '[[events]]\nevent_key="X_Y"\ntitle="t t"\ncountry="IN"\ncategory="growth"\nimpact="low"\n'
        'scheduled_at=2027-01-01T10:00:00+05:30\nsource_url="https://a.example.com/x"\nactual=6.5\n'
    )
    with pytest.raises(ValueError):
        load_manual_calendar(bad_value)
