"""Per-agent templates: each fires on its textbook case and stays silent on the vetoes."""

from __future__ import annotations

from datetime import date, time, timedelta
from decimal import Decimal
from typing import Any

from test_templates import DAY, GOOD, NIFTY_UP, bars_until, breakout_stock, ctx, minute_bars

from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.store import STRATEGY_STYLE
from retcom_market.strategies import agent_templates as at
from retcom_market.strategies.base import defaults
from retcom_market.strategies.live import KNOWLEDGE
from retcom_market.strategies.templates import REGISTRY

D = Decimal


def test_every_strategy_is_mapped_and_small() -> None:
    for sid, s in REGISTRY.items():
        assert sid in STRATEGY_STYLE, sid
        assert sid in KNOWLEDGE, sid
        assert 1 <= len(s.params) <= 5 and defaults(s)
        assert s.agent.endswith("-trader")


def _orb_kw(m: list[Bar]) -> dict[str, Any]:
    return {"at": time(9, 30), "intraday": lambda _s: m, "open_today": lambda _s: m[0].open}


def test_tech_orb_long_with_index_and_short_against() -> None:
    s, p = at.TechOrb(), defaults(at.TechOrb())
    daily = bars_until(DAY - timedelta(days=1), 60, lambda i: 1000 + (i % 2) * 20, vol=1_000_000)
    m = minute_bars(DAY, D(1010), D("0.2"), n=15, vol=20_000)  # 300k in 15 min = 2x normal
    sig = s.signals(ctx(DAY, {"ABC": daily}, {"NIFTY": NIFTY_UP}, **_orb_kw(m)), p)
    assert len(sig) == 1 and sig[0].side == "buy" and sig[0].holding_days_max == 0
    down = bars_until(DAY, 260, lambda i: 25000 - i * 10)
    assert s.signals(ctx(DAY, {"ABC": daily}, {"NIFTY": down}, **_orb_kw(m)), p) == []
    thin = minute_bars(DAY, D(1010), D("0.2"), n=15, vol=5_000)
    assert s.signals(ctx(DAY, {"ABC": daily}, {"NIFTY": NIFTY_UP}, **_orb_kw(thin)), p) == []


def test_ft_quality_orb_needs_quality() -> None:
    s, p = at.FtQualityOrb(), defaults(at.FtQualityOrb())
    daily = bars_until(DAY - timedelta(days=1), 60, lambda i: 1000 + (i % 2) * 20, vol=1_000_000)
    m = minute_bars(DAY, D(1010), D("0.2"), n=15, vol=20_000)
    good = ctx(DAY, {"ABC": daily}, {"NIFTY": NIFTY_UP}, fundamentals={"ABC": GOOD}, **_orb_kw(m))
    assert len(s.signals(good, p)) == 1
    bad = {"ABC": {**GOOD, "pat_cr": "-5"}}
    assert (
        s.signals(ctx(DAY, {"ABC": daily}, {"NIFTY": NIFTY_UP}, fundamentals=bad, **_orb_kw(m)), p)
        == []
    )


def test_fund_results_day_only_day_after_filing() -> None:
    s, p = at.FundResultsDay(), defaults(at.FundResultsDay())
    daily = bars_until(DAY - timedelta(days=1), 60, lambda i: 1000 + (i % 2) * 20, vol=1_000_000)
    m = minute_bars(DAY, D(1045), D("0.2"), n=15, vol=30_000)  # ~2.5% gap
    # filed_on is the loader's usable-from day (results date + 1): results DAY-1 → DAY
    filed = {**GOOD, "filed_on": DAY}
    sig = s.signals(
        ctx(DAY, {"ABC": daily}, {"NIFTY": NIFTY_UP}, fundamentals={"ABC": filed}, **_orb_kw(m)), p
    )
    assert len(sig) == 1 and any("results filed" in r for r in sig[0].reasons)
    # filed on a non-trading day (last session = DAY-2, filing DAY-1) → today is the first session
    d2 = bars_until(DAY - timedelta(days=2), 60, lambda i: 1000 + (i % 2) * 20, vol=1_000_000)
    wk = {**GOOD, "filed_on": DAY - timedelta(days=1)}
    sig = s.signals(
        ctx(DAY, {"ABC": d2}, {"NIFTY": NIFTY_UP}, fundamentals={"ABC": wk}, **_orb_kw(m)), p
    )
    assert len(sig) == 1
    # results today (time unknown, usable from DAY+1) → not yet: no look-ahead
    today = {**GOOD, "filed_on": DAY + timedelta(days=1)}
    assert (
        s.signals(
            ctx(
                DAY, {"ABC": daily}, {"NIFTY": NIFTY_UP}, fundamentals={"ABC": today}, **_orb_kw(m)
            ),
            p,
        )
        == []
    )
    old = {**GOOD, "filed_on": DAY - timedelta(days=30)}
    assert (
        s.signals(
            ctx(DAY, {"ABC": daily}, {"NIFTY": NIFTY_UP}, fundamentals={"ABC": old}, **_orb_kw(m)),
            p,
        )
        == []
    )


