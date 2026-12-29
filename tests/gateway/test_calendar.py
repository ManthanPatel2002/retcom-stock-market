"""Holiday-list drift check and the verified/unverified label."""

from __future__ import annotations

from datetime import date

from retcom_market.advisor.rules import default_rules
from retcom_market.gateway.calendar import CALENDAR_UNVERIFIED, calendar_status
from retcom_market.sim.rules import load_rules


def test_the_two_shipped_holiday_lists_agree() -> None:
    st = calendar_status(load_rules(), default_rules())
    assert st.consistent, st.as_dict()
    assert 2026 in st.years


def test_unverified_years_are_labelled() -> None:
    st = calendar_status(load_rules(), default_rules())
    assert st.label(date(2026, 12, 18)) == (
        None if 2026 in st.verified_years else CALENDAR_UNVERIFIED
    )
    assert st.label(date(2027, 1, 4)) is None  # checked against NSE/CMTR/78111
    assert st.label(date(2028, 1, 4)) == CALENDAR_UNVERIFIED  # 2028 list not published yet


def test_drift_between_copies_is_reported() -> None:
    sim = load_rules()
    sim2 = sim.model_copy(
        update={
            "holidays": sim.holidays.model_copy(
                update={"EQ": (*sim.holidays.EQ, date(2026, 11, 10)), "EQ_VERIFIED_YEARS": (2026,)}
            )
        }
    )
    st = calendar_status(sim2, default_rules())
    assert not st.consistent and st.only_in_sim == (date(2026, 11, 10),)
    assert st.label(date(2026, 12, 18)) == CALENDAR_UNVERIFIED  # verified year, but copies differ
