"""Point-in-time selection: a historical decision may only see rows already filed.

Rows carry ``filed_on`` (results date + 1, else the lag rule in advisor/data/fundamentals_yahoo).
Known limitation: Yahoo serves the latest *restated* figures, not the as-first-filed ones, so a
row can still differ from what was public on ``filed_on`` (docs/FUNDAMENTALS.md).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

# An annual row is normally replaced ~425 days after its period end (next year end + 60-day
# SEBI LODR deadline). Proposed cut-off for "stale": 550 days (~18 months) [Strategy]. Off by
# default (None) until approved, so existing backtests reproduce (docs/FUNDAMENTALS.md).
PROPOSED_MAX_AGE_DAYS = 550


def age_days(row: Mapping[str, Any], d: date) -> int:
    """Days from the row's period end to ``d``."""
    return (d - date.fromisoformat(str(row["period_end"]))).days


def as_of(
    rows: Sequence[Mapping[str, Any]], d: date, max_age_days: int | None = None
) -> Mapping[str, Any] | None:
    """The latest row with ``filed_on <= d``; None if nothing was public yet, or (with
    ``max_age_days``) if that row's period ended more than ``max_age_days`` before ``d``."""
    ok = [r for r in rows if r["filed_on"] <= d]
    if not ok:
        return None
    row = max(ok, key=lambda r: r["filed_on"])
    if max_age_days is not None and age_days(row, d) > max_age_days:
        return None
    return row