def test_fund_results_day_trades_the_first_session_the_results_are_usable() -> None:
    """``filed_on`` from the loader is already the usable-from date (results date + 1 day,
    advisor/data/fundamentals_yahoo.filed_on), so the trade is on the first session on or
    after it, not one session later (Milestone E fix)."""
    s, p = at.FundResultsDay(), defaults(at.FundResultsDay())
    daily = bars_until(DAY - timedelta(days=1), 60, lambda i: 1000 + (i % 2) * 20, vol=1_000_000)
    m = minute_bars(DAY, D(1045), D("0.2"), n=15, vol=30_000)

    def fires(filed_on: date, bars: list[Bar]) -> bool:
        row = {**GOOD, "filed_on": filed_on}
        c = ctx(DAY, {"ABC": bars}, {"NIFTY": NIFTY_UP}, fundamentals={"ABC": row}, **_orb_kw(m))
        return bool(s.signals(c, p))

    assert fires(DAY, daily)  # results yesterday → usable today → trade today
    assert not fires(DAY - timedelta(days=1), daily)  # usable since yesterday: second session
    weekend = bars_until(DAY - timedelta(days=2), 60, lambda i: 1000 + (i % 2) * 20, vol=1_000_000)
    assert fires(DAY - timedelta(days=1), weekend)  # usable on a day with no session → today
    assert not fires(DAY + timedelta(days=1), daily)  # results today, time unknown: not yet


def test_tech_52wk_breakout_port() -> None:
    s, p = at.Tech52wkBreakout(), defaults(at.Tech52wkBreakout())
    src = breakout_stock()
    b = [Bar(x.ts, x.open, x.close + 8, x.close - 8, x.close, x.volume) for x in src[:-1]]
    last = src[-1]
    b.append(Bar(last.ts, last.open, last.close + 1, last.open - 1, last.close, 3_000_000))
    sig = s.signals(ctx(DAY, {"ABC": b}, {"NIFTY": NIFTY_UP}), p)
    assert len(sig) == 1 and sig[0].entry_type == "stop"
    risk = sig[0].entry - sig[0].stop
    assert risk > 0
    flat = bars_until(DAY, 260, lambda i: 500)
    assert s.signals(ctx(DAY, {"ABC": flat}, {"NIFTY": NIFTY_UP}), p) == []


def test_tech_pullback_port() -> None:
    s, p = at.TechPullback(), {**defaults(at.TechPullback()), "rs_min": D(0)}

    def f(i: int) -> float:  # long uptrend, 4-day dip into the EMA zone at the end
        return 500 + i * 1.0 if i < 255 else 755 - (i - 254) * 6

    b = bars_until(DAY, 262, f)
    last, prev = b[-1], b[-2]
    b[-1] = Bar(last.ts, prev.close, prev.high + 6, prev.close - 1, prev.high + 5, last.volume)
    out = s.signals(ctx(DAY, {"ABC": b}, {"NIFTY": NIFTY_UP}), p)
    for g in out:  # if it fires, risk must be 1-3 ATR and stop below entry
        assert g.stop < g.entry and g.side == "buy"
    flat = bars_until(DAY, 262, lambda i: 500)
    assert s.signals(ctx(DAY, {"ABC": flat}, {"NIFTY": NIFTY_UP}), p) == []


def _reaction_stock(filed: date, gap: float) -> list[Bar]:
    b = bars_until(DAY, 80, lambda i: 1000, vol=1_000_000)
    t = at.reaction_index(b, filed)
    assert t is not None
    o = D(str(1000 * (1 + gap / 100)))
    b[t] = Bar(b[t].ts, o, o + 20, o - 2, o + 18, 4_000_000)  # gap, close near high, 4x volume
    for i in range(t + 1, len(b)):
        c = o + 10
        b[i] = Bar(b[i].ts, c, c + 2, c - 2, c, 1_000_000)  # holds inside T's range
    return b


def test_news_results_drift_pead() -> None:
    s, p = at.NewsResultsDrift(), defaults(at.NewsResultsDrift())
    filed = DAY - timedelta(days=5)  # Sunday 9th → T = Monday 10th, 4 sessions ago
    b = _reaction_stock(filed, 4)
    fund = {"ABC": {**GOOD, "filed_on": filed}}
    sig = s.signals(ctx(DAY, {"ABC": b}, {"NIFTY": NIFTY_UP}, fundamentals=fund), p)
    assert len(sig) == 1 and "results reaction" in sig[0].reasons[0]
    small = _reaction_stock(filed, 1)
    assert s.signals(ctx(DAY, {"ABC": small}, {"NIFTY": NIFTY_UP}, fundamentals=fund), p) == []


def test_fund_quality_value_monthly() -> None:
    s, p = at.FundQualityValue(), defaults(at.FundQualityValue())
    first = date(2024, 7, 1)
    b = bars_until(first, 300, lambda i: 100 + i / 10)
    nifty = bars_until(first, 300, lambda i: 20000 + i)
    rich = {**GOOD, "pat_cr": "180", "shares_cr": "10"}  # EPS 18 on ~130 = EY ~14%
    sig = s.signals(ctx(first, {"ABC": b}, {"NIFTY": nifty}, fundamentals={"ABC": rich}), p)
    assert len(sig) == 1 and sig[0].holding_days_max == 250
    mid = date(2024, 7, 10)
    nifty_mid = bars_until(mid, 300, lambda i: 20000 + i)
    b_mid = bars_until(mid, 300, lambda i: 100 + i / 10)
    assert (
        s.signals(ctx(mid, {"ABC": b_mid}, {"NIFTY": nifty_mid}, fundamentals={"ABC": rich}), p)
        == []
    )


def test_tech_trend_hold_top_k() -> None:
    s, p = at.TechTrendHold(), {**defaults(at.TechTrendHold()), "top_k": D(1)}
    first = date(2024, 7, 1)
    stocks = {
        f"S{k}": bars_until(first, 300, lambda i, k=k: 100 + i * (k + 1) / 10) for k in range(3)
    }
    nifty = bars_until(first, 300, lambda i: 20000 + i)
    sig = s.signals(ctx(first, stocks, {"NIFTY": nifty}), p)
    assert [g.symbol for g in sig] == ["S2"]
