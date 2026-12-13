"""Point-in-time replay of the chat's entry plan (analysis/replay.py): runs through the shared
engine, sees no future bars, cannot reach the holdout, is never a registered strategy, and
reports the evaluation metrics with their uncertainty."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.rules import load_rules
from retcom_market.analysis import replay
from retcom_market.backtest.walkforward import HoldoutLocked
from retcom_market.strategies import engine
from retcom_market.strategies.base import Context, Params, Signal
from retcom_market.strategies.templates import REGISTRY

D = Decimal
IST = ZoneInfo("Asia/Kolkata")


def bars(n: int, start: date, f: Any, vol: int = 600_000) -> list[Bar]:
    """Weekday bars; ``f(i)`` gives the close, with a high/low band of 1.2% around it."""
    out: list[Bar] = []
    d = start
    while len(out) < n:
        if d.weekday() < 5:
            c = D(str(round(f(len(out)), 2)))
            ts = datetime.combine(d, time(0, 0), IST).astimezone(UTC)
            band = (c * D("0.012")).quantize(D("0.01"))
            o = D(str(round(f(max(0, len(out) - 1)), 2)))
            out.append(Bar(ts, o, max(o, c) + band, min(o, c) - band, c, vol))
        d += timedelta(days=1)
    return out


def trend_with_pullbacks(i: int) -> float:
    return 400 + i * 0.6 + 18 * math.sin(i / 6)


def dataset(tail: Any = None) -> engine.Dataset:
    start = date(2021, 1, 4)
    stocks = {
        "UPCO": bars(560, start, tail or trend_with_pullbacks),
        "FLATCO": bars(560, start, lambda i: 300 + 4 * math.sin(i / 5)),
    }
    nifty = bars(560, start, lambda i: 15000 + i * 8 + 150 * math.sin(i / 9))
    vix = bars(560, start, lambda i: 14)
    return engine.Dataset(stocks, {"NIFTY": nifty, "INDIAVIX": vix})


class Recording(replay.ChatEntryPlan):
    def __init__(self) -> None:
        super().__init__()
        self.decisions: list[tuple[date, str, Decimal, Decimal]] = []

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        out = super().signals(ctx, p)
        self.decisions += [(ctx.day, s.symbol, s.entry, s.stop) for s in out]
        return out


WINDOW = (date(2022, 6, 1), date(2023, 2, 28))


@pytest.fixture(scope="module")
def rep() -> dict[str, Any]:
    return replay.run(dataset(), *WINDOW)


def test_replay_trades_and_reports_with_uncertainty(rep: dict[str, Any]) -> None:
    assert rep["strategy"] == "chat_entry_plan" and rep["signals"] > 0 and rep["trades"] > 0
    lo, hi = rep["hit_rate_ci95"]
    assert 0 <= lo <= rep["hit_rate"] <= hi <= 1
    assert set(rep["slippage"]) == {"x0.5", "x1", "x2"}
    assert rep["cost_basis"] and isinstance(rep["max_dd"], float)
    assert "sortino_per_trade" in rep and "sharpe_per_trade" in rep
    assert rep["by_regime"] and all(v["trades"] > 0 for v in rep["by_regime"].values())
    bv = rep["by_verdict"]
    assert (
        set(bv) <= {"ok", "conditional"} and sum(v["trades"] for v in bv.values()) == rep["trades"]
    )
    assert any("news" in x for x in rep["limits"])


def test_costs_only_make_results_worse_with_more_slippage(rep: dict[str, Any]) -> None:
    x05, x1, x2 = (D(rep["slippage"][k]["net_inr"]) for k in ("x0.5", "x1", "x2"))
    assert x05 >= x1 >= x2


def test_decisions_use_only_bars_closed_by_the_decision_day() -> None:
    cut = 470  # bars after index 470 are replaced by a crash in the second data set

    def crash(i: int) -> float:
        return trend_with_pullbacks(i) if i <= cut else 150.0

    a, b = Recording(), Recording()
    rules = load_rules()
    engine.run(a, dataset(), rules, *WINDOW)
    engine.run(b, dataset(crash), rules, *WINDOW)
    cut_day = dataset().series("UPCO")[cut].ts.astimezone(IST).date()
    before = [x for x in a.decisions if x[0] < cut_day]
    assert before and before == [x for x in b.decisions if x[0] < cut_day]


def test_holdout_is_locked_and_the_template_is_never_registered() -> None:
    with pytest.raises(HoldoutLocked):
        replay.run(dataset(), date(2024, 11, 1), date(2024, 12, 15))
    assert "chat_entry_plan" not in REGISTRY


def test_cli_holdout_needs_final_and_a_ledger_and_is_checked_first(tmp_path: Any) -> None:
    missing = str(tmp_path / "missing")
    base = ["--data-dir", missing, "--universe-cache", missing, "--out", str(tmp_path / "o")]
    hold = ["--start", "2025-01-01", "--end", "2025-06-30"]
    with pytest.raises(SystemExit):  # --final without --ledger
        replay.main([*base, *hold, "--final"])
    with pytest.raises(HoldoutLocked):  # research run into the holdout: refused before any load
        replay.main([*base, *hold])
