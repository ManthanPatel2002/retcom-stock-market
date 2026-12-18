"""B-01: the legacy ``strategies scan`` only runs trading lifecycle versions (approved, paper)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from retcom_market.advisor import store
from retcom_market.agents import lifecycle
from retcom_market.strategies import live
from retcom_market.strategies.templates import REGISTRY
from tests.agents.lifecycle_helpers import approve


@pytest.fixture
def s(tmp_path: Any) -> Any:
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as sess:
        yield sess


def _plan(s: Any, *ids: str) -> dict[str, live.ScanPlan]:
    return {p.strategy.id: p for p in live.scan_plan(s, [REGISTRY[i] for i in ids])}


def test_no_version_row_is_never_scanned_and_none_is_created(s: Any) -> None:
    p = _plan(s, "swing_ft")["swing_ft"]
    assert p.params is None and p.why == "lifecycle:no_version"
    assert lifecycle.versions(s, "swing_ft") == []


def test_retired_and_candidate_versions_are_skipped(s: Any) -> None:
    lifecycle.ensure_versions(s, REGISTRY["swing_ft"])  # bootstrap → paper
    lifecycle.move(s, "swing_ft", 1, "retired", actor="user", note="test")
    lifecycle.ensure_versions(s, REGISTRY["tech_52wk_breakout"])  # bootstrap → candidate
    plan = _plan(s, "swing_ft", "tech_52wk_breakout")
    assert plan["swing_ft"].params is None and plan["swing_ft"].why == "lifecycle:retired"
    assert plan["tech_52wk_breakout"].params is None
    assert plan["tech_52wk_breakout"].why == "lifecycle:candidate"


def test_paper_and_approved_versions_run_with_their_own_params(s: Any) -> None:
    lifecycle.ensure_versions(s, REGISTRY["longterm_ft"])
    lifecycle.ensure_versions(s, REGISTRY["intraday_news"])
    approve(s, "intraday_news")
    plan = _plan(s, "longterm_ft", "intraday_news")
    assert plan["longterm_ft"].source == "version:1:paper"
    assert plan["intraday_news"].source == "version:1:approved"
    stored = lifecycle.versions(s, "longterm_ft")[0].params
    assert plan["longterm_ft"].params == {k: Decimal(v) for k, v in stored.items()}
