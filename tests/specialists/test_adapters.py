from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal as D
from typing import Any

import pytest

from retcom_market.advisor import indicators as ind
from retcom_market.advisor.models import Bias
from retcom_market.specialists import config, fundamental, fundtech, news, options, technical
from retcom_market.specialists.base import capabilities
from retcom_market.specialists.contract import SPECIALIST_IDS, SpecialistResult
from retcom_market.specialists.inputs import (
    ChainInput,
    EventItem,
    FundamentalsInput,
    NewsInput,
    NewsItem,
    Request,
)

from .helpers import EXPIRY, bars, chain, request, series

CFG = config.load()


def _grounded(r: SpecialistResult) -> None:
    """Every level is backed by a calculation, every fact has a source."""
    calc = {c.id for c in r.calculations}
    assert all(lv.basis in calc for lv in r.levels)
    assert all(f.source for f in r.facts)


# ── technical ─────────────────────────────────────────────────────────────────────────────────
def test_technical_uptrend_is_bullish_with_levels() -> None:
    bs = bars(300)
    r = technical.run(request(bs), series(bs), CFG)
    _grounded(r)
    assert r.status == "ok" and r.view is not None and r.view.bias is Bias.BULL
    facts = {f.key: f.value for f in r.facts}
    assert facts["trend"] == "up"
    closes = [b.close for b in bs]
    assert facts["sma50"] == ind.sma(closes, 50)[-1].quantize(D("0.01"))  # type: ignore[union-attr]
    kinds = {lv.kind for lv in r.levels}
    assert {"support", "stop"} <= kinds
    stops = [lv.price for lv in r.levels if lv.kind == "stop"]
    assert all(s < bs[-1].close for s in stops)
    assert r.view.snapshot_ids == ("snap:bars:1",)


def test_technical_downtrend_is_bearish() -> None:
    bs = bars(300, drift=-0.002, start=300)
    r = technical.run(request(bs), series(bs), CFG)
    assert r.view is not None and r.view.bias is Bias.BEAR


def test_technical_insufficient_and_rejected_data() -> None:
    bs = bars(30)
    r = technical.run(request(bs), series(bs), CFG)
    assert r.status == "insufficient_data" and "need 60" in r.missing_data[0]
    assert technical.run(request(bs), None, CFG).status == "insufficient_data"
    bs = bars(100)
    req = request(bs)
    early = Request(req.instrument, req.horizon, bs[-5].ts, req.last_session)  # bars in the future
    r = technical.run(early, series(bs), CFG)
    assert r.status == "insufficient_data" and "after the decision time" in r.missing_data[0]


@pytest.mark.parametrize("factor", ["20", "2"])
def test_technical_rejects_history_with_an_unadjusted_split(factor: str) -> None:
    """Seen live 2026-12-28: BOSCHLTD (1/20) stored half-adjusted; ATR made the stop negative."""
    f = D(factor)
    bs = bars(300)
    old = [replace(b, open=b.open * f, high=b.high * f, low=b.low * f, close=b.close * f)
           for b in bs[:-7]]  # fmt: skip
    mixed = (*old, *bs[-7:])
    r = technical.run(request(mixed), series(mixed), CFG)
    assert r.status == "insufficient_data" and "not adjusted" in r.missing_data[0]
    assert technical.run(request(bs), series(bs), CFG).status != "insufficient_data"


def test_technical_drops_a_stop_below_zero() -> None:
    bs = [replace(b, high=b.close * 3, low=b.close * D("0.01")) for b in bars(300)]
    r = technical.run(request(tuple(bs)), series(tuple(bs)), CFG)
    assert all(x.price > 0 for x in r.levels)
    assert any("ATR stop" in m for m in r.missing_data)


def test_technical_stale_bars_give_no_view_and_no_levels() -> None:
    bs = bars(300)
    r = technical.run(request(bs, fresh=False), series(bs), CFG)
    assert r.status == "partial" and any("stale" in m for m in r.missing_data)
    assert r.levels == () and r.view is not None and r.view.bias is Bias.NEUTRAL
    assert r.data_freshness["daily_bars"].ok is False


def test_technical_short_history_reports_unknown_trend() -> None:
    bs = bars(100)
    r = technical.run(request(bs), series(bs), CFG)
    assert r.status == "partial" and "trend: needs 221 daily bars" in r.missing_data


