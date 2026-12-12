"""Versioned fundamental scoring (profiles in defaults/profiles.toml), red flags, explanations.

Deterministic: the same row, price, profile and date give the same result. The result names the
profile and a hash of its definition, so a stored score can always be traced to its rules.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from functools import cache, cached_property
from importlib import resources
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from retcom_market.fundamentals.metrics import METRICS, Metrics, compute, num

D = Decimal

# Sectors where ROCE, D/E and CFO/PAT do not describe the business (lending is the business):
# knowledge/03-fundamental-analysis/key-ratios.md §H and "Banks: use P/B, ROA ...".
FINANCIAL_SECTORS = frozenset({"banks", "nbfc"})


class FundamentalsError(ValueError):
    pass


class Pillar(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str
    metrics: list[str]
    better: Literal["higher", "lower"]
    cuts: list[list[Decimal]]
    full_if_zero: str | None = None

    @model_validator(mode="after")
    def _check(self) -> Pillar:
        unknown = [m for m in self.metrics if m not in METRICS]
        if unknown:
            raise ValueError(f"pillar {self.name}: unknown metrics {unknown}")
        if len(self.cuts) != len(self.metrics) or len({len(c) for c in self.cuts}) != 1:
            raise ValueError(f"pillar {self.name}: one cut list per metric, all the same length")
        if any(list(c) != sorted(c) for c in self.cuts):
            raise ValueError(f"pillar {self.name}: cut-offs must be ascending")
        return self

    @property
    def max_points(self) -> int:
        return len(self.cuts[0])


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str
    title: str
    status: Literal["authoritative", "deprecated"]
    price: Literal["argument", "row"]
    point_in_time: bool
    out_of: Annotated[int, Field(gt=0)]
    stale_after_days: Annotated[int, Field(gt=0)] | None = None
    red_flags: list[str]
    pillars: list[Pillar]
    hash: str

    @model_validator(mode="after")
    def _check(self) -> Profile:
        unknown = [f for f in self.red_flags if f not in FLAGS]
        if unknown:
            raise ValueError(f"profile {self.name}: unknown red flags {unknown}")
        return self

    @cached_property
    def max_points(self) -> int:
        return sum(p.max_points for p in self.pillars)

    @cached_property
    def needs(self) -> frozenset[str]:
        """Metrics this profile reads (pillars and red flags): the only ones computed."""
        return frozenset(m for p in self.pillars for m in p.metrics) | FLAG_METRICS


@dataclass(frozen=True)
class FundamentalScore:
    profile: str
    profile_hash: str
    total: int
    out_of: int
    pillars: dict[str, int]
    metrics: dict[str, Decimal | None]
    missing: dict[str, str]
    red_flags: tuple[str, ...]
    unchecked_flags: tuple[str, ...]  # inputs absent: neither raised nor cleared
    period_end: str | None
    filed_on: str | None
    stale: bool | None  # None: the profile has no staleness rule
    caveats: tuple[str, ...]
    # Milestone C (FD-3): False when a metric or flag the profile reads had an absent input
    complete: bool = True
    input_status: dict[str, str] = field(default_factory=dict)  # field -> missing|unavailable|...

    def explain(self) -> dict[str, Any]:
        """JSON-ready: every number as a string, every gap with its reason."""
        return {
            "profile": self.profile,
            "profile_hash": self.profile_hash,
            "total": self.total,
            "out_of": self.out_of,
            "pillars": self.pillars,
            "metrics": {k: (None if v is None else str(v)) for k, v in self.metrics.items()},
            "missing": self.missing,
            "red_flags": list(self.red_flags),
            "unchecked_flags": list(self.unchecked_flags),
            "period_end": self.period_end,
            "filed_on": self.filed_on,
            "stale": self.stale,
            "caveats": list(self.caveats),
            "complete": self.complete,
            "input_status": self.input_status,
        }


# Red flags (knowledge/03-fundamental-analysis/earnings-quality-red-flags.md). Each returns True
# (raised), False (cleared) or None (cannot be checked: input missing or ratio undefined).
def _gt(row: Mapping[str, Any], k: str, limit: Decimal) -> bool | None:
    v = num(row, k)
    return None if v is None else v > limit


def _metric_lt(m: Metrics, k: str, limit: Decimal) -> bool | None:
    v = m.values.get(k)
    if v is None:
        # an undefined ratio is a cleared flag where the legacy rules said so (PAT <= 0 is
        # LOSS_MAKING's job; no interest expense means nothing to cover)
        return None if m.missing.get(k, "").startswith("missing input") else False
    return v < limit


def _loss(row: Mapping[str, Any]) -> bool | None:
    pat = num(row, "pat_cr")
    return None if pat is None else pat <= 0


def _auditor(row: Mapping[str, Any]) -> bool | None:
    v = row.get("auditor_qualified")
    return None if v is None else bool(v)


FLAG_METRICS = frozenset({"cfo_pat", "interest_cover"})
FLAGS: dict[str, Callable[[Mapping[str, Any], Metrics], bool | None]] = {
    "PLEDGE_GT_25PCT": lambda r, m: _gt(r, "pledge_pct", D(25)),
    "AUDITOR_QUALIFIED": lambda r, m: _auditor(r),
    "CFO_PAT_LT_0_5": lambda r, m: _metric_lt(m, "cfo_pat", D("0.5")),
    "INTEREST_COVER_LT_1_5": lambda r, m: _metric_lt(m, "interest_cover", D("1.5")),
    "LOSS_MAKING": lambda r, m: _loss(r),
}


# Input status (docs/FUNDAMENTALS.md §"Missing values"). A row may carry ``field_status``
# ({field: status}) and, for import rows, ``missing`` (fields filled with a neutral value).
# Unusable values are read as absent: the metric becomes "missing input", never a 0 or a guess.
UNUSABLE = frozenset({"missing", "unavailable", "invalid"})
UNVERIFIED = "unverified"  # value kept as reported, but it may be a gap (pre-C history files)


def input_status(row: Mapping[str, Any]) -> dict[str, str]:
    st = {str(k): str(v) for k, v in (row.get("field_status") or {}).items()}
    for k in row.get("missing") or ():
        st.setdefault(str(k), "missing")
    return st


def usable(row: Mapping[str, Any]) -> Mapping[str, Any]:
    """The row with every unusable field set to None (the row itself when nothing is marked)."""
    if not row.get("field_status") and not row.get("missing"):
        return row
    bad = [k for k, v in input_status(row).items() if v in UNUSABLE and k in row]
    return {**row, **dict.fromkeys(bad)} if bad else row


@cache
def profiles() -> dict[str, Profile]:
    raw = resources.files("retcom_market.fundamentals").joinpath("defaults/profiles.toml")
    data = tomllib.loads(raw.read_text(encoding="utf-8"))
    out = {}
    for name, body in data.items():
        digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        out[name] = Profile.model_validate({"name": name, "hash": f"sha256:{digest}", **body})
    return out


def profile(name: str) -> Profile:
    try:
        return profiles()[name]
    except KeyError:
        raise FundamentalsError(f"unknown fundamentals profile {name!r}") from None


def _band(x: Decimal | None, cuts: list[Decimal]) -> int:
    return 0 if x is None else sum(1 for c in cuts if x >= c)


def _points(p: Pillar, row: Mapping[str, Any], m: Metrics) -> int:
    if p.full_if_zero is not None and num(row, p.full_if_zero) == 0:
        return p.max_points
    pts = []
    for name, cuts in zip(p.metrics, p.cuts, strict=True):
        x = m.values[name]
        if p.better == "higher":
            pts.append(_band(x, cuts))
        else:
            pts.append(0 if x is None else len(cuts) - _band(x, cuts))
    return sum(pts) // len(pts)


def red_flags(row: Mapping[str, Any], name: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(raised, unchecked) for the profile's flags, in the profile's order."""
    row = usable(row)
    return _flags(profile(name), row, compute(row, None, FLAG_METRICS))


