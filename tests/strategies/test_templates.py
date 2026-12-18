"""Rules of the 5 templates and the shared factors, on hand-made bars."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from retcom_market.advisor.indicators import Bar
from retcom_market.strategies import factors as fx
from retcom_market.strategies import synth
from retcom_market.strategies.base import Context, defaults
from retcom_market.strategies.templates import (
    REGISTRY,
    IntradayNews,
    LongTermFT,
    OptionsIntraday,
    OptionsWeekly,
    SwingFT,
)

D = Decimal
IST = ZoneInfo("Asia/Kolkata")
GOOD = {
    "revenue_cr": "1000",
    "revenue_prev_cr": "850",
    "ebit_cr": "250",
    "pat_cr": "180",
    "cfo_cr": "200",
    "equity_cr": "900",
    "total_debt_cr": "100",
    "interest_cr": "10",
    "shares_cr": "10",
    "period_end": "2023-03-31",
    "filed_on": date(2023, 5, 10),
}


def bars_until(end: date, n: int, f: Callable[[int], float], vol: int = 1_000_000) -> list[Bar]:
    days: list[date] = []
    d = end
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d -= timedelta(days=1)
    out = []
    for i, day in enumerate(reversed(days)):
        c = D(str(round(f(i), 2)))
        ts = datetime.combine(day, time(0, 0), IST).astimezone(UTC)
        out.append(Bar(ts, c, c + 1, c - 1, c, vol))
    return out


def ctx(
    day: date,
    bars: dict[str, Sequence[Bar]],
    index: dict[str, Sequence[Bar]],
    **kw: Any,
) -> Context:
    t = kw.pop("at", time(15, 45))
    return Context(datetime.combine(day, t, IST).astimezone(UTC), day, bars, index, **kw)


DAY = date(2024, 6, 14)  # Friday
NIFTY_UP = bars_until(DAY, 260, lambda i: 20000 + i * 10)


def breakout_stock() -> list[Bar]:
    b = bars_until(DAY, 260, lambda i: 500 + i)  # steady uptrend, close > SMA50 > SMA200
    last = b[-1]
    hi = last.close + 20
    b[-1] = Bar(last.ts, last.close, hi + 1, last.close - 1, hi, 3_000_000)  # 3x volume breakout
    return b


# ── factors ────────────────────────────────────────────────────────────────────────────────────
def test_fundamental_score_and_flags() -> None:
    s = fx.fundamental_score(GOOD, D(300))  # EPS 18, earnings yield 6%
    assert 0 <= s <= 100 and s >= 60
    assert fx.red_flags(GOOD) == []
    bad = {**GOOD, "cfo_cr": "50"}  # CFO/PAT 0.28
    assert "CFO_PAT_LT_0_5" in fx.red_flags(bad)
    assert "LOSS_MAKING" in fx.red_flags({**GOOD, "pat_cr": "-5"})
    assert fx.fundamental_score({**GOOD, "total_debt_cr": "0"}, D(300)) >= s
    assert fx.fundamental_score(GOOD, D(3000)) < s  # same company, 10x the price: lower score
    ok, why = fx.passes_fundamentals({}, "X", D(1), D(0))
    assert not ok and "no filed" in why


def test_momentum_and_tick() -> None:
    b = bars_until(DAY, 260, lambda i: 100 + i)
    m = fx.momentum_12_1(b)
    assert m is not None and m > 0
    assert fx.momentum_12_1(b[:100]) is None
    assert fx.tick(D("100.024")) == D("100.00") and fx.tick(D("100.025")) == D("100.05")


def test_every_template_has_at_most_5_params_and_valid_defaults() -> None:
    assert {
        "swing_ft",
        "longterm_ft",
        "intraday_news",
        "options_intraday",
        "options_weekly",
    } <= set(REGISTRY)
    assert len(REGISTRY) == 15  # 5 originals + 10 per-agent templates (agent_templates.py)
    for s in REGISTRY.values():
        assert 1 <= len(s.params) <= 5
        assert defaults(s)


# ── 1 swing_ft ──────────────────────────────────────────────────────────────────────────────────
def test_swing_breakout_with_good_fundamentals() -> None:
    s = SwingFT()
    sigs = s.signals(
        ctx(DAY, {"ABC": breakout_stock()}, {"NIFTY": NIFTY_UP}, fundamentals={"ABC": GOOD}),
        defaults(s),
    )
    assert len(sigs) == 1
    g = sigs[0]
    assert g.side == "buy" and g.entry > breakout_stock()[-1].high - 1 and g.stop < g.entry
    assert [p for _, p in g.targets] == [50, 50] and any(
        "fundamental score" in r for r in g.reasons
    )


def test_swing_vetoes() -> None:
    s, p = SwingFT(), defaults(SwingFT())
    stock = {"ABC": breakout_stock()}
    bad = {"ABC": {**GOOD, "pat_cr": "-1"}}
    assert s.signals(ctx(DAY, stock, {"NIFTY": NIFTY_UP}, fundamentals=bad), p) == []
    assert s.signals(ctx(DAY, stock, {"NIFTY": NIFTY_UP}), p) == []  # nothing filed yet
    tech = ctx(DAY, stock, {"NIFTY": NIFTY_UP}, fundamentals_mode="ignore")
    assert len(s.signals(tech, p)) == 1  # technical-only baseline
    nifty_down = bars_until(DAY, 260, lambda i: 25000 - i * 10)
    assert s.signals(ctx(DAY, stock, {"NIFTY": nifty_down}, fundamentals={"ABC": GOOD}), p) == []


# ── 2 longterm_ft ───────────────────────────────────────────────────────────────────────────────
def test_longterm_buys_top_k_on_first_trading_day_of_month() -> None:
    s, p = LongTermFT(), {**defaults(LongTermFT()), "top_k": D(2)}
    first = date(2024, 7, 1)  # Monday
    stocks = {
        f"S{k}": bars_until(first, 300, lambda i, k=k: 100 + i * (k + 1) / 10) for k in range(4)
    }
    fund = {k: GOOD for k in stocks}
    nifty = bars_until(first, 300, lambda i: 20000 + i)
    sigs = s.signals(ctx(first, stocks, {"NIFTY": nifty}, fundamentals=fund), p)
    assert [g.symbol for g in sigs] == ["S3", "S2"]  # strongest 12-1 momentum first
    g = sigs[0]
    assert g.entry_type == "limit" and g.stop == fx.tick(g.entry * D("0.8"))
    mid = date(2024, 7, 10)
    nifty_mid = bars_until(mid, 300, lambda i: 20000 + i)
    assert s.signals(ctx(mid, stocks, {"NIFTY": nifty_mid}, fundamentals=fund), p) == []


def test_longterm_forming_between_rebalances_only() -> None:
    s, p = LongTermFT(), {**defaults(LongTermFT()), "top_k": D(2)}
    mid, first = date(2024, 7, 10), date(2024, 7, 1)
    stocks = {
        f"S{k}": bars_until(mid, 300, lambda i, k=k: 100 + i * (k + 1) / 10) for k in range(4)
    }
    stocks["WEAK"] = bars_until(mid, 300, lambda i: 400 - i)  # below SMA200: filtered out
    fund = {k: GOOD for k in stocks}
    c = ctx(mid, stocks, {"NIFTY": bars_until(mid, 300, lambda i: 20000 + i)}, fundamentals=fund)
    forms = s.setup(c, p)
    assert [f.symbol for f in forms] == ["S3", "S2"]  # the same ranking the rebalance would use
    assert forms[0].level is None and "next month" in forms[0].waiting_for
    assert "rank 1 of 2" in forms[0].reasons[0]
    # On the rebalance day the setup is confirmed by signals(), so nothing is "forming".
    nifty_first = bars_until(first, 300, lambda i: 20000 + i)
    on = ctx(first, stocks, {"NIFTY": nifty_first}, fundamentals=fund)
    assert s.setup(on, p) == []
    assert s.setup(ctx(mid, stocks, {"NIFTY": []}, fundamentals=fund), p) == []  # cannot tell


# ── 3 intraday_news ─────────────────────────────────────────────────────────────────────────────
def minute_bars(
    day: date, start: Decimal, step: Decimal, n: int = 30, vol: int = 50_000
) -> list[Bar]:
    t0 = datetime.combine(day, time(9, 15), IST).astimezone(UTC)
    out = []
    for i in range(n):
        o = start + step * i
        c = o + step
        out.append(
            Bar(t0 + timedelta(minutes=i), o, max(o, c) + D("0.5"), min(o, c) - D("0.5"), c, vol)
        )
    return out


def test_intraday_news_gap_up_orb_long_and_news_gate() -> None:
    s, p = IntradayNews(), defaults(IntradayNews())
    daily = bars_until(DAY - timedelta(days=1), 60, lambda i: 1000, vol=1_000_000)
    m = minute_bars(DAY, D(1030), D("0.3"))  # +3% gap, drifting up, 1.5M in 30 min
    kw: dict[str, Any] = {
        "at": time(9, 45),
        "intraday": lambda sym: m if sym == "ABC" else [],
        "open_today": lambda sym: m[0].open,
    }
    sigs = s.signals(ctx(DAY, {"ABC": daily}, {}, **kw), p)
    assert (
        len(sigs) == 1 and sigs[0].side == "buy" and sigs[0].stop == fx.tick(min(x.low for x in m))
    )
    assert "news stand-in" in sigs[0].reasons[0]
    asof = datetime.combine(DAY, time(9, 45), IST).astimezone(UTC)
    other = [{"published_at": asof - timedelta(hours=2), "symbols": ["XYZ"], "impact": 3}]
    live = ctx(DAY, {"ABC": daily}, {}, news=other, news_mode="live", **kw)
    assert s.signals(live, p) == []  # live mode: only stocks with fresh news
    mine = [{"published_at": asof - timedelta(hours=2), "symbols": ["ABC"], "impact": 3}]
    live2 = ctx(DAY, {"ABC": daily}, {}, news=mine, news_mode="live", **kw)
    assert "fresh company news" in s.signals(live2, p)[0].reasons[0]
    small = {**kw, "open_today": lambda sym: D(1005)}  # 0.5% gap: filtered before 1m load
    assert s.signals(ctx(DAY, {"ABC": daily}, {}, **small), p) == []


# ── 4 options_intraday ──────────────────────────────────────────────────────────────────────────
def test_options_intraday_ce_pe_and_filters() -> None:
    s, p = OptionsIntraday(), defaults(OptionsIntraday())
    day = date(2026, 12, 9)  # Wednesday, not expiry (Tuesday)
    vix = bars_until(day - timedelta(days=1), 30, lambda i: 14)
    up = bars_until(day - timedelta(days=1), 30, lambda i: 25000 + i * 20)
    m_up = minute_bars(day, D(25600), D(5))
    kw: dict[str, Any] = {"at": time(9, 45), "intraday": lambda sym: m_up}
    sigs = s.signals(ctx(day, {}, {"NIFTY": up, "INDIAVIX": vix}, **kw), p)
    assert len(sigs) == 1 and sigs[0].legs == (("buy", "CE", 0, 1),) and sigs[0].side == "buy"
    # real index bars have no volume: VWAP falls back to mean typical price (was: never a signal)
    m_up0 = minute_bars(day, D(25600), D(5), vol=0)
    kw0: dict[str, Any] = {"at": time(9, 45), "intraday": lambda sym: m_up0}
    sigs0 = s.signals(ctx(day, {}, {"NIFTY": up, "INDIAVIX": vix}, **kw0), p)
    assert len(sigs0) == 1 and sigs0[0].legs == (("buy", "CE", 0, 1),)
    m_dn = minute_bars(day, D(25600), D(-5))
    dn = bars_until(day - timedelta(days=1), 30, lambda i: 26000 - i * 20)
    kw_dn = {**kw, "intraday": lambda sym: m_dn}
    sigs = s.signals(ctx(day, {}, {"NIFTY": dn, "INDIAVIX": vix}, **kw_dn), p)
    assert sigs[0].legs == (("buy", "PE", 0, 1),) and sigs[0].side == "sell"
    # against the daily trend with trend=1 → nothing
    assert s.signals(ctx(day, {}, {"NIFTY": dn, "INDIAVIX": vix}, **kw), p) == []
    hot = bars_until(day - timedelta(days=1), 30, lambda i: 30)
    assert s.signals(ctx(day, {}, {"NIFTY": up, "INDIAVIX": hot}, **kw), p) == []
    exp = date(2026, 12, 8)  # Tuesday expiry
    up_e = bars_until(exp - timedelta(days=1), 30, lambda i: 25000 + i * 20)
    vix_e = bars_until(exp - timedelta(days=1), 30, lambda i: 14)
    assert s.signals(ctx(exp, {}, {"NIFTY": up_e, "INDIAVIX": vix_e}, **kw), p) == []


# ── 5 options_weekly ────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("f", "want"),
    [
        (lambda i: 22000 + i * 30, "spread"),  # strong trend → high ADX
        (lambda i: 22000 + (40 if i % 2 else -40), "fly"),  # chop → low ADX
    ],
)
def test_options_weekly_structure_by_regime(f: Callable[[int], float], want: str) -> None:
    s, p = OptionsWeekly(), defaults(OptionsWeekly())
    day = date(2026, 12, 9)  # Wednesday after Tuesday expiry
    nifty = bars_until(day, 80, f)
    vix = bars_until(day, 80, lambda i: 13)
    sigs = s.signals(ctx(day, {}, {"NIFTY": nifty, "INDIAVIX": vix}), p)
    assert len(sigs) == 1
    legs = sigs[0].legs
    synth.check_defined_risk(legs)
    if want == "spread":
        assert len(legs) == 2 and legs[0][0] == "buy" and legs[1][0] == "sell"
    else:
        assert len(legs) == 4 and sum(1 for x in legs if x[0] == "buy") == 2
    assert sigs[0].holding_days_max == 4  # Thu, Fri, Mon, Tue
    thu = date(2026, 12, 10)
    n2, v2 = bars_until(thu, 80, f), bars_until(thu, 80, lambda i: 13)
    assert s.signals(ctx(thu, {}, {"NIFTY": n2, "INDIAVIX": v2}), p) == []  # not the first day
