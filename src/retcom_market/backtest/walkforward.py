"""Walk-forward windows with purge, and the holdout lock (strategies PLAN §D, §E).

The holdout lock is enforced in code: any data request that reaches the holdout start raises,
unless the caller runs in ``final-validation`` mode, and every such run is written to the ledger.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal

Mode = Literal["research", "final-validation"]


class HoldoutLocked(RuntimeError):
    """Raised when research code asks for data on or after the holdout start."""


@dataclass(frozen=True)
class Window:
    train_start: date
    train_end: date  # inclusive
    test_start: date
    test_end: date  # inclusive

    def as_dict(self) -> dict[str, str]:
        return {k: v.isoformat() for k, v in self.__dict__.items()}


def windows(
    start: date,
    end: date,
    train_days: int,
    test_days: int,
    step_days: int | None = None,
    purge_days: int = 0,
) -> list[Window]:
    """Rolling windows over [start, end]: train, then a ``purge_days`` gap (≥ the max holding
    period, so overlapping trades cannot leak), then test. Steps by ``step_days`` (default: the
    test length, so test windows tile without overlap)."""
    if min(train_days, test_days) < 1 or purge_days < 0:
        raise ValueError("train/test must be ≥ 1 day and purge ≥ 0")
    step = step_days or test_days
    out: list[Window] = []
    t0 = start
    while True:
        tr_end = t0 + timedelta(days=train_days - 1)
        te_start = tr_end + timedelta(days=purge_days + 1)
        te_end = te_start + timedelta(days=test_days - 1)
        if te_end > end:
            break
        out.append(Window(t0, tr_end, te_start, te_end))
        t0 += timedelta(days=step)
    return out


def wfe(in_sample: float | None, out_of_sample: float | None) -> float | None:
    """Walk-forward efficiency = OOS / IS performance; None when IS ≤ 0 or a side is missing."""
    if in_sample is None or out_of_sample is None or in_sample <= 0:
        return None
    return out_of_sample / in_sample


class HoldoutLock:
    def __init__(self, holdout_start: date, ledger: Path | None = None) -> None:
        self.start = holdout_start
        self.ledger = ledger

    def check(
        self, last_day: date, mode: Mode = "research", family: str = "", note: str = ""
    ) -> None:
        """Allow data up to ``last_day``. Research never sees the holdout; a final validation is
        allowed once per family and is always written to the ledger."""
        if last_day < self.start:
            return
        if mode != "final-validation":
            raise HoldoutLocked(f"data from {self.start.isoformat()} is the locked holdout")
        if not family:
            raise ValueError("final validation needs a strategy family")
        if family in self.used_families():
            raise HoldoutLocked(
                f"{family} already used the holdout once; only forward paper data can advance it"
            )
        self._log(
            {
                "family": family,
                "at": datetime.now(UTC).isoformat(),
                "last_day": last_day.isoformat(),
                "note": note[:200],
            }
        )

    def used_families(self) -> set[str]:
        if self.ledger is None or not self.ledger.exists():
            return set()
        out = set()
        for line in self.ledger.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.add(str(json.loads(line).get("family", "")))
        return out

    def _log(self, row: dict[str, str]) -> None:
        if self.ledger is None:
            return
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        with self.ledger.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
