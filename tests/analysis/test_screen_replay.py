"""Point-in-time replay of the long-term screen (analysis/screen_replay.py): the screen sees no
later bars or filings, holding periods stay inside the window, costs are paid, the holdout is
locked (one recorded read in final mode), and an unrankable window says so."""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from retcom_market.analysis import screen, screen_replay
from retcom_market.backtest.walkforward import HoldoutLock, HoldoutLocked
from retcom_market.strategies import engine
from retcom_market.strategies.factors import ist_day
from tests.analysis.test_replay import bars
from tests.analysis.test_review_screen import BURN, GOOD, LOSS, WEAK

START = date(2021, 1, 4)
N = 1300  # weekdays to late 2025


def _px(f: Any) -> list[Any]:
    return [b.__class__(b.ts, b.open, b.high, b.low, b.close, 2_000_000) for b in bars(N, START, f)]


def _back(rows: list[dict[str, Any]], years: int, sym: str | None = None) -> list[dict[str, Any]]:
    """The same results filed ``years`` earlier (4 filings are needed for the growth rules)."""
    out = []
    for r in rows:
        y = int(r["period_end"][:4]) - years
        out.append(
            {
                **r,
                "symbol": sym or r["symbol"],
                "period_end": f"{y}{r['period_end'][4:]}",
                "filed_on": r["filed_on"].replace(year=r["filed_on"].year - years),
            }
        )
    return out


def dataset(years_back: int = 2) -> engine.Dataset:
    stocks = {
        "GOOD": _px(lambda i: 200 + i * 0.15 + 4 * math.sin(i / 7)),
        "WEAK": _px(lambda i: 260 - i * 0.05 + 3 * math.sin(i / 5)),
        "LOSS": _px(lambda i: 220 + 2 * math.sin(i / 4)),
        "BURN": _px(lambda i: 210 + i * 0.02),
        "FLAT": _px(lambda i: 250),
    }
    fund = {
        "GOOD": _back(GOOD, years_back),
        "WEAK": _back(WEAK, years_back),
        "LOSS": _back(LOSS, years_back),
        "BURN": _back(BURN, years_back),
        "FLAT": _back(GOOD, years_back, "FLAT"),
    }
    nifty = bars(N, START, lambda i: 15000 + i * 6 + 120 * math.sin(i / 9))
    return engine.Dataset(stocks, {"NIFTY": nifty}, fundamentals=fund)


@pytest.fixture(scope="module")
def rep() -> dict[str, Any]:
    return screen_replay.run(dataset(), date(2023, 7, 1), date(2024, 11, 29), horizon=60)


def test_holding_periods_stay_inside_the_window_and_pay_costs(rep: dict[str, Any]) -> None:
    assert rep["measurable"] and rep["picks"] > 0 and rep["mode"] == "research"
    for o in rep["outcomes"]:
        assert o["rebalance"] < o["entry_day"] <= o["exit_day"] <= "2024-11-29"
    flat = [o for o in rep["outcomes"] if o["symbol"] == "FLAT"]
    assert flat and all(o["net_return"] < 0 for o in flat)  # same price in and out: costs only
    skipped = [p for p in rep["rebalances"] if "skipped" in p]
    assert [p["rebalance"] for p in skipped] == ["2024-10-01"]  # would hold past the end
    first = rep["rebalances"][0]
    assert first["rebalance"] == "2023-07-03" and first["ranked"] > 0 and first["excluded"] == 1
    assert rep["excess_vs_nifty"]["n"] == rep["picks"] and rep["beat_nifty"]["hit_rate_ci95"]
    assert rep["calibration"] == [] and "not measurable" in rep["calibration_note"]
    assert any("survivorship" in x for x in rep["limits"])


def test_the_screen_sees_no_later_bars(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[date, date, date]] = []
    real = screen.run

    def spy(rows: Any, bars_by: Any, idx: Any, today: date, **kw: Any) -> Any:
        last = max(ist_day(b) for bs in bars_by.values() for b in bs)
        seen.append((today, last, ist_day(idx[-1])))
        return real(rows, bars_by, idx, today, **kw)

    monkeypatch.setattr(screen_replay.screen, "run", spy)
    screen_replay.run(dataset(), date(2023, 7, 1), date(2024, 11, 29), horizon=60)
    assert seen and all(last <= today and idx <= today for today, last, idx in seen)


def test_unrankable_window_is_reported_not_measurable() -> None:
    # filed as in the test fixtures (FY2022 on): at most 3 filings before 2024-12 -> nothing ranked
    r = screen_replay.run(dataset(0), date(2023, 7, 1), date(2024, 11, 29), horizon=40)
    assert all(p.get("ranked", 0) == 0 for p in r["rebalances"])
    assert not r["measurable"] and r["picks"] == 0 and "not measurable" in r["note"]
    assert r["beat_nifty"] is None and r["net_return"] == {"n": 0}


def test_holdout_is_locked_and_read_once(tmp_path: Path) -> None:
    data = dataset()
    with pytest.raises(HoldoutLocked):
        screen_replay.run(data, date(2025, 7, 1), date(2025, 10, 31), horizon=40)
    ledger = tmp_path / "holdout.jsonl"
    lock = HoldoutLock(engine.HOLDOUT_START, ledger)
    r = screen_replay.run(
        data, date(2025, 7, 1), date(2025, 10, 31), horizon=40, lock=lock, final=True
    )
    assert r["mode"].startswith("final") and r["picks"] > 0
    assert json.loads(ledger.read_text())["family"] == "screen_replay"
    with pytest.raises(HoldoutLocked):
        screen_replay.run(
            data, date(2025, 7, 1), date(2025, 10, 31), horizon=40, lock=lock, final=True
        )


def test_cli_checks_the_holdout_before_loading_data(tmp_path: Path) -> None:
    missing = str(tmp_path / "no-data")
    base = ["--data-dir", missing, "--universe-file", missing, "--out", str(tmp_path / "o.json")]
    with pytest.raises(SystemExit):
        screen_replay.main([*base, "--start", "2025-01-01", "--end", "2025-06-30", "--final"])
    # the universe file is read before the check; a research run into the holdout must still
    # fail on the lock, never on reading bars
    uni = tmp_path / "u.json"
    uni.write_text(json.dumps([["NIFTY", "NSE", "99926000", True]]))
    args = ["--data-dir", missing, "--universe-file", str(uni), "--out", str(tmp_path / "o.json")]
    with pytest.raises(HoldoutLocked):
        screen_replay.main([*args, "--start", "2025-01-01", "--end", "2025-06-30"])
