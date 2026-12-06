"""Strategy engine core: formulas against hand-worked examples, holdout lock, gates."""

from __future__ import annotations

import itertools
import json
import math
import random
from datetime import date
from pathlib import Path

import pytest

from retcom_market.backtest import gates, stats
from retcom_market.backtest.walkforward import HoldoutLock, HoldoutLocked, Window, wfe, windows


def test_wilson_matches_knowledge_example() -> None:
    lo, hi = stats.wilson(18, 30) or (0, 0)  # knowledge: 60% of 30 → ≈ 42%–75%
    assert round(lo, 2) == 0.42 and round(hi, 2) == 0.75
    assert stats.wilson(0, 0) is None
    lo0, hi0 = stats.wilson(0, 10) or (1, 1)
    assert lo0 == 0.0 and 0 < hi0 < 0.35
    with pytest.raises(ValueError):
        stats.wilson(11, 10)


def test_drawdown_equity_cvar() -> None:
    assert stats.max_drawdown([1, 1.2, 0.9, 1.3, 1.04]) == pytest.approx(0.25)
    assert stats.max_drawdown([1, 2, 3]) == 0.0
    assert stats.equity_curve([1, -1], 0.01) == pytest.approx([1, 1.01, 0.9999])
    assert stats.equity_curve([-200], 0.01) == [1, 0.0]  # never negative
    assert stats.cvar([2, -3, 1, -1], 0.05) == -3
    assert stats.cvar([], 0.05) is None


def test_sharpe_and_moments() -> None:
    assert stats.sharpe([1, 1, 1]) is None and stats.sharpe([1]) is None
    assert stats.sharpe([1, -1]) == pytest.approx(0.0)
    m, sd, g3, g4 = stats.moments([1, 2, 3, 4])
    assert m == 2.5 and sd == pytest.approx(math.sqrt(1.25)) and g3 == pytest.approx(0.0)
    assert g4 == pytest.approx(1.64)  # uniform 1..4: E[z^4] = 2.05 / 1.25^2
    with pytest.raises(ValueError):
        stats.moments([1])


def test_deflated_sharpe_penalises_many_trials() -> None:
    rng = random.Random(1)  # noqa: S311 - test data
    xs = [rng.gauss(0.15, 1) for _ in range(400)]
    one = stats.deflated_sharpe(xs, 1)
    many = stats.deflated_sharpe(xs, 1000)
    assert one is not None and many is not None and 0 <= many < one <= 1
    assert stats.expected_max_sharpe(1, 0.01) == 0.0
    assert stats.expected_max_sharpe(100, 0.01) > stats.expected_max_sharpe(10, 0.01) > 0
    assert (
        stats.deflated_sharpe([1, 1, 1, 1], 5) is None and stats.deflated_sharpe([1, 2], 5) is None
    )


def test_deflated_sharpe_n1_equals_psr_formula() -> None:
    xs = [0.5, -1.0, 2.0, 1.0, -0.5, 1.5]
    m, sd, g3, g4 = stats.moments(xs)
    sr = m / sd
    want = stats.N01.cdf(
        sr * math.sqrt(len(xs) - 1) / math.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr * sr)
    )
    assert stats.deflated_sharpe(xs, 1) == pytest.approx(want)


def test_pbo_consistent_vs_overfit() -> None:
    assert stats.pbo([[1.0] * 16, [0.0] * 16], blocks=4) == 0.0  # same winner in and out of sample
    a = [1.0] * 8 + [-1.0] * 8
    b = [-1.0] * 8 + [1.0] * 8
    c = [0.0] * 16
    assert (stats.pbo([a, b, c], blocks=4) or 0) > 0.5  # IS winner tends to lose OOS
    assert stats.pbo([[1.0] * 16], blocks=4) is None and stats.pbo([[1.0], [2.0]], blocks=4) is None
    assert stats.pbo([[1.0] * 16, [0.0] * 16], blocks=3) is None
    with pytest.raises(ValueError):
        stats.pbo([[1.0] * 16, [0.0] * 8], blocks=4)


def test_benjamini_hochberg() -> None:
    assert stats.benjamini_hochberg([0.01, 0.04, 0.03, 0.2], 0.10) == [True, True, True, False]
    assert stats.benjamini_hochberg([0.5, 0.9], 0.10) == [False, False]
    assert stats.benjamini_hochberg([], 0.1) == []