def test_technical_relative_strength_vs_index() -> None:
    bs, ix = bars(300), bars(300, drift=0.001)
    r = technical.run(request(bs), series(bs), CFG, index=series(ix, "NIFTY", "snap:ix"))
    rs = next(c for c in r.calculations if c.id == "rs_3m_vs_index")
    assert rs.value is not None and rs.value > 0 and rs.inputs == {"index": "snap:ix"}


# ── fundamental ───────────────────────────────────────────────────────────────────────────────
ROW: dict[str, Any] = {
    "period_end": "2024-03-31",
    "filed_on": "2024-05-10",
    "revenue_cr": "1000",
    "revenue_prev_cr": "800",
    "ebit_cr": "220",
    "pat_cr": "150",
    "cfo_cr": "180",
    "equity_cr": "700",
    "total_debt_cr": "350",
    "interest_cr": "20",
    "shares_cr": "10",
    "pledge_pct": "0",
    "auditor_qualified": False,
}


def _freq(now_days_after_filing: int = 30) -> Request:
    from datetime import UTC, datetime

    now = datetime(2024, 5, 10, 12, tzinfo=UTC) + timedelta(days=now_days_after_filing)
    return Request(instrument="TEST", horizon="long_term", now=now)


def test_fundamental_scores_point_in_time() -> None:
    fin = FundamentalsInput(rows=(ROW,), snapshot_id="snap:fund:1", source="test")
    r = fundamental.run(_freq(), fin, CFG, price=D(250), price_ref="snap:px:1")
    _grounded(r)
    facts = {f.key: f for f in r.facts}
    assert facts["score_total"].value is not None and facts["price"].source == "snap:px:1"
    assert r.ranking_score is not None and r.view is not None
    future = fundamental.run(_freq(-5), fin, CFG, price=D(250))  # before the filing date
    assert future.status == "insufficient_data" and "nothing filed" in future.missing_data[0]


def test_fundamental_red_flag_is_bearish_and_missing_price_is_partial() -> None:
    bad = {**ROW, "cfo_cr": "30"}  # CFO/PAT 0.2 < 0.5
    fin = FundamentalsInput(rows=(bad,), snapshot_id="snap:fund:2", source="test")
    r = fundamental.run(_freq(), fin, CFG, price=D(250), price_ref="snap:px")
    assert r.view is not None and r.view.bias is Bias.BEAR
    assert any("CFO_PAT_LT_0_5" in x for x in r.risks)
    p = fundamental.run(_freq(), fin, CFG, price=None)
    assert p.status == "partial" and p.view is not None and p.view.bias is Bias.NEUTRAL
    assert any("decision-day price" in m for m in p.missing_data)


def test_fundamental_rejects_bad_rows_and_flags_stale() -> None:
    rows = (ROW, {**ROW, "filed_on": "not-a-date"})
    fin = FundamentalsInput(rows=rows, snapshot_id="snap:f", source="test")
    r = fundamental.run(_freq(400), fin, CFG, price=D(250), price_ref="snap:px")
    assert any("rejected" in m for m in r.missing_data)
    assert (
        any("stale" in m for m in r.missing_data) and r.data_freshness["fundamentals"].ok is False
    )
    assert r.view is not None and r.view.bias is not Bias.BULL  # stale data never bullish
    assert fundamental.run(_freq(), None, CFG, price=D(1)).status == "insufficient_data"


# ── news ──────────────────────────────────────────────────────────────────────────────────────
def test_news_lists_items_with_sources_and_event_risk() -> None:
    req = _freq()
    items = (
        NewsItem(
            1, "Results beat estimates", "https://x/1", req.now - timedelta(hours=2), 1, "high"
        ),
        NewsItem(2, "Old story", "https://x/2", req.now - timedelta(days=30), 2, "low"),
    )
    ev = (
        EventItem(req.now + timedelta(days=1), "RBI policy", "high", "IN"),
        EventItem(req.now - timedelta(days=1), "Past event", "high", "IN"),
    )
    r = news.run(req, NewsInput(True, items, ev, "snap:news"), CFG)
    assert r.status == "ok" and r.view is not None and r.view.bias is Bias.NEUTRAL
    assert "news:1" in r.evidence_refs and "news:2" not in r.evidence_refs
    assert [f.source for f in r.facts if f.key == "news.1"] == ["news:1"]
    assert len(r.risks) == 1 and "RBI policy" in r.risks[0]


