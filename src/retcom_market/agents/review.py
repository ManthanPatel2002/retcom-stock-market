"""Daily per-agent review loop (ARCHITECTURE §6, PLAN Phase 4).

For every version that trades on paper (``paper`` or ``approved``):
- collect its closed paper trades since it entered that status (agent book: published or not,
  winners and losers alike, net of charges and slippage);
- ``paper`` versions: score Gate 6 against the backtest and store it in ``metrics`` (only the
  user can then approve);
- ``approved``/``paper`` versions: drift check; with ``apply`` the engine suspends a drifting
  version (approved ones roll back to the previous approved version). Every move is a logged
  ``strategy_status`` change, reversible by the user.

Nothing here edits parameters: new parameters only arrive as new ``candidate`` versions.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from retcom_market.advisor import db
from retcom_market.agents import gates, lifecycle
from retcom_market.agents.catalog import agent_for
from retcom_market.strategies.templates import REGISTRY

D = Decimal


def paper_results(
    s: Session, strategy_id: str, version: int, since: datetime | None
) -> list[Decimal]:
    q = (
        select(db.PaperTrade.r_multiple)
        .join(db.Recommendation, db.PaperTrade.rec_id == db.Recommendation.id)
        .where(
            db.Recommendation.strategy_id == strategy_id,
            db.Recommendation.strategy_version == version,
            db.PaperTrade.net_pnl.is_not(None),
            db.PaperTrade.r_multiple.is_not(None),
        )
        .order_by(db.PaperTrade.exit_at)
    )
    if since is not None:
        q = q.where(db.PaperTrade.exit_at >= since)
    return [D(str(r)) for r in s.scalars(q).all() if r is not None]


def _backtest_e(v: db.StrategyVersion) -> Decimal | None:
    oos = (v.metrics or {}).get("out_of_sample") or {}
    e = oos.get("expectancy_r")
    return None if e is None else D(str(e))


def review(s: Session, now: datetime, apply: bool = False) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for sid in REGISTRY:
        for v in lifecycle.versions(s, sid):
            if v.status not in lifecycle.TRADING:
                continue
            since = v.status_at
            rs = paper_results(s, sid, v.version, since)
            days = max(0, (now - since).days) if since else 0
            bt = _backtest_e(v)
            row: dict[str, Any] = {
                "strategy_id": sid,
                "agent": agent_for(sid),
                "version": v.version,
                "status": v.status,
                "paper_trades": len(rs),
                "paper_days": days,
                "backtest_expectancy_r": None if bt is None else str(bt),
            }
            if v.status == "paper":
                g6 = gates.gate6(rs, days, bt)
                m = dict(v.metrics or {})
                m["gate6"] = {
                    "passed": g6.passed,
                    "reasons": list(g6.reasons),
                    "paper": g6.paper,
                    "at": now.isoformat(),
                }
                m["gate6_passed"] = g6.passed
                v.metrics = m
                row["gate6"] = m["gate6"]
            why = gates.drifted(rs, bt)
            row["drift"] = why
            if why and apply:
                lifecycle.move(
                    s,
                    sid,
                    v.version,
                    "suspended",
                    actor="engine",
                    note=f"drift: {why}"[:300],
                    now=now,
                )
                row["action"] = "suspended"
            elif why:
                row["action"] = "would suspend (dry run)"
            rows.append(row)
    s.flush()
    return {
        "as_of": now.isoformat(),
        "applied": apply,
        "items": rows,
        "note": "Gate 6 results wait for your approval; drift suspends automatically only with "
        "--apply and is logged for rollback.",
    }
