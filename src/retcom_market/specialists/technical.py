"""Technical specialist: indicators, trend, levels from daily bars (code only, no LLM).

Reuses ``advisor/indicators`` (SMA, EMA, RSI, MACD, ADX, ATR), ``advisor/regime.classify_trend``,
``advisor/scan.adv_inr`` and the new ``levels`` module. The view rule is a fixed [Strategy] summary
of the facts, not a forecast."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from retcom_market.advisor import indicators as ind
from retcom_market.advisor.models import AgentView, Bias, DataFreshness, Timeframe
from retcom_market.advisor.regime import classify_trend
from retcom_market.advisor.scan import adv_inr
from retcom_market.specialists import levels
from retcom_market.specialists._build import Builder, q
from retcom_market.specialists.config import SpecialistsCfg
from retcom_market.specialists.contract import (
    Hypothesis,
    Level,
    SpecialistId,
    SpecialistResult,
    Status,
    empty,
)
from retcom_market.specialists.inputs import PriceSeries, Request, bar_problems, bars_age

AGENT: SpecialistId = "technical-trader"
KNOWLEDGE = (
    "knowledge/05-technical-analysis/indicators-momentum.md",
    "knowledge/05-technical-analysis/indicators-moving-averages.md",
    "knowledge/05-technical-analysis/support-resistance-trend-volume.md",
    "knowledge/05-technical-analysis/stop-loss-and-targets.md",
)
HORIZON = {
    "intraday": Timeframe.INTRADAY,
    "swing": Timeframe.SWING,
    "long_term": Timeframe.LONG_TERM,
}


def _ret(closes: list[Decimal], n: int) -> Decimal | None:
    if len(closes) <= n or closes[-n - 1] <= 0:
        return None
    return (closes[-1] / closes[-n - 1] - 1) * 100


def run(
    req: Request,
    prices: PriceSeries | None,
    cfg: SpecialistsCfg,
    *,
    index: PriceSeries | None = None,
    started_at: datetime | None = None,
) -> SpecialistResult:
    t0 = started_at or req.now
    tc = cfg.technical
    if prices is None or len(prices.bars) < tc.min_bars:
        have = 0 if prices is None else len(prices.bars)
        return empty(
            AGENT,
            req.instrument,
            "insufficient_data",
            t0,
            req.now,
            missing=(f"daily bars: need {tc.min_bars}, have {have}",),
        )
    problems = bar_problems(prices.bars, req.now)
    if problems:
        return empty(
            AGENT,
            req.instrument,
            "insufficient_data",
            t0,
            req.now,
            missing=tuple(f"daily bars rejected: {p}" for p in problems),
        )
    bars = list(prices.bars)
    fresh, age = bars_age(
        bars, req.now, req.last_session, cfg.freshness.daily_bars_fallback_max_days
    )
    closes = [b.close for b in bars]
    close = closes[-1]
    b = Builder(prices.snapshot_id, bars[-1].ts)
    missing: list[str] = []
    b.fact("close", "Last close", close, "INR")
    b.fact("last_session", "Last bar session", bars[-1].ts.date().isoformat())
    sma = {n: ind.sma(closes, n)[-1] if len(closes) >= n else None for n in (20, 50, 200)}
    for n, v in sma.items():
        b.calc(f"sma{n}", f"SMA {n}", f"mean(close, {n})", q(v), "INR")
    b.calc("ema20", "EMA 20", "ema(close, 20)", q(ind.ema(closes, 20)[-1]), "INR")
    rsi = ind.rsi(closes, 14)[-1]
    b.calc("rsi14", "RSI 14 (Wilder)", "rsi(close, 14)", q(rsi, "pct"))
    m_line, m_sig = ind.macd(closes)
    hist = None if m_line[-1] is None or m_sig[-1] is None else m_line[-1] - m_sig[-1]
    b.calc("macd_hist", "MACD histogram (12, 26, 9)", "macd(12,26) - signal(9)", q(hist, "ratio"))
    adx = ind.adx(bars, 14)[-1]
    b.calc("adx14", "ADX 14", "adx(14)", q(adx, "pct"))
    bb_mid, bb_up, bb_lo = (s[-1] for s in ind.bollinger(closes, 20))
    b.calc("bb_upper", "Bollinger upper (20, 2)", "sma20 + 2 * pstdev(close, 20)", q(bb_up), "INR")
    b.calc("bb_lower", "Bollinger lower (20, 2)", "sma20 - 2 * pstdev(close, 20)", q(bb_lo), "INR")
    pct_b = width = None
    if bb_mid and bb_up is not None and bb_lo is not None and bb_up > bb_lo:
        pct_b = (close - bb_lo) / (bb_up - bb_lo)
        width = (bb_up - bb_lo) / bb_mid * 100
    b.calc("bb_pct_b", "Bollinger %B", "(close - lower) / (upper - lower)", q(pct_b, "ratio"))
    b.calc("bb_width", "Bollinger bandwidth", "(upper - lower) / sma20 * 100", q(width, "pct"), "%")
    atr = ind.atr(bars, tc.atr_period)[-1]
    b.calc("atr14", f"ATR {tc.atr_period}", f"atr({tc.atr_period})", q(atr), "INR")
    atr_pct = None if atr is None else atr / close * 100
    b.calc("atr_pct", "ATR as % of close", "atr14 / close * 100", q(atr_pct, "pct"), "%")
    b.calc(
        "adv20_inr",
        "Average daily traded value (20 sessions)",
        "mean(close * volume, 20)",
        q(adv_inr(bars, 20), "price"),
        "INR",
    )
    b.calc(
        "ret_1m", "Return, 21 sessions", "close / close[-21] - 1", q(_ret(closes, 21), "pct"), "%"
    )
    b.calc(
        "ret_3m", "Return, 63 sessions", "close / close[-63] - 1", q(_ret(closes, 63), "pct"), "%"
    )
    yr = bars[-252:]
    b.calc("high_52w", "52-week high", "max(high, 252)", max(x.high for x in yr), "INR")
    b.calc("low_52w", "52-week low", "min(low, 252)", min(x.low for x in yr), "INR")
    if index is not None and len(index.bars) > 63:
        ir = _ret([x.close for x in index.bars], 63)
        sr = _ret(closes, 63)
        rs = None if ir is None or sr is None else sr - ir
        b.calc(
            "rs_3m_vs_index",
            f"3-month return minus {index.symbol}",
            "ret_3m - index_ret_3m",
            q(rs, "pct"),
            "pp",
            {"index": index.snapshot_id},
        )
    trend, trending = classify_trend(bars)
    b.fact("trend", "Trend (close vs SMA50/SMA200, SMA200 slope)", trend)
    if trend == "unknown":
        missing.append("trend: needs 221 daily bars")
    if trending is not None:
        b.fact("trending", "ADX > 25", trending)

    lv: list[Level] = []
    sup = levels.nearest_support(bars, tc.swing_k, tc.swing_lookback)
    res = levels.nearest_resistance(bars, tc.swing_k, tc.swing_lookback)
    k_note = f"fractal k={tc.swing_k}, last {tc.swing_lookback} bars"
    if sup is not None:
        b.calc("support", "Nearest confirmed swing low below close", k_note, sup, "INR")
        lv.append(Level(kind="support", price=sup, basis="support"))
    if res is not None:
        b.calc("resistance", "Nearest confirmed swing high above close", k_note, res, "INR")
        lv.append(Level(kind="resistance", price=res, basis="resistance"))
    if atr is not None:
        mult = tc.atr_stop_mult_long_term if req.horizon == "long_term" else tc.atr_stop_mult_swing
        st = levels.atr_stop(close, atr, mult, tc.tick)
        b.calc(
            "stop_atr",
            f"Long stop: close - {mult} x ATR",
            f"close - {mult} * atr14",
            st,
            "INR",
            {"close": str(close), "atr14": str(q(atr))},
        )
        if st > 0:
            lv.append(Level(kind="stop", price=st, basis="stop_atr", note="ATR method"))
        else:
            missing.append("ATR stop: the range is larger than the price")
        if sup is not None:
            ss = levels.structure_stop(sup, atr, tc.structure_buffer_atr, tc.tick)
            b.calc(
                "stop_structure",
                "Long stop below the swing low",
                f"support - max({tc.structure_buffer_atr} * atr14, tick)",
                ss,
                "INR",
                {"support": str(sup), "atr14": str(q(atr))},
            )
            if ss > 0:
                lv.append(Level(kind="stop", price=ss, basis="stop_structure", note="structure"))

    bias, strength, hyps = Bias.NEUTRAL, Decimal(0), []
    lo, hi = tc.rsi_bull_band
    s50 = sma[50]
    if fresh and s50 is not None and rsi is not None:
        bull = [trend == "up", close > s50, lo <= rsi <= hi]
        bear = [trend == "down", close < s50]
        if all(bull):
            bias, strength = Bias.BULL, Decimal(1)
        elif all(bear):
            bias, strength = Bias.BEAR, Decimal(1)
        else:
            strength = Decimal(0)
        if bias is Bias.BULL and res is not None:
            hyps.append(
                Hypothesis(
                    text="Uptrend intact; the next test is the swing high above.",
                    supports=("trend", "sma50", "rsi14", "resistance"),
                    confirm_if=f"daily close above {res}",
                    invalidate_if="daily close below SMA50"
                    if sup is None
                    else f"close below {sup}",
                )
            )
    if not fresh:
        missing.append(f"daily bars stale: last session {bars[-1].ts.date().isoformat()}")
        lv = []  # no levels from a stale series
    view = AgentView(
        instrument=req.instrument,
        bias=bias,
        strength=strength,
        horizon=HORIZON[req.horizon],
        evidence=(f"trend={trend}", f"close={close}"),
        snapshot_ids=(prices.snapshot_id,) if bias is not Bias.NEUTRAL else (),
    )
    status: Status = "partial" if missing else "ok"
    return SpecialistResult(
        agent=AGENT,
        status=status,
        instrument=req.instrument,
        started_at=t0,
        finished_at=req.now,
        data_freshness={"daily_bars": DataFreshness(age_min=age, ok=fresh)},
        facts=tuple(b.facts),
        calculations=tuple(b.calcs),
        view=view,
        hypotheses=tuple(hyps),
        levels=tuple(lv),
        missing_data=tuple(missing),
        limitations=(
            "Rule-based summary of indicators; not a forecast.",
            "Levels are reference points from past swings, not entry advice.",
        ),
        evidence_refs=(prices.snapshot_id,),
        knowledge_used=KNOWLEDGE,
    )