def test_monte_carlo_deterministic_and_ruin() -> None:
    assert stats.monte_carlo([], 0.01) is None
    allwin = stats.monte_carlo([1.0] * 20, 0.01, runs=50)
    assert allwin is not None and allwin.dd_p95 == 0.0 and allwin.p_ruin == 0.0
    loss = stats.monte_carlo([-1.0] * 10, 0.05, runs=20)
    assert loss is not None and loss.p_ruin == 1.0 and loss.dd_p50 == pytest.approx(1 - 0.95**10)
    rs = [2.0, -1.0, -1.0, 3.0, -1.0, 0.5, -1.0, 2.5]
    a, b = stats.monte_carlo(rs, 0.01, runs=200), stats.monte_carlo(rs, 0.01, runs=200)
    assert a == b and a is not None and a.dd_p5 <= a.dd_p50 <= a.dd_p95
    skipped = stats.monte_carlo(rs, 0.01, runs=200, skip=0.2)
    assert skipped is not None and skipped.runs == 200


def test_windows_purge_and_tiling() -> None:
    ws = windows(date(2020, 1, 1), date(2020, 12, 31), train_days=100, test_days=50, purge_days=5)
    assert ws[0] == Window(date(2020, 1, 1), date(2020, 4, 9), date(2020, 4, 15), date(2020, 6, 3))
    for w in ws:
        assert (w.test_start - w.train_end).days == 6 and w.test_end <= date(2020, 12, 31)
    for x, y in itertools.pairwise(ws):
        assert y.test_start > x.test_end  # test windows never overlap
    assert windows(date(2020, 1, 1), date(2020, 1, 10), 100, 50) == []
    with pytest.raises(ValueError):
        windows(date(2020, 1, 1), date(2021, 1, 1), 0, 10)
    assert ws[0].as_dict()["train_start"] == "2020-01-01"


def test_wfe() -> None:
    assert wfe(0.24, 0.13) == pytest.approx(0.5417, abs=1e-4)  # knowledge example ≈ 0.54
    assert wfe(0, 0.1) is None and wfe(None, 0.1) is None and wfe(0.2, None) is None


def test_holdout_lock(tmp_path: Path) -> None:
    led = tmp_path / "holdout.jsonl"
    lock = HoldoutLock(date(2024, 12, 1), led)
    lock.check(date(2024, 11, 30))
    with pytest.raises(HoldoutLocked):
        lock.check(date(2024, 12, 1))
    with pytest.raises(ValueError):
        lock.check(date(2025, 1, 1), "final-validation")
    lock.check(date(2026, 12, 4), "final-validation", family="swing_s2")
    assert json.loads(led.read_text())["family"] == "swing_s2"
    with pytest.raises(HoldoutLocked):
        lock.check(date(2026, 12, 4), "final-validation", family="swing_s2")  # once per family
    lock.check(date(2026, 12, 4), "final-validation", family="other")
    assert lock.used_families() == {"swing_s2", "other"}
    assert HoldoutLock(date(2024, 12, 1)).used_families() == set()


def test_gates_not_run_with_few_trades() -> None:
    g = gates.robustness([1.0, -1.0] * 5, n_variants=3)
    assert g["passed"] is False and g["monte_carlo"]["verdict"] == "not_run"
    assert g["win_rate"] == 0.5 and g["trades"] == 10


def test_gates_good_series_but_pbo_missing_is_not_a_pass() -> None:
    rng = random.Random(3)  # noqa: S311 - test data
    rs = [rng.choice([2.0, 2.5, -1.0, -1.0, -0.8]) for _ in range(300)]
    g = gates.robustness(rs, n_variants=1, mc_runs=500)
    assert g["monte_carlo"]["verdict"] == "pass" and g["anti_fake"]["verdict"] == "pass"
    assert g["pbo"]["verdict"] == "not_run" and g["passed"] is False
    g2 = gates.robustness(rs, n_variants=1, pbo_value=0.1, mc_runs=500)
    assert g2["pbo"]["verdict"] == "pass"
    assert g2["passed"] is (g2["deflated_sharpe"]["verdict"] == "pass")


def test_gates_anti_fake_catches_tail_losses() -> None:
    rs = [0.3] * 95 + [-8.0] * 5  # "high win rate" with big tail losses
    g = gates.robustness(rs, n_variants=1, mc_runs=200)
    assert g["anti_fake"]["verdict"] == "fail" and g["passed"] is False
    assert g["win_rate_ci95"][0] > 0.85
