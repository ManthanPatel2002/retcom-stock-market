"""Per-category freshness and point-in-time status of a fundamentals row (Milestone D).

Read-only assessment for audits. The policy in ``defaults/freshness.toml`` is *proposed*: no
scoring, backtest or live scan applies it (docs/FUNDAMENTALS.md §6). Staleness counts from the
period end; availability comes from ``filed_on`` and how it was found (``filed_on_basis``).
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from functools import cache
from importlib import resources
from typing import Any, Literal

Freshness = Literal[
    "fresh", "stale", "not_reported", "not_in_dataset", "not_yet_filed", "not_applicable"
]
# A row is point-in-time *verified* only with an exchange filing timestamp. None of ours are.
PIT = {
    "results_date": "vendor_results_date",
    "results_date_late": "vendor_date_late",
    "lag_rule": "lag_rule_estimate",
}


@dataclass(frozen=True)
class Category:
    name: str
    fields: tuple[str, ...]
    reference: str
    max_age_days: int | None
    basis: str
    in_dataset: bool


@dataclass(frozen=True)
class Policy:
    version: str
    status: str
    hash: str
    categories: tuple[Category, ...]


@cache
def policy() -> Policy:
    raw = resources.files("retcom_market.fundamentals").joinpath("defaults/freshness.toml")
    data = tomllib.loads(raw.read_text(encoding="utf-8"))
    digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    cats = tuple(
        Category(
            name=name,
            fields=tuple(body.get("fields", ())),
            reference=str(body["reference"]),
            max_age_days=body.get("max_age_days"),
            basis=str(body["basis"]),
            in_dataset=bool(body["in_dataset"]),
        )
        for name, body in sorted(data["categories"].items())
    )
    if data["status"] != "proposed":
        raise ValueError("freshness policy: only a 'proposed' policy exists (not wired in)")
    return Policy(str(data["version"]), str(data["status"]), f"sha256:{digest}", cats)


def pit_status(row: Mapping[str, Any]) -> str:
    """How trustworthy ``filed_on`` is. Rows from pre-Milestone-C files have no basis."""
    return PIT.get(str(row.get("filed_on_basis")), "unknown")


def assess(row: Mapping[str, Any], d: date, pol: Policy | None = None) -> dict[str, Freshness]:
    """Freshness of each category of ``row`` for a decision on ``d``."""
    pol = pol or policy()
    filed = row.get("filed_on")
    filed_d = filed if isinstance(filed, date) else date.fromisoformat(str(filed))
    age = (d - date.fromisoformat(str(row["period_end"]))).days
    out: dict[str, Freshness] = {}
    for c in pol.categories:
        if not c.in_dataset:
            out[c.name] = "not_in_dataset"
        elif c.reference != "period_end" or c.max_age_days is None:
            out[c.name] = "not_applicable"
        elif filed_d > d:
            out[c.name] = "not_yet_filed"
        elif not any(row.get(f) is not None for f in c.fields):
            out[c.name] = "not_reported"
        else:
            out[c.name] = "stale" if age > c.max_age_days else "fresh"
    return out
