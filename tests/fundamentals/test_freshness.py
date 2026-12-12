"""Proposed per-category freshness policy (fundamentals/freshness.py): the rules, the
point-in-time labels, and that nothing outside the audit applies it (it is not approved)."""

from __future__ import annotations

import ast
import hashlib
import json
from datetime import date
from pathlib import Path

import retcom_market
from retcom_market.fundamentals import freshness
from retcom_market.strategies import data as sdata

ROW = {
    "symbol": "TEST",
    "period_end": "2024-03-31",
    "filed_on": date(2024, 5, 10),
    "revenue_cr": "100",
    "pat_cr": "10",
    "ebit_cr": "15",
    "interest_cr": "1",
    "equity_cr": "50",
    "total_debt_cr": "5",
    "shares_cr": "1",
    "cfo_cr": None,
}


def test_policy_is_proposed_versioned_and_hashed() -> None:
    p = freshness.policy()
    assert (p.version, p.status) == ("fundamentals-freshness.v1", "proposed")
    assert p.hash.startswith("sha256:") and len(p.hash) == 71
    names = {c.name for c in p.categories}
    assert {"annual_statements", "balance_sheet", "cash_flow", "shareholding", "auditor"} <= names
    assert all(c.basis for c in p.categories)  # every limit says why


def test_fresh_until_the_category_limit_then_stale() -> None:
    annual = next(c for c in freshness.policy().categories if c.name == "annual_statements")
    assert annual.max_age_days == 455
    end = date(2024, 3, 31)
    on_limit = date.fromordinal(end.toordinal() + 455)
    assert freshness.assess(ROW, on_limit)["annual_statements"] == "fresh"
    assert (
        freshness.assess(ROW, date.fromordinal(on_limit.toordinal() + 1))["annual_statements"]
        == "stale"
    )


def test_missing_values_are_not_reported_never_fresh() -> None:
    got = freshness.assess(ROW, date(2024, 6, 1))
    assert got["cash_flow"] == "not_reported"  # cfo is None
    assert got["shareholding"] == "not_in_dataset" and got["auditor"] == "not_in_dataset"
    assert got["market_derived"] == "not_in_dataset"


def test_a_row_is_not_judged_before_it_was_filed() -> None:
    assert set(freshness.assess(ROW, date(2024, 5, 9)).values()) >= {"not_yet_filed"}


def test_point_in_time_labels_never_claim_verified() -> None:
    assert freshness.pit_status(ROW) == "unknown"  # pre-C rows carry no basis
    assert freshness.pit_status({"filed_on_basis": "results_date"}) == "vendor_results_date"
    assert freshness.pit_status({"filed_on_basis": "lag_rule"}) == "lag_rule_estimate"
    assert "verified" not in freshness.PIT.values()


def test_policy_is_not_wired_into_scoring_backtests_or_live_scans() -> None:
    root = Path(retcom_market.__file__).parent
    users = []
    for f in root.rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.ImportFrom)
                and node.module == "retcom_market.fundamentals"
                and any(a.name == "freshness" for a in node.names)
            ):
                users.append(f.relative_to(root).as_posix())
    # data.py: the read-only freshness_audit; evaluate.py: records the version as not applied
    assert sorted(users) == ["strategies/data.py", "strategies/evaluate.py"]
    src = (root / "strategies" / "data.py").read_text(encoding="utf-8")
    body = src.split("def load_fundamentals", 1)[1].split("\ndef ", 1)[0]
    assert "freshness" not in body
    calls = [
        f.relative_to(root).as_posix()
        for f in root.rglob("*.py")
        if "freshness.assess(" in f.read_text(encoding="utf-8")
    ]
    assert calls == ["strategies/data.py"]  # only the audit ever applies the policy
    ev = (root / "strategies" / "evaluate.py").read_text(encoding="utf-8")
    assert '"applied": False' in ev


def test_freshness_audit_reads_only_and_reports_not_point_in_time(tmp_path: Path) -> None:
    rows = [
        {**ROW, "filed_on": "2024-05-10"},
        {**ROW, "period_end": "2025-03-31", "filed_on": "2025-05-31"},
    ]
    p = tmp_path / "fundamentals_hist.json"
    p.write_text(json.dumps({"rows": {"TEST": rows}}), encoding="utf-8")
    before = hashlib.sha256(p.read_bytes()).hexdigest()
    rep = sdata.freshness_audit(p, date(2026, 12, 12))
    assert hashlib.sha256(p.read_bytes()).hexdigest() == before
    assert rep["point_in_time"]["verified_rows"] == 0
    assert rep["point_in_time"]["inferred_lag_rule_rows"] == 1  # 2025-03-31 + 61 days
    by_date = {d["date"]: d for d in rep["dates"]}
    assert by_date["2026-07-01"]["stale_by_category"].get("annual_statements") == 1
