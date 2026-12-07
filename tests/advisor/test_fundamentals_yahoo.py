"""Yahoo fundamentals -> FundamentalRow: mapping, crore units, lag rule, unknowns, failures."""

from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal
from typing import Any

import pandas as pd
import pytest

from retcom_market.advisor import cli
from retcom_market.advisor.data import fundamentals_yahoo as fy
from retcom_market.advisor.fundamentals import scorecard

D = Decimal
COLS = pd.to_datetime(["2026-03-31", "2025-03-31", "2024-03-31", "2023-03-31"])


def frame(rows: dict[str, list[float | None]]) -> pd.DataFrame:
    return pd.DataFrame(rows, index=COLS).T


def statements(**drop: bool) -> tuple[Any, Any, Any, dict[str, Any]]:
    inc = {
        "Total Revenue": [1.0e12, 9.0e11, 8.0e11, 6.0e11],
        "EBIT": [2.0e11, 1.8e11, 1.6e11, 1.2e11],
        "Net Income": [1.2e11, 1.1e11, 1.0e11, 0.8e11],
        "Interest Expense": [-1.0e10, -1.0e10, -1.0e10, -1.0e10],
        "Diluted EPS": [90.0, 80.0, 70.0, 55.0],
    }
    if drop.get("ebit"):
        inc.pop("EBIT")
    bs = {
        "Total Debt": [3.0e11, 3.0e11, 3.0e11, 3.0e11],
        "Stockholders Equity": [8.0e11, 7.0e11, 6.0e11, 5.0e11],
        "Ordinary Shares Number": [1.35e10, 1.35e10, 1.35e10, 1.35e10],
    }
    cf = {"Operating Cash Flow": [1.5e11, float("nan"), 1.0e11, 0.9e11]}
    info: dict[str, Any] = {
        "sector": "Energy",
        "heldPercentInsiders": 0.5186,
        "currentPrice": 1332.6,
    }
    return frame(inc), frame(bs), frame(cf), info


def test_row_maps_units_and_marks_unknowns() -> None:
    inc, bs, cf, info = statements()
    r = fy.row_from_statements(
        "RELIANCE", inc, bs, cf, info, [date(2026, 4, 24), date(2025, 4, 25)]
    )
    assert r["period_end"] == "2026-03-31" and r["filed_on"] == "2026-04-25"  # results day + 1
    assert D(r["revenue_cr"]) == D(100000) and D(r["interest_cr"]) == D(1000)  # abs, in crore
    assert D(r["shares_cr"]) == D(1350) and D(r["promoter_pct"]) == D("51.86")
    assert D(r["revenue_3y_ago_cr"]) == D(60000) and D(r["eps_3y_ago"]) == D(55)
    assert r["missing"] == ["pledge_pct", "auditor_qualified"] and r["source"] == "yahoo"
    sc = scorecard(cli._fund_model(r), date(2026, 12, 7))  # bookkeeping keys stripped
    assert sc.symbol == "RELIANCE" and 0 <= sc.total <= 25


def test_lag_rule_without_result_dates() -> None:
    assert fy.filed_on(date(2026, 3, 31), []) == date(2026, 5, 31)  # +60 days, +1
    assert fy.filed_on(date(2026, 3, 31), [date(2025, 4, 1), date(2028, 1, 1)]) == date(2026, 5, 31)


def test_missing_core_field_raises() -> None:
    inc, bs, cf, info = statements(ebit=True)
    with pytest.raises(ValueError, match="ebit"):
        fy.row_from_statements("X", inc, bs, cf, info, [])
    with pytest.raises(ValueError, match="price"):
        i2, b2, c2, _ = statements()
        fy.row_from_statements("X", i2, b2, c2, {"sector": "x"}, [])


def test_fetch_reports_failures_per_symbol() -> None:
    def loader(sym: str) -> tuple[Any, Any, Any, dict[str, Any], list[date]]:
        if sym == "BOOM":
            raise ConnectionError("down")
        inc, bs, cf, info = statements(ebit=sym == "NOEBIT")
        return inc, bs, cf, info, []

    got = fy.fetch(["GOOD", "BOOM", "NOEBIT"], loader, pause_s=0)
    assert [r["symbol"] for r in got.rows] == ["GOOD"]
    assert got.failed["BOOM"] == "download_failed:ConnectionError"
    assert got.failed["NOEBIT"].startswith("missing ebit")


def test_merge_keeps_newer_period_and_manual_on_tie() -> None:
    old = {
        "A": {"symbol": "A", "period_end": "2026-03-31", "source": "manual"},
        "B": {"symbol": "B", "period_end": "2025-03-31"},
    }
    new = [
        {"symbol": "A", "period_end": "2026-03-31", "source": "yahoo"},
        {"symbol": "B", "period_end": "2026-03-31", "source": "yahoo"},
        {"symbol": "C", "period_end": "2026-03-31", "source": "yahoo"},
    ]
    got = {r["symbol"]: r for r in cli.merge_fund_rows(old, new)}
    assert got["A"]["source"] == "manual" and got["B"]["source"] == "yahoo" and "C" in got


def test_cli_parser_accepts_fundamentals() -> None:
    a = cli.build_parser().parse_args(["data", "fundamentals", "--symbols", "RELIANCE,TCS"])
    assert isinstance(a, argparse.Namespace) and a.what == "fundamentals"
