"""Milestone C, FD-3: a value the source did not report is never read as 0.

Covers the loader (Yahoo statements -> rows), the engine (status-aware scoring), the strategy and
advisor gates (fail closed), old files and old import snapshots, and the staleness cut-off.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

from retcom_market import fundamentals as fe
from retcom_market.advisor import cli
from retcom_market.advisor.data import fundamentals_yahoo as fy
from retcom_market.strategies import data as sdata
from retcom_market.strategies import factors as fx

D = Decimal
COLS = pd.to_datetime(["2026-03-31", "2025-03-31", "2024-03-31", "2023-03-31"])
DATES = [date(2026, 4, 24), date(2025, 4, 25)]
NAN = float("nan")


def _frame(rows: dict[str, list[float]]) -> pd.DataFrame:
    return pd.DataFrame(rows, index=COLS).T


def _statements(
    debt: list[float] | None, interest: list[float] | None
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    inc: dict[str, list[float]] = {
        "Total Revenue": [1.0e12, 9.0e11, 8.0e11, 6.0e11],
        "EBIT": [2.0e11, 1.8e11, 1.6e11, 1.2e11],
        "Net Income": [1.2e11, 1.1e11, 1.0e11, 0.8e11],
        "Diluted EPS": [90.0, 80.0, 70.0, 55.0],
    }
    if interest is not None:
        inc["Interest Expense"] = interest
    bs: dict[str, list[float]] = {
        "Stockholders Equity": [8.0e11, 7.0e11, 6.0e11, 5.0e11],
        "Ordinary Shares Number": [1.35e10] * 4,
    }
    if debt is not None:
        bs["Total Debt"] = debt
    cf = {"Operating Cash Flow": [1.5e11, 1.4e11, 1.0e11, 0.9e11]}
    info = {"sector": "Energy", "heldPercentInsiders": 0.5, "currentPrice": 1332.6}
    return _frame(inc), _frame(bs), _frame(cf), info


INTEREST = [-1.0e10] * 4


# ── loader ────────────────────────────────────────────────────────────────────────────────────
def test_history_rows_keep_missing_debt_as_none_and_real_zero_as_zero() -> None:
    inc, bs, cf, _ = _statements([0.0, NAN, -5.0e9, 3.0e11], INTEREST)
    rows = {r["period_end"]: r for r in fy.history_rows("X", inc, bs, cf, DATES)}
    zero, gap, bad, ok = (rows[k] for k in ("2026-03-31", "2025-03-31", "2024-03-31", "2023-03-31"))
    assert D(zero["total_debt_cr"]) == 0 and "total_debt_cr" not in zero["field_status"]
    assert gap["total_debt_cr"] is None and gap["field_status"]["total_debt_cr"] == "missing"
    assert bad["total_debt_cr"] is None and bad["field_status"]["total_debt_cr"] == "invalid"
    assert D(ok["total_debt_cr"]) == D(30000) and ok["source"] == "yahoo"
    # the oldest column has no prior year in the statement window: unavailable, not missing
    assert ok["field_status"]["revenue_prev_cr"] == "unavailable"


def test_history_rows_missing_interest_line_is_none() -> None:
    inc, bs, cf, _ = _statements([3.0e11] * 4, None)
    for r in fy.history_rows("X", inc, bs, cf, DATES):
        assert r["interest_cr"] is None and r["field_status"]["interest_cr"] == "missing"


def test_filed_on_basis_flags_a_late_results_date() -> None:
    inc, bs, cf, _ = _statements([3.0e11] * 4, INTEREST)
    rows = {r["period_end"]: r for r in fy.history_rows("X", inc, bs, cf, [date(2025, 2, 1)])}
    assert rows["2026-03-31"]["filed_on_basis"] == "lag_rule"
    assert rows["2024-03-31"]["filed_on_basis"] == "results_date_late"  # 307 days > 60


def test_import_row_lists_missing_debt_and_interest() -> None:
    inc, bs, cf, info = _statements(None, None)
    r = fy.row_from_statements("X", inc, bs, cf, info, DATES)
    assert r["total_debt_cr"] is None and r["interest_cr"] is None
    assert r["field_status"] == {"total_debt_cr": "missing", "interest_cr": "missing"}
    assert {"pledge_pct", "auditor_qualified", "total_debt_cr", "interest_cr"} <= set(r["missing"])
    assert r["filed_on_basis"] == "results_date"


def test_import_row_reports_a_real_zero_debt_as_zero() -> None:
    inc, bs, cf, info = _statements([0.0] * 4, [0.0] * 4)
    r = fy.row_from_statements("X", inc, bs, cf, info, DATES)
    assert D(r["total_debt_cr"]) == 0 and D(r["interest_cr"]) == 0 and r["field_status"] == {}


# ── engine ────────────────────────────────────────────────────────────────────────────────────
ROW: dict[str, Any] = {
    "period_end": "2026-03-31",
    "filed_on": "2026-05-10",
    "revenue_cr": "1000",
    "revenue_prev_cr": "800",
    "ebit_cr": "220",
    "pat_cr": "150",
    "cfo_cr": "180",
    "equity_cr": "700",
    "total_debt_cr": "350",
    "interest_cr": "20",
    "shares_cr": "10",
}


def test_valid_inputs_score_exactly_as_before() -> None:
    plain = fe.score(ROW, "factor_v1", price=D(250))
    marked = fe.score({**ROW, "field_status": {}}, "factor_v1", price=D(250))
    assert marked.total == plain.total and marked.pillars == plain.pillars
    assert plain.complete and marked.complete and "INCOMPLETE_INPUTS" not in plain.caveats


def test_missing_debt_excludes_its_metrics_and_marks_the_score_incomplete() -> None:
    gap = {**ROW, "total_debt_cr": None, "field_status": {"total_debt_cr": "missing"}}
    r = fe.score(gap, "factor_v1", price=D(250))
    assert r.metrics["roce_pct"] is None and r.metrics["debt_equity"] is None
    assert r.missing["debt_equity"] == "missing input: total_debt_cr"
    assert r.pillars["balance_sheet"] == 0  # never the full points a real zero would get
    assert not r.complete and "INCOMPLETE_INPUTS" in r.caveats
    assert r.input_status == {"total_debt_cr": "missing"}
    assert fe.total(gap, "factor_v1", price=D(250)) == r.total


def test_genuine_zero_debt_still_gets_full_balance_sheet_points() -> None:
    debt_free = {**ROW, "total_debt_cr": "0"}
    r = fe.score(debt_free, "factor_v1", price=D(250))
    assert r.pillars["balance_sheet"] == 4 and r.complete


def test_a_value_marked_unusable_is_read_as_absent() -> None:
    # an import row stores a neutral fill next to its status: the status wins
    filled = {**ROW, "total_debt_cr": "0", "field_status": {"total_debt_cr": "invalid"}}
    r = fe.score(filled, "factor_v1", price=D(250))
    assert r.pillars["balance_sheet"] == 0 and not r.complete


def test_unverified_legacy_zero_scores_as_reported_with_a_caveat() -> None:
    legacy = {**ROW, "total_debt_cr": "0", "field_status": {"total_debt_cr": "unverified"}}
    r = fe.score(legacy, "factor_v1", price=D(250))
    assert r.total == fe.score({**ROW, "total_debt_cr": "0"}, "factor_v1", price=D(250)).total
    assert r.complete and "UNVERIFIED_INPUTS" in r.caveats


def test_missing_interest_fails_the_strategy_gate_closed() -> None:
    gap = {**ROW, "interest_cr": None, "field_status": {"interest_cr": "missing"}}
    assert fx.red_flags(gap) == ["UNCHECKED:INTEREST_COVER_LT_1_5"]
    ok, why = fx.passes_fundamentals({"X": gap}, "X", D(250), D(0))
    assert not ok and "UNCHECKED:INTEREST_COVER_LT_1_5" in why
    # a real zero interest expense leaves nothing to cover: the flag is cleared
    assert fx.red_flags({**ROW, "interest_cr": "0"}) == []


# ── advisor scorecard (import rows, old snapshots) ─────────────────────────────────────────────
def _import_row(**over: Any) -> dict[str, Any]:
    inc, bs, cf, info = _statements([3.0e11] * 4, INTEREST)
    return {**fy.row_from_statements("X", inc, bs, cf, info, DATES), **over}


def test_neutral_pledge_and_auditor_fills_are_unknown_not_cleared() -> None:
    sc = cli._fund_card(_import_row(), date(2026, 12, 12))
    assert {"PLEDGE_GT_25PCT", "AUDITOR_QUALIFIED"} <= set(sc.unchecked_flags)
    assert not sc.complete
    assert sc.blocking_flags == ()  # never in the Yahoo feed: shown as unknown, not blocking


def test_missing_interest_blocks_in_the_advisor_check() -> None:
    row = _import_row(interest_cr=None, field_status={"interest_cr": "missing"})
    row["missing"] = [*row["missing"], "interest_cr"]
    sc = cli._fund_card(row, date(2026, 12, 12))
    assert "UNCHECKED:INTEREST_COVER_LT_1_5" in sc.blocking_flags


def test_old_import_snapshot_rows_still_load() -> None:
    # pre-C rows: no field_status, neutral 0 fills listed only in ``missing``
    old = _import_row(revenue_3y_ago_cr="0", eps_3y_ago="0")
    old.pop("field_status")
    old.pop("filed_on_basis")
    old["missing"] = ["pledge_pct", "auditor_qualified", "revenue_3y_ago_cr", "eps_3y_ago"]
    sc = cli._fund_card(old, date(2026, 12, 12))
    assert sc.input_status["revenue_3y_ago_cr"] == "missing" and sc.scores["growth"] == 0


# ── history files: old (v1) and new (v2), staleness ───────────────────────────────────────────
def _write(path: Path, rows: list[dict[str, Any]], schema: str | None) -> None:
    body: dict[str, Any] = {"source": "yahoo", "rows": {"X": rows}, "failed": {}}
    if schema:
        body["schema_version"] = schema
    path.write_text(json.dumps(body), encoding="utf-8")


def test_v1_file_zeros_are_unverified_by_default_and_missing_on_request(tmp_path: Path) -> None:
    f = tmp_path / sdata.FUND_FILE
    _write(f, [{**ROW, "total_debt_cr": "0.00", "interest_cr": "3.08"}], None)
    kept = sdata.load_fundamentals(f)["X"][0]
    assert kept["total_debt_cr"] == "0.00"
    assert kept["field_status"]["total_debt_cr"] == "unverified"
    assert "interest_cr" not in kept["field_status"]
    gap = sdata.load_fundamentals(f, "missing")["X"][0]
    assert gap["total_debt_cr"] is None and gap["field_status"]["total_debt_cr"] == "missing"
    ident = sdata.fundamentals_identity(f)
    assert (
        ident["schema_version"] == sdata.LEGACY_FUND_SCHEMA
        and ident["legacy_zero"] == "as_reported"
    )
    assert ident["sha256"].startswith("sha256:")


def test_v2_file_zero_is_a_real_zero(tmp_path: Path) -> None:
    f = tmp_path / sdata.FUND_FILE
    _write(f, [{**ROW, "total_debt_cr": "0.00", "field_status": {}}], sdata.FUND_SCHEMA)
    row = sdata.load_fundamentals(f, "missing")["X"][0]  # the legacy policy does not apply
    assert row["total_debt_cr"] == "0.00" and row["field_status"] == {}
    assert sdata.fundamentals_identity(f)["legacy_zero"] is None


def test_archive_keeps_the_previous_file_by_hash(tmp_path: Path) -> None:
    f = tmp_path / sdata.FUND_FILE
    assert sdata.archive_fundamentals(f) is None
    _write(f, [ROW], None)
    kept = sdata.archive_fundamentals(f)
    assert kept is not None and kept.read_bytes() == f.read_bytes() and kept != f
    assert sdata.archive_fundamentals(f) == kept  # idempotent


def test_stale_row_is_dropped_only_with_a_max_age() -> None:
    rows = [{**ROW, "period_end": "2023-03-31", "filed_on": date(2023, 5, 10)}]
    d = date(2025, 1, 1)  # 642 days after the period end
    assert fe.as_of(rows, d) is not None  # default: pre-C behaviour (reproducible)
    assert fe.as_of(rows, d, max_age_days=550) is None
    assert fe.as_of(rows, date(2024, 6, 1), max_age_days=550) is not None


def test_live_scans_never_credit_an_unverifiable_zero() -> None:
    """Every dataset built for a decision made now uses the strict legacy policy; backtests keep
    the reproducible default (their reports record which one was used)."""
    import ast

    src = Path(sdata.__file__).resolve().parents[1]
    live = {
        "strategies/__main__.py": "cmd_scan",
        "agents/livesource.py": "_ensure",
        "agents/replay.py": "__init__",
    }
    assert sdata.LIVE_LEGACY_ZERO == "missing"
    for rel, fn in live.items():
        tree = ast.parse((src / rel).read_text(encoding="utf-8"))
        body = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == fn)
        calls = [
            c
            for c in ast.walk(body)
            if isinstance(c, ast.Call)
            and isinstance(c.func, ast.Attribute)
            and c.func.attr == "build"
        ]
        assert calls, rel
        for c in calls:
            kw = {k.arg: ast.unparse(k.value) for k in c.keywords}
            assert kw.get("legacy_zero") == "sdata.LIVE_LEGACY_ZERO", rel
