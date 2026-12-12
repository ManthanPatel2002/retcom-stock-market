"""Test helper: approve a strategy version the only legal way, through ``lifecycle.move`` with
full recorded evidence (backtest gates + Gate 6 + out-of-sample result + provenance)."""

from __future__ import annotations

from typing import Any

from retcom_market.agents import lifecycle
from retcom_market.sim.rules import provenance

PASSED_EVIDENCE: dict[str, Any] = {
    "passed_backtest_gates": True,
    "gate6_passed": True,
    "gate6": {"passed": True, "reasons": [], "paper": {"n": 35}},
    "out_of_sample": {"n": 60, "expectancy_r": 0.25, "profit_factor": 1.6},
    "data_range": {
        "develop": ["2020-07-01", "2023-06-30"],
        "validate": ["2023-07-01", "2024-11-30"],
    },
    "provenance": provenance(),
}


def approve(s: Any, strategy_id: str, version: int = 1, **metrics: Any) -> Any:
    row = next(v for v in lifecycle.versions(s, strategy_id) if v.version == version)
    row.metrics = {**(row.metrics or {}), **PASSED_EVIDENCE, **metrics}
    return lifecycle.move(s, strategy_id, version, "approved", actor="user", note="test approval")
