"""Daily review: Gate 6 on paper versions, drift suspends (and rolls back) only with apply."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select

from retcom_market.advisor import db, store
from retcom_market.agents import lifecycle, review
from retcom_market.strategies.templates import REGISTRY

from .lifecycle_helpers import PASSED_EVIDENCE, approve

D = Decimal
NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


@pytest.fixture
def s(tmp_path):  # type: ignore[no-untyped-def]
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as sess:
        yield sess


def trades(s: Any, sid: str, version: int, rs: list[str], start: datetime) -> None:
    rid = store.new_run(s, "eod", start)
    for i, r in enumerate(rs):
        rec_id = f"00000000-0000-0000-0000-{version:04d}{i:08d}"
        s.add(
            db.Recommendation(
                id=rec_id,
                run_id=rid,
                strategy_id=sid,
                strategy_version=version,
                timeframe="swing",
                symbol="ABC",
                exchange="NSE",
                segment="delivery",
                side="buy",
                entry_type="stop",
                entry=D(100),
                stop_loss=D(95),
                targets=[],
                quantity=10,
                lots=0,
                lot_size=1,
                reward_risk=D(2),
                costs_est_inr=D(20),
                risk_inr=D(50),
                risk_pct=D("0.1"),
                confidence_score=D(60),
                confidence_band="medium",
                valid_until=start + timedelta(days=3),
                status="closed",
                record={},
                phase="closed",
                created_at=start,
                agent="fundtech-trader",
                horizon="swing",
            )
        )
        s.flush()
        s.add(
            db.PaperTrade(
                rec_id=rec_id,
                entry_at=start,
                entry_price=D(100),
                qty_closed=10,
                exit_at=start + timedelta(days=i % 20 + 1),
                net_pnl=D(str(r)) * 50,
                r_multiple=D(r),
            )
        )
    s.flush()


def test_gate6_scored_on_paper_version(s: Any) -> None:
    strat = REGISTRY["swing_ft"]
    lifecycle.ensure_versions(s, strat)
    v2 = lifecycle.new_version(
        s, strat, {}, status="paper", note="v2", now=NOW - timedelta(days=40)
    )
    v2.metrics = {"out_of_sample": {"expectancy_r": "0.16"}}
    trades(s, "swing_ft", v2.version, ["0.5"] * 20 + ["-0.3"] * 15, NOW - timedelta(days=35))
    out = review.review(s, NOW)
    row = next(x for x in out["items"] if x["version"] == v2.version)
    assert row["paper_trades"] == 35 and row["gate6"]["passed"], row
    assert v2.metrics["gate6_passed"] is True
    # Gate 6 alone does not approve: the backtest gates must have passed too.
    with pytest.raises(lifecycle.LifecycleError, match="backtest gates"):
        lifecycle.move(s, "swing_ft", v2.version, "approved", actor="user", note="promote")
    v2.metrics = {**v2.metrics, "passed_backtest_gates": True}
    row = lifecycle.move(s, "swing_ft", v2.version, "approved", actor="user", note="promote")
    ev = row.metrics["approval"]
    assert ev["strategy_version"] == v2.version and ev["gate6"]["passed"]
    log = s.scalars(select(db.Change).where(db.Change.target == f"swing_ft v{v2.version}")).all()
    assert log[-1].after["evidence"]["out_of_sample"] == {"expectancy_r": "0.16"}


def test_drift_suspends_only_with_apply_and_rolls_back(s: Any) -> None:
    strat = REGISTRY["swing_ft"]
    lifecycle.ensure_versions(s, strat)
    approve(s, "swing_ft", 1)  # v1 approved with evidence, so a rollback target exists
    v2 = lifecycle.new_version(
        s, strat, {}, status="paper", note="v2", now=NOW - timedelta(days=60)
    )
    v2.metrics = {**PASSED_EVIDENCE, "out_of_sample": {"expectancy_r": "0.3"}}
    lifecycle.move(
        s,
        "swing_ft",
        v2.version,
        "approved",
        actor="user",
        note="promote",
        now=NOW - timedelta(days=50),
    )
    trades(s, "swing_ft", v2.version, ["-0.5"] * 15 + ["0.4"] * 10, NOW - timedelta(days=45))
    dry = review.review(s, NOW)
    row = next(x for x in dry["items"] if x["version"] == v2.version)
    assert row["drift"] and row["action"].startswith("would")
    assert v2.status == "approved"
    review.review(s, NOW, apply=True)
    st = {v.version: v.status for v in lifecycle.versions(s, "swing_ft")}
    assert st == {1: "approved", 2: "suspended"}  # rolled back to v1, logged
