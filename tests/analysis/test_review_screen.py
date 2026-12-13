from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal as D
from typing import Any

import pytest
from specialists.helpers import bars, request, series

from retcom_market.analysis import attribution, compare, config, portfolio, screen
from retcom_market.specialists import config as scfg
from retcom_market.specialists import technical

T = datetime(2026, 6, 1, tzinfo=UTC)


# ── compare ─────────────────────────────────────────────────────────────────────────────────────
def test_compare_same_session_and_lag() -> None:
    a = bars(300)
    b = bars(300, drift=-0.002, start=300)
    ra = technical.run(request(a), series(a, "A", "snap:a"), scfg.load())
    rb = technical.run(request(b), series(b, "B", "snap:b"), scfg.load())
    c = compare.build({"A": [ra], "B": [rb]})
    assert c.same_session and c.rows["close"]["A"] == a[-1].close
    assert c.views["A"]["technical-trader"] == "bull" and c.views["B"]["technical-trader"] == "bear"
    assert {"snap:a", "snap:b"} <= set(c.sources)
    lag = bars(299)
    rl = technical.run(request(lag), series(lag, "C", "snap:c"), scfg.load())
    c2 = compare.build({"A": [ra], "C": [rl]})
    assert not c2.same_session and "C lag behind" in c2.notes[0]
    with pytest.raises(ValueError):
        compare.build({"A": [ra]})


# ── portfolio ───────────────────────────────────────────────────────────────────────────────────
def test_portfolio_weights_hhi_risk_and_flags() -> None:
    pos = [
        portfolio.PositionIn("AAA", 100, D(100), D(110), "it", D(100)),
        portfolio.PositionIn("BBB", 100, D(100), D(90), "bank", None),
        portfolio.PositionIn("CCC", 10, D(50), None, "it", D(40)),
    ]
    r = portfolio.review(pos, D(100_000), peak_equity_inr=D(120_000))
    assert r.invested_inr == D("20000.00") and r.unrealized_pnl_inr == D("0.00")
    assert r.weights_pct == {"AAA": D("55.00"), "BBB": D("45.00")}
    assert r.hhi == D("5050.00") and r.effective_positions == D("2.0")
    assert r.open_risk_inr == D("1000.00") and r.no_stop == ["BBB"] and r.unpriced == ["CCC"]
    assert r.drawdown_pct == D("16.67")
    assert any("half-size" in f for f in r.flags)
    big = portfolio.review(
        [portfolio.PositionIn("AAA", 200, D(100), D(100), "it", D(70))], D(100_000)
    )
    assert any("AAA is 20.00% of equity" in f for f in big.flags)  # cap 15 %
    assert any("Open risk 6.00%" in f for f in big.flags)  # cap 5 %
    with pytest.raises(ValueError):
        portfolio.review([], D(0))


# ── attribution ─────────────────────────────────────────────────────────────────────────────────
def _outs(rs: list[str]) -> list[attribution.TradeOutcome]:
    return [
        attribution.TradeOutcome(
            net_pnl=D(r) * 1000,
            r_multiple=D(r),
            exit_at=T + timedelta(days=i),
            charges=D(20),
            regime="up" if i % 2 else "range",
        )
        for i, r in enumerate(rs)
    ]


def test_attribution_small_sample_is_inconclusive() -> None:
    a = attribution.attribute("s1", _outs(["1", "-1", "-1", "-1", "2"]), {"expectancy_r": "0.3"})
    assert a.verdict == "inconclusive" and "too few" in a.notes[0]
    assert a.max_consecutive_losses == 3 and set(a.by_regime) == {"up", "range"}
    assert (
        a.win_rate_ci95_pct is not None and a.win_rate_ci95_pct[0] < D(40) < a.win_rate_ci95_pct[1]
    )
    assert a.cost_drag_pct is not None and a.cost_drag_pct > 0


def test_attribution_compares_expectancy_interval() -> None:
    rs = ["2", "-1"] * 30  # expectancy 0.5R over 60 trades
    inline = attribution.attribute("s1", _outs(rs), {"expectancy_r": "0.5"})
    assert inline.verdict == "in_line" and inline.expectancy_gap_r == D("0.00")
    below = attribution.attribute("s1", _outs(rs), {"expectancy_r": "3"})
    assert below.verdict == "below_backtest"
    above = attribution.attribute("s1", _outs(rs), {"expectancy_r": "-2"})
    assert above.verdict == "above_backtest"
    none = attribution.attribute("s1", _outs(rs), None)
    assert none.verdict == "inconclusive" and "No out-of-sample" in none.notes[0]
    assert attribution.attribute("s1", [], None).notes == ["No closed paper trades yet."]


