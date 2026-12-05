from decimal import Decimal

from retcom_market.advisor import perf

D = Decimal


def o(r, pnl, g="swing"):
    return perf.Outcome(g, D(pnl), D(r))


def test_metrics_counts_losers_and_winners():
    m = perf.metrics([o(2, 2000), o(-1, -1000), o(-1, -1000), o(3, 3000)])
    assert m.n == 4 and m.wins == 2 and m.win_rate == D(50)
    assert m.expectancy_r == D("0.75")
    assert m.profit_factor == D("2.5")
    assert m.max_drawdown_inr == D(2000)
    assert not m.sample_ok and m.ci90_low_r is not None and m.ci90_low_r < m.expectancy_r


def test_empty_and_no_losses():
    e = perf.metrics([])
    assert e.n == 0 and e.expectancy_r is None and e.net_pnl == 0
    w = perf.metrics([o(1, 100)])
    assert w.profit_factor is None and w.ci90_low_r is None


def test_groups_and_view_scoring():
    g = perf.by_group([o(1, 10, "a"), o(-1, -10, "b"), o(2, 20, "a")])
    assert list(g) == ["a", "b"] and g["a"].n == 2
    assert perf.score_view("bull", D("1.2"), D("0.3")) == "correct"
    assert perf.score_view("bear", D("1.2"), D("0.3")) == "wrong"
    assert perf.score_view("bull", D("0.1"), D("0.3")) == "flat"
    s = perf.agent_scores(
        [
            ("news-events", "bull", D(1), "correct"),
            ("news-events", "bear", D(1), "wrong"),
            ("news-events", "bull", D("0.5"), "flat"),
        ]
    )
    assert s[0].n == 3 and s[0].accuracy == D(50)
    assert s[0].brier == D("0.5")  # (1-1)^2 + (1-0)^2 / 2


def test_phase_gate_all_criteria():
    good = perf.metrics([o(1, 1000)] * 20 + [o(-1, -800)] * 12)
    gate = perf.phase_gate(good, D(3), 0, D(50000))
    assert all(gate.values())
    bad = perf.phase_gate(good, D(2), 1, D(50000))
    assert not bad["months_ge_3"] and not bad["no_rule_breaches"]
