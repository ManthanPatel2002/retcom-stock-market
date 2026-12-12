"""Adjustment status and reconciliation (md/adjustment.py) on synthetic series."""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal as D
from pathlib import Path

from retcom_market.md.adjustment import (
    AdjustmentStatus,
    CorporateAction,
    cache_series,
    compare_vintages,
    reconcile,
)

DAYS = [
    date(2024, 1, 1) + timedelta(days=i)
    for i in range(40)
    if (date(2024, 1, 1) + timedelta(days=i)).weekday() < 5
]


def closes(jump_at: int | None = None, factor: float = 0.5) -> dict[date, float]:
    out = {}
    for i, d in enumerate(DAYS):
        px = 100.0 + (i % 3)
        out[d] = px * factor if jump_at is not None and i >= jump_at else px
    return out


def split(d: date, factor: str = "0.5", sym: str = "ABC") -> CorporateAction:
    return CorporateAction(sym, d, "split", D(factor), "nse_corp_actions_csv", "ca.csv")


def test_without_records_the_status_stays_unknown_and_jumps_are_listed() -> None:
    r = reconcile("ABC", closes(jump_at=10), [])
    assert r["status"] == AdjustmentStatus.UNKNOWN and r["unexplained_jumps"]
    assert "no testable" in r["scope"]


def test_a_jump_matching_the_factor_means_raw_and_no_jump_means_adjusted() -> None:
    raw = reconcile("ABC", closes(jump_at=10), [split(DAYS[10])])
    assert raw["status"] == "raw" and raw["actions"][0]["result"] == "raw_at_action"
    assert raw["unexplained_jumps"] == []  # the jump is explained by the split
    adj = reconcile("ABC", closes(), [split(DAYS[10])])
    assert adj["status"] == "split_adjusted" and "not verified" in adj["scope"]


def test_mixed_evidence_is_partly_adjusted_and_dividends_are_not_used() -> None:
    acts = [
        split(DAYS[10]),
        split(DAYS[20]),
        CorporateAction("ABC", DAYS[5], "dividend", None, "s", "r"),
    ]
    r = reconcile("ABC", closes(jump_at=10), acts)  # raw at the first, flat at the second
    assert r["status"] == AdjustmentStatus.PARTLY_ADJUSTED
    assert [a["result"] for a in r["actions"]] == [
        "not_used",
        "raw_at_action",
        "adjusted_at_action",
    ]


def test_actions_of_other_symbols_and_outside_the_data_are_ignored() -> None:
    r = reconcile("ABC", closes(), [split(DAYS[10], sym="XYZ"), split(date(2020, 1, 1))])
    assert [a["result"] for a in r["actions"]] == ["no_data"] and r["status"] == "unknown"


def test_vintage_comparison_tells_agreement_readjustment_and_wrong_mapping() -> None:
    a = closes()
    assert compare_vintages(a, dict(a))["verdict"] == "identical"
    readj = {d: (v * 2 if i < 12 else v) for i, (d, v) in enumerate(sorted(a.items()))}
    assert compare_vintages(a, readj)["verdict"] == "re_adjusted_between_downloads"
    other = {d: v * 3.7 for d, v in a.items()}
    assert compare_vintages(a, other)["verdict"] == "different_instrument_or_basis"
    one_day = dict(a) | {DAYS[-3]: a[DAYS[-3]] * 1.01}  # the 2026-12-07 pattern
    got = compare_vintages(a, one_day)
    assert got["verdict"] == "differs_on_few_days" and got["differing_days"] == [
        DAYS[-3].isoformat()
    ]
    noisy = {d: v * (1.001 if i % 3 == 0 else 1) for i, (d, v) in enumerate(sorted(a.items()))}
    assert compare_vintages(a, noisy)["verdict"] == "inconsistent"
    assert compare_vintages(a, {})["verdict"] == "no_overlap"


def test_cache_reader_skips_bad_tickers(tmp_path: Path) -> None:
    p = tmp_path / "universe.json"
    bars = [["2024-01-01T18:30:00+00:00", "10", "11", "9", "10.5", 5]]
    p.write_text(
        json.dumps(
            {"data": {"ABC": {"ticker": "angel:NSE:11", "bars": bars}, "BAD": {"ticker": "x"}}}
        )
    )
    got = cache_series(p)
    assert list(got) == ["ABC"] and got["ABC"][:2] == ("NSE", "11")
    assert got["ABC"][2] == {date(2024, 1, 2): 10.5}  # IST session date