# ── screen ──────────────────────────────────────────────────────────────────────────────────────
def _rows(
    sym: str,
    rev: list[str],
    pat: list[str],
    cfo: list[str],
    debt: str = "100",
    interest: str = "10",
    shares: list[str] | None = None,
) -> list[dict[str, Any]]:
    shares = shares or ["10"] * len(rev)
    out = []
    for i, (r, p, c, s) in enumerate(zip(rev, pat, cfo, shares, strict=True)):
        y = 2022 + i
        out.append(
            {
                "symbol": sym,
                "period_end": f"{y}-03-31",
                "filed_on": date(y, 5, 20),
                "revenue_cr": r,
                "pat_cr": p,
                "cfo_cr": c,
                "ebit_cr": str(D(p) * 2),
                "equity_cr": "1000",
                "total_debt_cr": debt,
                "interest_cr": interest,
                "shares_cr": s,
            }
        )
    return out


GOOD = _rows(
    "GOOD",
    ["1000", "1200", "1450", "1750"],
    ["100", "125", "150", "185"],
    ["110", "120", "160", "190"],
)
WEAK = _rows(
    "WEAK",
    ["1000", "1000", "990", "1000"],
    ["100", "90", "80", "70"],
    ["20", "10", "30", "-5"],
    debt="1500",
    interest="300",
)
BURN = _rows(
    "BURN", ["1000", "1100", "1200", "1300"], ["50", "60", "70", "80"], ["-10", "-20", "30", "40"]
)
LOSS = _rows(
    "LOSS", ["1000", "1100", "1200", "1300"], ["-50", "10", "20", "30"], ["10", "20", "30", "40"]
)


def _px(n: int, start: float, vol: int = 2_000_000):  # type: ignore[no-untyped-def]
    bs = bars(n, start=start)
    return tuple(b.__class__(b.ts, b.open, b.high, b.low, b.close, vol) for b in bs)


def test_screen_ranks_with_coverage_and_reports_unknowns() -> None:
    today = date(2026, 6, 1)
    res = screen.run(
        {"GOOD": GOOD, "WEAK": WEAK, "LOSS": LOSS, "BURN": BURN, "NONE": []},
        {
            "GOOD": _px(300, 200),
            "WEAK": _px(300, 200),
            "LOSS": _px(300, 200),
            "BURN": _px(300, 200),
        },
        _px(300, 20000),
        today,
        sources={"GOOD": ["fund:GOOD:x"]},
    )
    assert res.universe == 5 and [c.symbol for c in res.excluded] == ["BURN", "NONE"]
    assert res.excluded[0].excluded_by == ["H6 positive CFO"]
    good = next(c for c in res.ranked if c.symbol == "GOOD")
    assert good.quality[1] == 8 and good.valuation[1] == 1  # 2 quality + 4 valuation pts unknown
    assert good.coverage == D("0.60") and good.ranked and good.sources == ["fund:GOOD:x"]
    rules = {r.id: r for r in good.rules}
    assert rules["Q revenue CAGR"].status == "pass" and rules["Q median ROCE"].status == "pass"
    weak = next(c for c in res.ranked if c.symbol == "WEAK")  # 3 of 4 CFO years > 0: kept
    wr = {r.id: r.status for r in weak.rules}
    assert wr["Q debt/equity"] == "fail" and wr["Q interest cover"] == "fail"
    assert weak.score is not None and good.score is not None and weak.score < good.score
    loss = next(c for c in res.ranked + res.unranked if c.symbol == "LOSS")
    assert {r.id: r.status for r in loss.rules}["Q PAT CAGR"] == "fail"  # loss base: data, fails
    assert res.ranked[0].symbol == "GOOD"
    assert any("Survivorship" in c for c in res.caveats) and "H3 promoter pledge" in res.not_checked


def test_screen_point_in_time_and_missing_inputs() -> None:
    early = date(2024, 1, 1)  # only FY2022 and FY2023 filed
    c = screen.evaluate("GOOD", GOOD, _px(300, 200), None, early, config.get().screen)
    assert c.period_end == "2023-03-31"
    rules = {r.id: r.status for r in c.rules}
    assert rules["Q revenue CAGR"] == "unknown" and rules["Q median ROCE"] == "unknown"
    nobars = screen.evaluate("GOOD", GOOD, (), None, date(2026, 6, 1), config.get().screen)
    hard = {h.id: h.status for h in nobars.hard_filters}
    assert hard["H1 market cap"] == "unknown" and hard["H5 20-day ADV"] == "unknown"
    assert {r.id: r.status for r in nobars.rules}["V PEG"] == "unknown"
