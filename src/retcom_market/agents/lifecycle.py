"""Strategy lifecycle: candidate -> backtested -> paper -> approved -> retired, plus suspended.

docs/agents/ARCHITECTURE.md §5.3 and §6. Every status change is a row update with a note and a
``changes`` log entry; a running version is never edited (a change makes version v+1). Only the
user moves a version to ``paper`` or ``approved`` (``decide``); the engine may only ``suspend``
(drift / auto-pause) and roll back to the last approved version.

``paper`` means **unvalidated**: the version may collect paper results (own, labelled accounts;
policy ``[paper_unvalidated]`` in gates.toml) but has not passed the promotion gates. Only
``approved`` is validated, and approval needs recorded evidence: backtest gates passed AND Gate 6
(paper results) passed, plus the data range and the simulator/rules versions that produced them.
Nothing starts approved: the five bootstrap templates start in ``paper`` (M1, 2026-12-12).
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
# Paper versions of one strategy that may run side by side: the current one and one challenger.
MAX_PAPER = 2
# Only these statuses count as validated (passed the gates with recorded evidence).
VALIDATED: tuple[Status, ...] = ("approved",)
# The five templates the user chose on 2026-12-07 (PLAN-5-STYLES) start as PAPER v1 (unvalidated:
# no gate has passed yet); every later strategy starts as a candidate. None starts approved.
BOOTSTRAP_PAPER = frozenset(
    {"swing_ft", "longterm_ft", "intraday_news", "options_intraday", "options_weekly"}
)
# Allowed moves: (from, to) -> who may make it.
MOVES: dict[tuple[str, str], Literal["engine", "user"]] = {
    ("candidate", "backtested"): "engine",
    # an unproven paper trial: only by the user; it stays "unvalidated" until every gate passes
    ("candidate", "paper"): "user",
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


def is_validated(status: str) -> bool:
    return status in VALIDATED


def validation_label(status: str) -> Literal["validated", "unvalidated", "not_trading"]:
    """How a version's results may be presented: only ``approved`` results are validated."""
    if status in VALIDATED:
        return "validated"
    return "unvalidated" if status in TRADING else "not_trading"


@dataclass(frozen=True)
class TradeEligibility:
    allowed: bool
    status: str  # version status, or "unregistered" (legacy setup with no version row)
    validation: Literal["validated", "unvalidated", "not_trading"]
    reason: str = ""


def unvalidated_paper_allowed(cfg: Mapping[str, Any] | None = None) -> bool:
    from retcom_market.agents import gates

    pol = (cfg if cfg is not None else gates.load()).get("paper_unvalidated", {})
    return bool(pol.get("allow_paper_trading", False))  # missing config fails closed


def trade_eligibility(
    s: Session, strategy_id: str, version: int, cfg: Mapping[str, Any] | None = None
) -> TradeEligibility:
    """May an idea from this strategy version be recorded and paper traded, and how is it labelled?

    approved -> validated. paper (or a legacy setup with no version row) -> unvalidated, only if
    ``[paper_unvalidated] allow_paper_trading``. Every other status never trades, not even on paper.
    """
    row = s.get(db.StrategyVersion, (strategy_id, version))
    status = row.status if row is not None else "unregistered"
    if status in VALIDATED:
        return TradeEligibility(True, status, "validated")
    if status in ("paper", "unregistered"):
        if unvalidated_paper_allowed(cfg):
            return TradeEligibility(True, status, "unvalidated")
        return TradeEligibility(
            False, status, "unvalidated", "LIFECYCLE_UNVALIDATED_PAPER_DISABLED"
        )
    return TradeEligibility(False, status, "not_trading", f"LIFECYCLE_NOT_TRADING:{status}")


def approval_evidence(row: db.StrategyVersion) -> dict[str, Any]:
    """The recorded evidence an approval needs (gates.toml; ARCHITECTURE §5.4). Raises
    ``LifecycleError`` listing every missing or failed item. Thresholds are never relaxed here."""
    m = dict(row.metrics or {})
    missing: list[str] = []
    if m.get("passed_backtest_gates") is not True:
        missing.append("backtest gates 2-5 have not passed for this version")
    if m.get("gate6_passed") is not True:
        missing.append("Gate 6 (paper results) has not passed for this version")
    oos = m.get("out_of_sample") or {}
    if not oos:
        missing.append("no out-of-sample backtest result is recorded")
    if missing:
        raise LifecycleError("cannot approve: " + "; ".join(missing))
    return {
        "strategy_version": row.version,
        "params": dict(row.params or {}),
        "backtest_gates": {
            k: m.get(k)
            for k in ("passed_backtest_gates", "gate2_in_sample", "gate3_out_of_sample")
            if k in m
        },
        "out_of_sample": oos,
        "gate6": m.get("gate6") or {"passed": True},
        "data_range": m.get("data_range") or m.get("split") or {},
        "provenance": m.get("provenance") or {},
    }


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
    status: Status = "paper" if strat.id in BOOTSTRAP_PAPER else "candidate"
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
                "template chosen for paper trials (PLAN-5-STYLES); UNVALIDATED, no gate passed"
                if status == "paper"
                else "new strategy, not tested yet"
            ),
        )
    )
    _log(s, f"{strat.id} v1", "bootstrap version", {}, {"status": status}, "applied")
    s.flush()


def trading_versions(s: Session, strat: Strategy) -> list[Version]:
    """Versions that trade now (approved first, then paper), params validated against the
    template. A strategy may run one approved version and ``MAX_PAPER`` paper versions side by
    side: the lowest-numbered (current) one and the newest challenger."""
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
    approved = [x for x in out if x.status == "approved"][:1]
    paper = [x for x in out if x.status == "paper"]  # newest first
    if len(paper) > MAX_PAPER:
        paper = [*paper[: MAX_PAPER - 1], paper[-1]]
    return approved + paper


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
    evidence: dict[str, Any] = {}
    if to == "paper" and row.status != "approved":
        busy = [v.version for v in versions(s, strategy_id) if v.status == "paper"]
        if len(busy) >= MAX_PAPER:
            raise LifecycleError(
                f"{strategy_id} already runs {len(busy)} versions on paper: retire one first"
            )
    if to == "approved":
        evidence = approval_evidence(row)  # raises when a gate is missing or failed
    before = {"status": row.status}
    now = now or db.now_utc()
    if to == "approved":
        for other in versions(s, strategy_id):
            if other.version != version and other.status == "approved":
                other.status, other.status_at = "retired", now
                other.status_note = f"superseded by v{version}"
    row.status, row.status_at, row.status_note = to, now, note[:300]
    after: dict[str, Any] = {"status": to, "actor": actor}
    if evidence:
        after["evidence"] = evidence
        row.metrics = {**(row.metrics or {}), "approval": evidence}
    _log(s, f"{strategy_id} v{version}", note, before, after, "applied")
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
