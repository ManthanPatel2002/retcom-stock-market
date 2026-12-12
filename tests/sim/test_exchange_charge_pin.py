"""Exchange charge rows are pinned (Milestone B, F-17): they change only by adding a dated row.

See the note above ``[[charges]]`` in sim/defaults/paper_rules.toml for the evidence. Whatever the
split between transaction charge and IPFT, NSE's total per crore must stay the published total.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from retcom_market.sim.rules import EXCHANGE_CHARGE_RATE_FROM, cost_basis, load_rules

D = Decimal
PINNED = {  # key -> (NSE-side exch, ipft), the rows effective on 2026-12-12
    "eq_delivery": ("NSE", D("0.000030699"), D("0.000000001")),
    "eq_intraday": ("NSE", D("0.000030699"), D("0.000000001")),
    "fut": ("NFO", D("0.000018299"), D("0.000000001")),
    "opt": ("NFO", D("0.000355299"), D("0.000000001")),
}
TOTAL = {  # transaction charge + IPFT under the 2024-10-01 split (0.00297% + 0.0001% etc.)
    "eq_delivery": D("0.0000307"),
    "eq_intraday": D("0.0000307"),
    "fut": D("0.0000183"),
    "opt": D("0.0003553"),
}


@pytest.mark.parametrize("key", list(PINNED))
def test_exchange_rows_are_pinned(key: str) -> None:
    rules = load_rules()
    for day in (date(2021, 1, 4), date(2024, 10, 1), date(2026, 12, 12)):
        row = rules.charge_row(key, day)
        exch, rate, ipft = PINNED[key]
        assert (row.exch[exch], row.ipft) == (rate, ipft), (key, day)
        assert row.exch[exch] + row.ipft == TOTAL[key]


def test_rows_before_october_2024_are_a_documented_approximation() -> None:
    """There is no pre-2024-10-01 row yet: history uses today's total (see the rules note)."""
    rules = load_rules()
    early = rules.charge_row("eq_delivery", date(2021, 1, 4))
    assert early.effective_from == date(2020, 7, 1)
    assert early.exch["NSE"] == rules.charge_row("eq_delivery", date(2026, 12, 12)).exch["NSE"]


def test_backtests_disclose_the_historical_cost_approximation() -> None:
    """Milestone C: every report counts the trades costed with today's rate for an earlier
    period, so an old-period result never looks exactly costed."""
    old = cost_basis([date(2023, 5, 2), date(2024, 9, 30), date(2024, 10, 1)])
    assert old["trades_before_rate_date"] == 2 and old["approximate"] is True
    assert "not verified" in str(old["status"]) and "FA/73061" in str(old["evidence_needed"])
    new = cost_basis([EXCHANGE_CHARGE_RATE_FROM, date(2026, 12, 11)])
    assert new["trades_before_rate_date"] == 0 and new["approximate"] is False
    # the disclosure date is the start of the documented rate row
    rules = load_rules()
    assert rules.charge_row("eq_delivery", EXCHANGE_CHARGE_RATE_FROM).exch["NSE"] > 0