def test_news_feed_down_is_partial() -> None:
    r = news.run(_freq(), NewsInput(False, (), (), "snap:n", ("rss-a",)), CFG)
    assert r.status == "partial" and len(r.missing_data) == 2
    assert news.run(_freq(), None, CFG).status == "insufficient_data"


# ── options ───────────────────────────────────────────────────────────────────────────────────
def test_options_chain_metrics_and_walls() -> None:
    req = _freq()
    ci = ChainInput(
        chain(),
        EXPIRY,
        req.now - timedelta(minutes=2),
        "snap:chain",
        tuple(D(10 + i % 10) for i in range(60)),
    )
    r = options.run(req, ci, CFG)
    _grounded(r)
    calcs = {c.id: c.value for c in r.calculations}
    assert calcs["pcr_oi"] == D("0.857")  # put OI 2400 / call OI 2800
    assert {(lv.kind, lv.price) for lv in r.levels} == {("support", D(90)), ("resistance", D(110))}
    assert "iv_rank" in calcs and r.view is not None and r.view.bias is Bias.NEUTRAL


def test_options_without_chain_or_stale() -> None:
    req = _freq()
    assert options.run(req, None, CFG).status == "insufficient_data"
    stale = ChainInput(chain(), EXPIRY, req.now - timedelta(hours=3), "snap:c")
    r = options.run(req, stale, CFG)
    assert r.status == "partial" and r.levels == ()
    future = ChainInput(chain(), EXPIRY, req.now + timedelta(minutes=1), "snap:c")
    assert options.run(req, future, CFG).status == "insufficient_data"


# ── fund + tech ───────────────────────────────────────────────────────────────────────────────
def test_fundtech_combines_and_reports_disagreement() -> None:
    bs = bars(300)
    req = request(bs, horizon="long_term")
    tech = technical.run(req, series(bs), CFG)
    good = FundamentalsInput(
        rows=({**ROW, "period_end": "2025-09-30", "filed_on": str(date(2025, 10, 1))},),
        snapshot_id="snap:f",
        source="t",
    )
    fund = fundamental.run(req, good, CFG, price=bs[-1].close, price_ref="snap:bars:1")
    r = fundtech.run(req, fund, tech, CFG)
    facts = {f.key: f.value for f in r.facts}
    assert facts["t_pass"] is True and facts["f_pass"] is True  # score 90/100, no red flags
    assert r.status == "ok" and r.view is not None and r.view.bias is Bias.BULL
    assert set(r.view.snapshot_ids) == {"snap:f", "snap:bars:1"}
    flagged = FundamentalsInput(
        rows=({**ROW, "cfo_cr": "30", "period_end": "2025-09-30", "filed_on": "2025-10-01"},),
        snapshot_id="snap:f2",
        source="t",
    )
    fund_bad = fundamental.run(req, flagged, CFG, price=bs[-1].close, price_ref="snap:bars:1")
    r2 = fundtech.run(req, fund_bad, tech, CFG)
    assert r2.view is not None and r2.view.bias is Bias.BEAR
    assert any("disagree" in x for x in r2.risks)


def test_fundtech_needs_both_inputs() -> None:
    bs = bars(300)
    req = request(bs)
    tech = technical.run(req, series(bs), CFG)
    none = fundamental.run(req, None, CFG, price=None)
    r = fundtech.run(req, none, tech, CFG)
    assert r.status == "insufficient_data" and r.missing_data == (
        "fundamental-trader: insufficient_data",
    )


def test_capabilities_cover_the_traders() -> None:
    caps = capabilities()
    assert tuple(c.id for c in caps) == SPECIALIST_IDS
    assert all(c.needs and c.note for c in caps)


@pytest.mark.parametrize("horizon", ["intraday", "swing", "long_term"])
def test_every_adapter_returns_a_valid_result_per_horizon(horizon: str) -> None:
    bs = bars(250)
    req = request(bs, horizon=horizon)
    assert technical.run(req, series(bs), CFG).agent == "technical-trader"
    assert news.run(req, NewsInput(True, (), (), "s"), CFG).agent == "news-trader"
