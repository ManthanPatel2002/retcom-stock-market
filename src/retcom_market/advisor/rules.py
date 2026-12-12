"""Dated advisor rules: lot sizes, expiry days, sessions, holidays, repo-rate changes.

Values come from ``defaults/rules.toml`` (each row cites its knowledge file). Lookups are
point-in-time: the row with the latest ``effective_from`` on or before the trade date wins.

Charges and broker fees are NOT here: the single source is the simulator's dated rules
(``sim/defaults/paper_rules.toml``), reached through ``Rules.sim`` and used by ``advisor.costs``.
"""

from __future__ import annotations

import tomllib
from datetime import date, time, timedelta
from decimal import Decimal
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from retcom_market.sim.rules import SimRules
from retcom_market.sim.rules import load_rules as load_sim_rules


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Lot(_Strict):
    symbol: str
    lot: Annotated[int, Field(gt=0, le=100_000)]
    effective_from: date
    source: str


class Expiry(_Strict):
    exchange: str
    weekly_underlying: str
    weekday: Annotated[int, Field(ge=0, le=4)]
    effective_from: date
    source: str


class Sessions(_Strict):
    source: str
    open: time
    close: time
    intraday_no_new_after: time
    intraday_flat_by: time


class Holidays(_Strict):
    dates: tuple[date, ...] = ()


class RepoChange(_Strict):
    date: date
    repo_pct: Annotated[Decimal, Field(ge=0, le=20)]
    change_bp: Annotated[int, Field(ge=-500, le=500)]
    source: str


class Rules(_Strict):
    lots: tuple[Lot, ...]
    expiry: tuple[Expiry, ...]
    sessions: Sessions
    holidays: Holidays
    repo_changes: tuple[RepoChange, ...] = ()
    _sim: SimRules | None = PrivateAttr(default=None)

    @property
    def sim(self) -> SimRules:
        """Charges, broker fees and fill parameters: the paper engine's dated rules (one source)."""
        if self._sim is None:
            self._sim = load_sim_rules()
        return self._sim

    def macro_regime(self, day: date) -> str:
        recent = [r for r in self.repo_changes if day - timedelta(days=183) <= r.date <= day]
        if not recent:
            return "neutral" if self.repo_changes else "unknown"
        if any(r.change_bp > 0 for r in recent):
            return "tightening"
        return "easing" if any(r.change_bp < 0 for r in recent) else "neutral"

    def lot_size(self, symbol: str, day: date) -> int:
        rows = [x for x in self.lots if x.symbol == symbol.upper() and x.effective_from <= day]
        return _latest(rows, f"lot size {symbol}", day).lot

    def is_trading_day(self, day: date) -> bool:
        return day.weekday() < 5 and day not in self.holidays.dates

    def holidays_known(self) -> bool:
        return bool(self.holidays.dates)

    def previous_trading_day(self, day: date) -> date:
        d = day - timedelta(days=1)
        while not self.is_trading_day(d):
            d -= timedelta(days=1)
        return d

    def weekly_expiry(self, underlying: str, on_or_after: date) -> date:
        rows = [
            e
            for e in self.expiry
            if e.weekly_underlying == underlying.upper() and e.effective_from <= on_or_after
        ]
        rule = _latest(rows, f"weekly expiry {underlying}", on_or_after)
        first = on_or_after + timedelta(days=(rule.weekday - on_or_after.weekday()) % 7)
        for week in range(3):
            d = first + timedelta(days=7 * week)
            while not self.is_trading_day(d):  # holiday -> previous trading day
                d -= timedelta(days=1)
            if d >= on_or_after:
                return d
        raise RuleNotFoundError(f"no weekly expiry found for {underlying}")


class RuleNotFoundError(LookupError):
    pass


def _latest[T: Lot | Expiry](rows: list[T], what: str, day: date) -> T:
    if not rows:
        raise RuleNotFoundError(f"no {what} rule effective on {day.isoformat()}")
    return max(rows, key=lambda r: r.effective_from)


def load_rules(path: Path | None = None, sim: SimRules | None = None) -> Rules:
    raw = (
        path.read_text(encoding="utf-8")
        if path
        else resources.files("retcom_market.advisor").joinpath("defaults/rules.toml").read_text()
    )
    rules = Rules.model_validate(tomllib.loads(raw))
    rules._sim = sim
    return rules


@lru_cache
def default_rules() -> Rules:
    return load_rules()
