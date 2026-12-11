"""Strategy lifecycle: candidate -> backtested -> paper -> approved -> retired, plus suspended.

docs/agents/ARCHITECTURE.md §5.3 and §6. Every status change is a row update with a note and a
``changes`` log entry; a running version is never edited (a change makes version v+1). Only the
user moves a version to ``paper`` or ``approved`` (``decide``); the engine may only ``suspend``
(drift / auto-pause) and roll back to the last approved version.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from retcom_market.advisor import db
from retcom_market.agents.catalog import meta
from retcom_market.strategies.base import Strategy, check_params

Status = Literal["candidate", "backtested", "paper", "approved", "suspended", "retired"]
STATUSES: tuple[Status, ...] = (
    "candidate",
    "backtested",
    "paper",
    "approved",
    "suspended",
    "retired",
)
# Versions that produce candidates in a run; only "approved" ones can be published by the leader.
TRADING: tuple[Status, ...] = ("approved", "paper")
# The five templates the user approved on 2026-12-07 (PLAN-5-STYLES) start as approved v1; every
# later strategy starts as a candidate and must pass the gates and the user's approval.
BOOTSTRAP_APPROVED = frozenset(
    {"swing_ft", "longterm_ft", "intraday_news", "options_intraday", "options_weekly"}
)
# Allowed moves: (from, to) -> who may make it.
MOVES: dict[tuple[str, str], Literal["engine", "user"]] = {
    ("candidate", "backtested"): "engine",
    ("backtested", "paper"): "user",
    ("paper", "approved"): "user",
    ("paper", "backtested"): "user",
    ("approved", "paper"): "user",
    ("approved", "suspended"): "engine",
    ("paper", "suspended"): "engine",
    ("suspended", "paper"): "user",
    ("suspended", "approved"): "user",
    **{
        (s, "retired"): "user"
        for s in ("candidate", "backtested", "paper", "approved", "suspended")
    },
}


class LifecycleError(ValueError):
    pass


@dataclass(frozen=True)
class Version:
    strategy_id: str
    version: int
    status: str
    params: dict[str, Decimal]


def _log(
    s: Session,
    target: str,
    hypothesis: str,
    before: dict[str, Any],
    after: dict[str, Any],
    status: str,
) -> None:
    s.add(
        db.Change(
            kind="strategy_status",
            target=target[:60],
            hypothesis=hypothesis[:1000],
            before=before,
            after=after,
            status=status,
        )
    )


def versions(s: Session, strategy_id: str) -> list[db.StrategyVersion]:
    return list(
        s.scalars(
            select(db.StrategyVersion)
            .where(db.StrategyVersion.strategy_id == strategy_id)
            .order_by(db.StrategyVersion.version.desc())
        )
    )


def ensure_versions(
    s: Session,
    strat: Strategy,
    adopted: Mapping[str, Decimal] | None = None,
    now: datetime | None = None,
) -> None:
    """Create v1 for a strategy that has no version row yet (logged as a bootstrap change).
    ``adopted``: the params the old live scanner was using, so behaviour does not jump."""
    if versions(s, strat.id):
        return
    m = meta(strat)
    status: Status = "approved" if strat.id in BOOTSTRAP_APPROVED else "candidate"
    params = check_params(strat, dict(adopted or {}))
    s.add(
        db.StrategyVersion(
            strategy_id=strat.id,
            version=1,
            status=status,
            params={k: str(v) for k, v in params.items()},
            metrics={},
            agent=m.agent,
            horizon=m.horizon,
            status_at=now or db.now_utc(),
            status_note="bootstrap: "
            + (
                "user-approved template (PLAN-5-STYLES)"
                if status == "approved"
                else "new strategy, not tested yet"
            ),
        )
    )
    _log(s, f"{strat.id} v1", "bootstrap version", {}, {"status": status}, "applied")
    s.flush()


def trading_versions(s: Session, strat: Strategy) -> list[Version]:
    """Versions that trade now (approved first, then paper), params validated against the
    template. A strategy may run one approved and one paper version side by side."""
    out: list[Version] = []
    for v in versions(s, strat.id):
        if v.status not in TRADING:
            continue
        try:
            p = check_params(strat, {k: Decimal(str(x)) for k, x in (v.params or {}).items()})
        except (ValueError, ArithmeticError):
            continue
        out.append(Version(strat.id, v.version, v.status, p))
    out.sort(key=lambda x: (x.status != "approved", -x.version))
    seen: set[str] = set()
    keep = []
    for x in out:
        if x.status not in seen:
            seen.add(x.status)
            keep.append(x)
    return keep


def approved_version(s: Session, strategy_id: str) -> db.StrategyVersion | None:
    for v in versions(s, strategy_id):
        if v.status == "approved":
            return v
    return None


def move(
    s: Session,
    strategy_id: str,
    version: int,
    to: str,
    *,
    actor: Literal["engine", "user"],
    note: str,
    now: datetime | None = None,
) -> db.StrategyVersion:
    """Change a version's status if the move is allowed for this actor. Promoting a version to
    ``approved`` retires (supersedes) the previous approved one; ``suspended`` rolls back to the
    last version that was approved before it."""
    row = s.get(db.StrategyVersion, (strategy_id, version))
    if row is None:
        raise LifecycleError(f"unknown version {strategy_id} v{version}")
    who = MOVES.get((row.status, to))
    if who is None:
        raise LifecycleError(f"{row.status} -> {to} is not an allowed move")
    if who == "user" and actor != "user":
        raise LifecycleError(f"{row.status} -> {to} needs the user's decision")
    if to == "approved" and actor == "user" and not (row.metrics or {}).get("gate6_passed"):
        raise LifecycleError("Gate 6 (paper results) has not passed for this version")
    before = {"status": row.status}
    now = now or db.now_utc()
    if to == "approved":
        for other in versions(s, strategy_id):
            if other.version != version and other.status == "approved":
                other.status, other.status_at = "retired", now
                other.status_note = f"superseded by v{version}"
    row.status, row.status_at, row.status_note = to, now, note[:300]
    _log(s, f"{strategy_id} v{version}", note, before, {"status": to}, "applied")
    if to == "suspended" and before["status"] == "approved":
        prev = next(
            (
                v
                for v in versions(s, strategy_id)
                if v.version < version
                and v.status == "retired"
                and "superseded" in (v.status_note or "")
            ),
            None,
        )
        if prev is not None:
            prev.status, prev.status_at = "approved", now
            prev.status_note = f"rollback: v{version} suspended"
            _log(
                s,
                f"{strategy_id} v{prev.version}",
                "rollback after suspension",
                {"status": "retired"},
                {"status": "approved"},
                "applied",
            )
    s.flush()
    return row


def new_version(
    s: Session,
    strat: Strategy,
    params: Mapping[str, Decimal],
    *,
    status: Status,
    note: str,
    metrics: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> db.StrategyVersion:
    """Add version v+1 (never edits an existing one)."""
    p = check_params(strat, params)
    last = max((v.version for v in versions(s, strat.id)), default=0)
    m = meta(strat)
    row = db.StrategyVersion(
        strategy_id=strat.id,
        version=last + 1,
        status=status,
        params={k: str(v) for k, v in p.items()},
        metrics=metrics or {},
        agent=m.agent,
        horizon=m.horizon,
        status_at=now or db.now_utc(),
        status_note=note[:300],
    )
    s.add(row)
    _log(
        s, f"{strat.id} v{last + 1}", note, {}, {"status": status, "params": row.params}, "applied"
    )
    s.flush()
    return row