def _flags(
    pr: Profile, row: Mapping[str, Any], m: Metrics
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    raised, unchecked = [], []
    for f in pr.red_flags:
        v = FLAGS[f](row, m)
        if v is None:
            unchecked.append(f)
        elif v:
            raised.append(f)
    return tuple(raised), tuple(unchecked)


def _price(pr: Profile, row: Mapping[str, Any], price: Decimal | None) -> Decimal | None:
    if pr.price == "argument":
        if price is None:
            raise FundamentalsError(f"{pr.name} needs the price on the decision day")
        return price
    if price is not None:
        raise FundamentalsError(f"{pr.name} uses the row's own price; do not pass one")
    return num(row, "price")


def total(row: Mapping[str, Any], name: str, *, price: Decimal | None = None) -> int:
    """Just the total of ``score`` (same rules, no explanation): the backtest hot path."""
    pr = profile(name)
    row = usable(row)
    m = compute(row, _price(pr, row, price), pr.needs)
    return sum(_points(p, row, m) for p in pr.pillars) * pr.out_of // pr.max_points


def score(
    row: Mapping[str, Any],
    name: str,
    *,
    price: Decimal | None = None,
    today: date | None = None,
) -> FundamentalScore:
    """Score one annual row with profile ``name``.

    ``price``: required for profiles with ``price = "argument"`` (the price on the decision day)
    and refused for ``price = "row"`` ones, so a backtest can never mix today's import price in.
    ``today``: needed only for profiles with a staleness rule.
    """
    pr = profile(name)
    status = input_status(row)
    row = usable(row)
    m = compute(row, _price(pr, row, price), pr.needs)
    pillars = {p.name: _points(p, row, m) for p in pr.pillars}
    total = sum(pillars.values()) * pr.out_of // pr.max_points
    raised, unchecked = _flags(pr, row, m)
    period_end = row.get("period_end")
    stale = None
    if pr.stale_after_days is not None:
        if today is None or period_end is None:
            raise FundamentalsError(f"{name} needs today and period_end for its staleness rule")
        stale = (today - date.fromisoformat(str(period_end))).days > pr.stale_after_days
    caveats = []
    if str(row.get("sector", "")).lower() in FINANCIAL_SECTORS:
        caveats.append("FINANCIAL_SECTOR_RATIOS_NOT_MEANINGFUL")
    if not pr.point_in_time:
        caveats.append("NOT_POINT_IN_TIME")
    used = [k for p in pr.pillars for k in p.metrics]
    complete = not unchecked and not any(
        m.missing.get(k, "").startswith("missing input") for k in used
    )
    if not complete:
        caveats.append("INCOMPLETE_INPUTS")
    if UNVERIFIED in status.values():
        caveats.append("UNVERIFIED_INPUTS")
    return FundamentalScore(
        profile=name,
        profile_hash=pr.hash,
        total=total,
        out_of=pr.out_of,
        pillars=pillars,
        metrics={k: m.values[k] for k in dict.fromkeys(used)},
        missing={k: v for k, v in m.missing.items() if k in used},
        red_flags=raised,
        unchecked_flags=unchecked,
        period_end=None if period_end is None else str(period_end),
        filed_on=None if row.get("filed_on") is None else str(row["filed_on"]),
        stale=stale,
        caveats=tuple(caveats),
        complete=complete,
        input_status=status,
    )
