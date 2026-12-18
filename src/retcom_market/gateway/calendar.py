"""Exchange-holiday status: which years we hold, which are verified against the official NSE
circular, and whether the two copies agree.

The NSE equity list lives in two rule files (``sim/defaults/paper_rules.toml [holidays].EQ`` and
``advisor/defaults/rules.toml [holidays].dates``); both loaders stay as they are. A year is
"verified" only when listed in ``EQ_VERIFIED_YEARS``, which is set after checking the circular
(knowledge ``23-financial-data/data-engineering.md`` §3: calendars are [Uncertain] until then).
Scheduled outputs for a day in an unverified year carry ``CALENDAR_UNVERIFIED``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from retcom_market.advisor.rules import Rules
from retcom_market.sim.rules import SimRules

CALENDAR_UNVERIFIED = "calendar unverified"


@dataclass(frozen=True)
class CalendarStatus:
    years: tuple[int, ...]  # years with at least one listed holiday
    verified_years: tuple[int, ...]
    only_in_sim: tuple[date, ...]
    only_in_advisor: tuple[date, ...]

    @property
    def consistent(self) -> bool:
        return not self.only_in_sim and not self.only_in_advisor

    def label(self, day: date) -> str | None:
        """None when the day's year is verified and both copies agree, else the warning."""
        if self.consistent and day.year in self.verified_years:
            return None
        return CALENDAR_UNVERIFIED

    def as_dict(self) -> dict[str, object]:
        return {
            "years": list(self.years),
            "verified_years": list(self.verified_years),
            "consistent": self.consistent,
            "only_in_sim": [d.isoformat() for d in self.only_in_sim],
            "only_in_advisor": [d.isoformat() for d in self.only_in_advisor],
        }


def calendar_status(sim: SimRules, adv: Rules) -> CalendarStatus:
    a, b = set(sim.holidays.EQ), set(adv.holidays.dates)
    return CalendarStatus(
        years=tuple(sorted({d.year for d in a | b})),
        verified_years=tuple(sorted(sim.holidays.EQ_VERIFIED_YEARS)),
        only_in_sim=tuple(sorted(a - b)),
        only_in_advisor=tuple(sorted(b - a)),
    )
