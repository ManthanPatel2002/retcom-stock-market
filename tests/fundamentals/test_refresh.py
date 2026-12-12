"""Versioned fundamentals refresh (fundamentals/refresh.py): stage, compare, promote."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from retcom_market.fundamentals import refresh as rf

TODAY = date(2026, 12, 12)
NOW = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)


def row(sym: str, pe: str, filed: str, rev: str = "100") -> dict[str, Any]:
    return {"symbol": sym, "period_end": pe, "filed_on": filed, "revenue_cr": rev, "pat_cr": "10"}


def doc(*rows: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"schema_version": "fundamentals_hist.v2", "source": "yahoo"}
    out["rows"] = {}
    for r in rows:
        out["rows"].setdefault(r["symbol"], []).append(r)
    out["failed"], out["fetched_at"] = {}, NOW.isoformat()
    return out


@pytest.fixture
def live(tmp_path: Path) -> Path:
    p = tmp_path / "fundamentals_hist.json"
    p.write_text(
        json.dumps(
            doc(row("AAA", "2024-03-31", "2024-05-10"), row("BBB", "2024-03-31", "2024-05-02"))
        )
    )
    return p


def test_validation_blocks_bad_downloads() -> None:
    assert rf.validate(doc(row("AAA", "2024-03-31", "2024-05-10")), today=TODAY) == []
    cases = {
        "before period": doc(row("AAA", "2024-03-31", "2024-03-01")),
        "duplicate": doc(
            row("AAA", "2024-03-31", "2024-05-10"), row("AAA", "2024-03-31", "2024-05-11")
        ),
        "not a number": doc(row("AAA", "2024-03-31", "2024-05-10", rev="12x")),
        "unknown field": {**doc(row("AAA", "2024-03-31", "2024-05-10")), "extra": 1},
        "empty": doc(),
    }
    for why, d in cases.items():
        assert rf.validate(d, today=TODAY), why


def test_stage_never_touches_the_live_file(live: Path) -> None:
    before = live.read_bytes()
    new = doc(
        row("AAA", "2024-03-31", "2024-05-10", rev="101"), row("CCC", "2024-03-31", "2024-05-20")
    )
    staged = rf.stage(live, new, today=TODAY)
    assert live.read_bytes() == before and staged.name.startswith("fundamentals_hist.staged.")
    assert rf.stage(live, new, today=TODAY) == staged  # same content, same name
    with pytest.raises(rf.RefreshError):
        rf.stage(live, doc(row("AAA", "2024-03-31", "2024-03-01")), today=TODAY)


def test_a_future_filing_date_is_a_warning_not_a_block(live: Path) -> None:
    # seen on real data: IRFC FY2026 filed_on 2027-01-19 (a scheduled date, not a filing)
    d = doc(row("AAA", "2026-03-31", "2027-01-19"))
    staged = rf.stage(live, d, today=TODAY)
    rep = rf.compare(live, staged, today=TODAY)
    assert rep["valid"] and rep["warnings"]["filed_on_in_future"] == [
        ["AAA", "2026-03-31", "2027-01-19"]
    ]


def test_compare_reports_revisions_losses_and_moved_filing_dates(live: Path) -> None:
    new = doc(
        row("AAA", "2024-03-31", "2024-05-08", rev="100.0"),  # same number, earlier filing
        row("CCC", "2024-03-31", "2024-05-20"),
    )
    rep = rf.compare(live, rf.stage(live, new, today=TODAY), strategies=["fund_x"], today=TODAY)
    assert (
        rep["valid"] and rep["symbols"]["dropped"] == ["BBB"] and rep["symbols"]["new"] == ["CCC"]
    )
    assert rep["rows"] == {
        "added": 1,
        "removed": 1,
        "revised": 1,
        "removed_sample": [["BBB", "2024-03-31"]],
    }
    assert rep["revised_by_field"] == {"filed_on": 1}  # 100 == 100.0: not a revision
    assert rep["filed_on_moved_earlier"] == [["AAA", "2024-03-31", "2024-05-10", "2024-05-08"]]
    assert rep["strategies_reading_fundamentals"] == ["fund_x"]


def test_promote_needs_the_reviewed_hash_and_archives_the_live_file(live: Path) -> None:
    old = live.read_bytes()
    staged = rf.stage(live, doc(row("AAA", "2024-03-31", "2024-05-10", rev="105")), today=TODAY)
    with pytest.raises(rf.RefreshError, match="not the one that was reviewed"):
        rf.promote(live, staged, confirm_sha256="0" * 64, now=NOW)
    assert live.read_bytes() == old
    e = rf.promote(live, staged, confirm_sha256="sha256:" + rf.sha256(staged), now=NOW)
    assert live.read_bytes() == staged.read_bytes()
    assert (live.parent / e["archived_as"]).read_bytes() == old
    log = [json.loads(x) for x in (live.parent / rf.LOG).read_text().splitlines()]
    assert log == [e] and e["from_sha256"] != e["to_sha256"]


def test_a_staged_file_edited_after_review_is_refused(live: Path) -> None:
    staged = rf.stage(live, doc(row("AAA", "2024-03-31", "2024-05-10", rev="105")), today=TODAY)
    reviewed = rf.sha256(staged)
    staged.write_text(staged.read_text().replace("105", "999"))
    with pytest.raises(rf.RefreshError):
        rf.promote(live, staged, confirm_sha256=reviewed, now=NOW)
