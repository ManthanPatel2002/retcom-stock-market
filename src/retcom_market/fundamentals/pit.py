"""Point-in-time selection: a historical decision may only see rows already filed.

Rows carry ``filed_on`` (results date + 1, else the lag rule in advisor/data/fundamentals_yahoo).
Known limitation: Yahoo serves the latest *restated* figures, not the as-first-filed ones, so a
row can still differ from what was public on ``filed_on`` (docs/FUNDAMENTALS.md).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any


def as_of(rows: Sequence[Mapping[str, Any]], d: date) -> Mapping[str, Any] | None:
    """The latest row with ``filed_on <= d``; None if nothing was public yet."""
    ok = [r for r in rows if r["filed_on"] <= d]
    return max(ok, key=lambda r: r["filed_on"]) if ok else None
