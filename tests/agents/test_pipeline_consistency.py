"""Milestone B consistency checks: the consensus path, the direct paths and the lifecycle agree.

Every path ends in ``advisor.store.submit``, which re-runs lifecycle eligibility and the risk
engine, so nothing a consensus decision, a retry, a stale run or a missing agent report does can
put an idea in front of the user without those checks.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select

from retcom_market.advisor import db
from retcom_market.agents import lifecycle, service

from .lifecycle_helpers import approve
from .test_service_pipeline import CFG, NOW, REG, Fake, R, s, setup_run, sig

__all__ = ["s"]  # fixture


def _recs(s: Any, rid: str) -> list[db.Recommendation]:
    return list(s.scalars(select(db.Recommendation).where(db.Recommendation.run_id == rid)))


def _approved_run(s: Any, symbol: str = "ABC") -> str:
    lifecycle.ensure_versions(s, REG["swing_ft"])
    approve(s, "swing_ft")
    rid = setup_run(s)
    service.scan(s, Fake({"swing_ft": [sig(symbol)]}), "fundtech-trader", "swing", rid)
    return rid


def test_risk_vetoed_candidate_is_not_reintroduced_by_consensus(s: Any) -> None:
    rid = _approved_run(s)
    tight = CFG.model_copy(update={"stop_max_atr": CFG.stop_min_atr})  # every stop too wide
    assert [d.final for d in service.run_consensus(s, rid)] == ["buy"]
    out = service.submit(s, rid, tight, R, NOW)
    assert out["published"] == [] and out["vetoed"]
    assert "STOP_DISTANCE_OUT_OF_ATR_BAND" in out["vetoed"][0]["reasons"]
    # the leader re-runs consensus and submits again: the vetoed idea does not come back
    service.run_consensus(s, rid)
    again = service.submit(s, rid, CFG, R, NOW)
    assert again["published"] == [] and _recs(s, rid) == []


def test_missing_agent_reports_do_not_bypass_validation(s: Any) -> None:
    """An LLM run that timed out saves no reports; the decision still goes through store.submit."""
    rid = _approved_run(s)
    assert service._latest_reports(s, rid) == {}
    service.run_consensus(s, rid)
    tight = CFG.model_copy(update={"stop_max_atr": CFG.stop_min_atr})
    out = service.submit(s, rid, tight, R, NOW)
    assert out["published"] == [] and _recs(s, rid) == []


def test_resubmitting_a_run_creates_no_duplicates(s: Any) -> None:
    rid = _approved_run(s)
    service.run_consensus(s, rid)
    first = service.submit(s, rid, CFG, R, NOW)
    assert len(first["published"]) == 1
    n = s.scalar(select(func.count()).select_from(db.Recommendation))
    service.submit(s, rid, CFG, R, NOW)  # retry of `consensus submit`
    service.run_consensus(s, rid)  # and of `consensus run`
    service.submit(s, rid, CFG, R, NOW)
    assert s.scalar(select(func.count()).select_from(db.Recommendation)) == n


def test_version_suspended_after_scan_is_blocked_at_submit(s: Any) -> None:
    rid = _approved_run(s)
    service.run_consensus(s, rid)
    lifecycle.move(s, "swing_ft", 1, "suspended", actor="engine", note="drift")
    out = service.submit(s, rid, CFG, R, NOW)
    assert out["published"] == []
    assert out["vetoed"][0]["reasons"] == ["LIFECYCLE_NOT_TRADING:suspended"]
    assert all(not r.published for r in _recs(s, rid))


def test_version_unvalidated_after_scan_never_shows_as_validated(s: Any) -> None:
    """e.g. migration 0007 moves an unevidenced approval back to paper between scan and submit."""
    rid = _approved_run(s)
    service.run_consensus(s, rid)
    row = next(v for v in lifecycle.versions(s, "swing_ft") if v.version == 1)
    row.status = "paper"
    s.flush()
    out = service.submit(s, rid, CFG, R, NOW)
    assert out["published"] == []
    assert out["vetoed"][0]["reasons"] == ["LIFECYCLE_NOT_VALIDATED_FOR_LEADER_BOOK"]
    for r in _recs(s, rid):
        assert not r.published
        assert r.record["computed"]["lifecycle"]["validation"] == "unvalidated"
