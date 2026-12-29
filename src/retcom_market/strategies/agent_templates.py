"""Per-agent strategy templates (docs/agents/ARCHITECTURE.md §5.1, 14-cell map).

Ports of the advisor scanner setups (S1 pullback, S2 52-week breakout, P3 quality) and the new
cells. Same rules as ``templates.py``: ≤ 5 tunable params, Decimal, look-ahead-safe ``Context``,
levels from code, defined risk (stop at entry). Every template starts as a ``candidate`` version:
nothing here trades until it passes the backtest gates, paper Gate 6 and the user's approval.

Data gap (ARCHITECTURE §7): the fundamentals store holds annual filings with a ``filed_on`` date
and no time of day, so results-driven templates react on the first session after ``filed_on``
(D+1) and "growth" is year-on-year from the latest filing until a quarterly feed exists.

Knowledge: 05-technical-analysis/trading-setups.md (ORB), 20-recommendation-playbooks/
{intraday,swing-positional,long-term-investing}-playbook.md, 19-events/results-season-playbook.md
(reaction scoring, PEAD), 03-fundamental-analysis/{key-ratios,earnings-quality-red-flags,
quarterly-results}.md, 05-technical-analysis/breadth-and-relative-strength.md.
"""

from __future__ import annotations

import bisect
from collections.abc import Callable, Mapping, Sequence
from datetime import date, time
from decimal import Decimal
from typing import Any

from retcom_market.advisor import indicators as ind
from retcom_market.advisor.costs import Segment
from retcom_market.advisor.indicators import Bar
from retcom_market.strategies import factors as fx
from retcom_market.strategies.base import (
    Context,
    Forming,
    Param,
    Params,
    Signal,
    Style,
    Timeframe,
)

D = Decimal
MIN_TURNOVER_CR = D(10)
FIRST_15_SHARE = D("0.15")  # typical share of a day's volume traded 09:15-09:30
MAX_INTRADAY = 3


def _targets(e: Decimal, s: Decimal, r1: Decimal, r2: Decimal) -> tuple[tuple[Decimal, int], ...]:
    risk, sign = abs(e - s), 1 if e > s else -1
    t1, t2 = fx.tick(e + sign * risk * r1), fx.tick(e + sign * risk * r2)
    return ((t1, 50), (t2, 50)) if t1 != t2 else ((t1, 100),)


def _liquid(bars: Sequence[Bar], n: int) -> bool:
    return len(bars) >= n and fx.turnover_cr(bars) >= MIN_TURNOVER_CR


def _first_of_month(ctx: Context) -> bool:
    nb = ctx.index.get("NIFTY", ())
    return len(nb) >= 2 and fx.ist_day(nb[-1]).month != fx.ist_day(nb[-2]).month


def _ret(bars: Sequence[Bar], n: int) -> Decimal | None:
    if len(bars) <= n or bars[-n - 1].close <= 0:
        return None
    return fx.memo(bars, f"ret{n}", lambda: (bars[-1].close / bars[-n - 1].close - 1) * 100)


def rs_ranks(ctx: Context, n: int = 126) -> dict[str, Decimal]:
    """Percentile (0-100) of each symbol's ``n``-day return within today's universe."""
    rets = {s: r for s, b in ctx.bars.items() if (r := _ret(b, n)) is not None}
    vals = sorted(rets.values())
    return {s: D(bisect.bisect_right(vals, r)) / len(vals) * 100 for s, r in rets.items()}


def weekly_atr(bars: Sequence[Bar], n: int = 14) -> Decimal | None:
    from retcom_market.advisor.scan import weekly_bars

    return fx.last(ind.atr(weekly_bars(bars[-(n * 5 * 3) :]), n))


def growth_pct(row: Mapping[str, Any]) -> Decimal | None:
    rev, prev = row.get("revenue_cr"), row.get("revenue_prev_cr")
    if rev is None or not prev or D(str(prev)) <= 0:
        return None
    return (D(str(rev)) / D(str(prev)) - 1) * 100


def reaction_index(bars: Sequence[Bar], filed_on: date) -> int | None:
    """Index of the first session after ``filed_on`` (the reaction day T; time unknown → D+1)."""
    for i in range(len(bars) - 1, 0, -1):
        if fx.ist_day(bars[i]) > filed_on >= fx.ist_day(bars[i - 1]):
            return i
    return None


# ── shared opening-range breakout (15-min OR, knowledge trading-setups.md §1) ─────────────────
def _orb(
    ctx: Context,
    p: Params,
    keep: Callable[[str, Sequence[Bar]], tuple[bool, str, int]],
    tag: str,
) -> list[Signal]:
    """``keep(sym, daily)`` → (ok, reason, direction) with direction +1 long-only, -1 short-only,
    0 either way. Needs ``rvol``, ``target_r``, ``max_or_atr`` and ``gap_min`` in ``p``."""
    up = fx.nifty_uptrend(ctx.index)
    picks: list[tuple[Decimal, Signal]] = []
    for sym, bars in ctx.bars.items():
        if not _liquid(bars, 21):
            continue
        prev, op = bars[-1].close, ctx.open_today(sym)
        if op is None or prev <= 0 or abs((op / prev - 1) * 100) < p["gap_min"]:
            continue
        ok, why, direction = keep(sym, bars)
        if not ok:
            continue
        m = ctx.intraday(sym)
        if len(m) < 10:
            continue
        atr = fx.atr_last(bars)
        hi, lo = max(x.high for x in m), min(x.low for x in m)
        if atr is None or hi - lo <= 0 or hi - lo > atr * p["max_or_atr"]:
            continue
        av = fx.avg_volume(bars)
        rv = D(sum(x.volume for x in m)) / (av * FIRST_15_SHARE) if av else D(0)
        vw = fx.last(ind.vwap(m))
        if rv < p["rvol"] or vw is None:
            continue
        last = m[-1].close
        if last > vw and up and direction >= 0:
            e, s, side = fx.tick(hi * D("1.0005")), fx.tick(lo), "buy"
        elif last < vw and not up and direction <= 0:
            e, s, side = fx.tick(lo * D("0.9995")), fx.tick(hi), "sell"
        else:
            continue
        if e == s:
            continue
        picks.append(
            (
                rv,
                Signal(
                    sym,
                    side,  # type: ignore[arg-type]
                    "stop",
                    e,
                    s,
                    _targets(e, s, p["target_r"], p["target_r"]),
                    valid_days=0,
                    holding_days_max=0,
                    segment=Segment.INTRADAY,
                    reasons=(
                        f"{tag}: 15-min opening-range breakout, {rv:.1f}x early volume",
                        f"{'above' if side == 'buy' else 'below'} VWAP; NIFTY "
                        f"{'above' if up else 'below'} its 50-day SMA",
                        *((why,) if why else ()),
                    ),
                ),
            )
        )
    picks.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in picks[:MAX_INTRADAY]]


_ORB_PARAMS: tuple[Param, ...] = (
    Param("gap_min", D("0.3"), D(2), D("0.5"), D("0.1"), "min opening gap % (pre-filter)"),
    Param("rvol", D("1.2"), D(3), D("1.5"), D("0.1"), "first-15-min volume vs normal"),
    Param("target_r", D("1.5"), D(3), D(2), D("0.5"), "target in R"),
    Param("max_or_atr", D("0.4"), D(1), D("0.75"), D("0.05"), "max OR width in daily ATRs"),
)


# ── Technical Trader ────────────────────────────────────────────────────────────────────────
class TechOrb:
    """Intraday I1: 15-min opening-range breakout on liquid stocks in the index's direction
    (long above VWAP when NIFTY > SMA50, short below VWAP when it is under). Stop = other side
    of the range (range ≤ ``max_or_atr`` × daily ATR), target ``target_r``; flat by 15:15."""

    id = "tech_orb"
    agent = "technical-trader"
    style: Style = "intraday"
    timeframe: Timeframe = "1m"
    decide_at = time(9, 30)
    needs = frozenset({"intraday"})
    params = _ORB_PARAMS

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        return _orb(ctx, p, lambda _s, _b: (True, "", 0), "technical")


class TechPullback:
    """Swing S1 (port of the advisor scanner): uptrend (close > SMA200, EMA20 > EMA50, SMA50
    rising), relative strength ≥ ``rs_min`` percentile, a dip into the EMA20/50 zone in the last
    3 days with RSI14 in ``rsi_lo``..``rsi_hi``, and today closes above yesterday's high.
    Buy-stop above the high; stop under the 5-day low (risk 1-3 ATR); 2R / ``target_r``."""

    id = "tech_pullback"
    agent = "technical-trader"
    style: Style = "swing"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs: frozenset[str] = frozenset()
    params: tuple[Param, ...] = (
        Param("rs_min", D(50), D(90), D(70), D(10), "min 6-month RS percentile"),
        Param("rsi_lo", D(30), D(45), D(40), D(5), "RSI floor on the dip"),
        Param("rsi_hi", D(50), D(65), D(55), D(5), "RSI cap on the dip"),
        Param("target_r", D(2), D(4), D(3), D(1), "final target in R"),
        Param("hold", D(10), D(30), D(20), D(5), "max holding days"),
    )

    @staticmethod
    def _trend(b: Sequence[Bar]) -> tuple[Decimal | None, ...]:
        """SMA200, SMA50, SMA50 five days ago, EMA20, EMA50, RSI14 on the last 260 closes."""
        c = fx.closes(b[-260:])
        s50 = ind.sma(c, 50)
        return (ind.sma(c, 200)[-1], s50[-1], s50[-6], ind.ema(c, 20)[-1], ind.ema(c, 50)[-1],
                ind.rsi(c, 14)[-1])  # fmt: skip

    def _filters(
        self, b: Sequence[Bar], p: Params, rs: Decimal
    ) -> tuple[Decimal, Decimal, Decimal, Decimal] | None:
        """Everything but the trigger: liquid, RS, uptrend, a dip into EMA20/50 in the last 3
        days with RSI in band. Returns (EMA20, EMA50, RSI14, ATR) or None."""
        if not _liquid(b, 260) or rs < p["rs_min"]:
            return None
        s200, s50, s50_5, e20, e50, r14 = fx.memo(b, "pullback", lambda: self._trend(b))
        a = fx.atr_last(b)
        if (
            s200 is None
            or s50 is None
            or s50_5 is None
            or e20 is None
            or e50 is None
            or r14 is None
            or a is None
            or not (b[-1].close > s200 and e20 > e50 and s50 > s50_5)
        ):
            return None
        touched = any(x.low <= max(e20, e50) for x in b[-3:])
        if not (touched and p["rsi_lo"] <= r14 <= p["rsi_hi"]):
            return None
        return e20, e50, r14, a

    def setup(self, ctx: Context, p: Params) -> list[Forming]:
        """Filters pass, trigger (close above the prior day's high) not yet."""
        rs = rs_ranks(ctx)
        out = []
        for sym, b in ctx.bars.items():
            f = self._filters(b, p, rs.get(sym, D(0)))
            if f is None or b[-1].close > b[-2].high:
                continue
            out.append(
                Forming(
                    sym,
                    "buy",
                    "close above the day's high",
                    b[-1].high,
                    (f"pullback to EMA20/50, RSI {f[2]:.0f}, RS {rs[sym]:.0f}",),
                )
            )
        return out

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        rs = rs_ranks(ctx)
        out: list[tuple[Decimal, Signal]] = []
        for sym, b in ctx.bars.items():
            f = self._filters(b, p, rs.get(sym, D(0)))
            if f is None or not b[-1].close > b[-2].high:
                continue
            e20, e50, r14, a = f
            e = fx.tick(b[-1].high + a / 10)
            s = fx.tick(min(x.low for x in b[-5:]) - a / 4)
            if not (a <= e - s <= 3 * a and s < min(e20, e50) * D("1.05")):
                continue
            out.append(
                (
                    rs[sym],
                    Signal(
                        sym,
                        "buy",
                        "stop",
                        e,
                        s,
                        _targets(e, s, D(2), p["target_r"]),
                        2,
                        int(p["hold"]),
                        Segment.DELIVERY,
                        (
                            f"trend pullback to EMA20/50, RSI {r14:.0f}, RS {rs[sym]:.0f}",
                            "uptrend: close > SMA200, EMA20 > EMA50, SMA50 rising",
                            "reversal: close above yesterday's high",
                        ),
                    ),
                )
            )
        out.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in out]


class Tech52wkBreakout:
    """Swing S2 (port): close within ``near_pct``% of the 52-week high on ≥ ``vol_mult`` × the
    50-day average volume, above SMA50. Buy-stop above the high; stop under the 10-day low
    (risk 1-3 ATR); 2R / ``target_r``."""

    id = "tech_52wk_breakout"
    agent = "technical-trader"
    style: Style = "swing"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs: frozenset[str] = frozenset()
    params: tuple[Param, ...] = (
        Param("vol_mult", D("1.2"), D(3), D("1.5"), D("0.1"), "volume vs 50-day average"),
        Param("near_pct", D("0.5"), D(3), D(1), D("0.5"), "max % below the 52-week high"),
        Param("target_r", D(2), D(4), D(3), D(1), "final target in R"),
        Param("hold", D(10), D(30), D(20), D(5), "max holding days"),
    )

    def _filters(self, b: Sequence[Bar], p: Params) -> tuple[Decimal, Decimal, Decimal] | None:
        """Everything but the volume trigger: liquid, close within ``near_pct``% of the 52-week
        high, above SMA50. Returns (52-week high, volume multiple, ATR) or None."""
        if not _liquid(b, 253):
            return None
        hi252 = max(x.high for x in b[-252:])
        v50 = fx.avg_volume(b[:-1], 50)
        s50, a = fx.sma_last(b, 50), fx.atr_last(b)
        if s50 is None or a is None or not v50:
            return None
        if b[-1].close < hi252 * (1 - p["near_pct"] / 100) or b[-1].close <= s50:
            return None
        return hi252, D(b[-1].volume) / v50, a

    def setup(self, ctx: Context, p: Params) -> list[Forming]:
        """Near the 52-week high above SMA50, volume not yet ``vol_mult`` x average."""
        out = []
        for sym, b in ctx.bars.items():
            f = self._filters(b, p)
            if f is None or f[1] >= p["vol_mult"]:
                continue
            out.append(
                Forming(
                    sym,
                    "buy",
                    f"volume >= {p['vol_mult']}x the 50-day average",
                    f[0],
                    (f"close within {p['near_pct']}% of the 52-week high, above SMA50",),
                )
            )
        return out

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        out: list[tuple[Decimal, Signal]] = []
        for sym, b in ctx.bars.items():
            f = self._filters(b, p)
            if f is None or f[1] < p["vol_mult"]:
                continue
            vx, a = f[1], f[2]
            e = fx.tick(b[-1].high + a / 10)
            s = fx.tick(min(x.low for x in b[-10:]) - a / 4)
            if not a <= e - s <= 3 * a:
                continue
            out.append(
                (
                    vx,
                    Signal(
                        sym,
                        "buy",
                        "stop",
                        e,
                        s,
                        _targets(e, s, D(2), p["target_r"]),
                        2,
                        int(p["hold"]),
                        Segment.DELIVERY,
                        (f"52-week-high breakout on {vx:.1f}x volume", "above SMA50"),
                    ),
                )
            )
        out.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in out]


class TechTrendHold:
    """Long term: first session of the month, buy the ``top_k`` stocks by 6-month relative
    strength among those in a confirmed trend (close > SMA50 > SMA200). Stop ``stop_pct`` below
    entry, target ``target_pct``, time exit after ``hold`` sessions."""

    id = "tech_trend_hold"
    agent = "technical-trader"
    style: Style = "long_term"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs: frozenset[str] = frozenset()
    params: tuple[Param, ...] = (
        Param("top_k", D(3), D(10), D(5), D(1), "stocks bought per month"),
        Param("stop_pct", D(10), D(25), D(15), D(1), "stop below entry (%)"),
        Param("target_pct", D(25), D(80), D(40), D(5), "target above entry (%)"),
        Param("hold", D(60), D(250), D(120), D(10), "max holding (sessions)"),
    )

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        if not _first_of_month(ctx) or not fx.nifty_uptrend(ctx.index, 200):
            return []
        rs = rs_ranks(ctx)
        ranked = []
        for sym, b in ctx.bars.items():
            if not _liquid(b, 201) or sym not in rs:
                continue
            s50, s200 = fx.sma_last(b, 50), fx.sma_last(b, 200)
            if s50 is None or s200 is None or not b[-1].close > s50 > s200:
                continue
            ranked.append((rs[sym], sym))
        ranked.sort(reverse=True)
        return [
            _lt_signal(
                ctx,
                sym,
                p,
                (f"6-month RS percentile {r:.0f}", "trend: close > SMA50 > SMA200; NIFTY > SMA200"),
            )
            for r, sym in ranked[: int(p["top_k"])]
        ]


def _lt_signal(ctx: Context, sym: str, p: Params, why: tuple[str, ...]) -> Signal:
    c = ctx.bars[sym][-1].close
    e = fx.tick(c * D("1.01"))  # marketable buy-limit for the next open
    return Signal(
        sym,
        "buy",
        "limit",
        e,
        fx.tick(e * (1 - p["stop_pct"] / 100)),
        ((fx.tick(e * (1 + p["target_pct"] / 100)), 100),),
        2,
        int(p["hold"]),
        Segment.DELIVERY,
        why,
    )


# ── Fundamental Trader ──────────────────────────────────────────────────────────────────────
class FundResultsDay:
    """Intraday on the first session after a results filing (time unknown → D+1; the loader's
    ``filed_on`` is already that usable-from day, so this is the first session on or after
    ``filed_on``. Milestone E fixed a one-session delay here): trade the
    15-min opening-range breakout in the direction of the surprise — long only when revenue grew
    ≥ ``g_min``% with no red flags, short only when the company is loss-making or flagged."""

    id = "fund_results_day"
    agent = "fundamental-trader"
    style: Style = "intraday"
    timeframe: Timeframe = "1m"
    decide_at = time(9, 30)
    needs = frozenset({"fundamentals", "intraday"})
    params: tuple[Param, ...] = (
        Param("gap_min", D(1), D(4), D("1.5"), D("0.5"), "min opening gap %"),
        Param("rvol", D("1.5"), D(4), D(2), D("0.5"), "first-15-min volume vs normal"),
        Param("target_r", D("1.5"), D(3), D(2), D("0.5"), "target in R"),
        Param("max_or_atr", D("0.5"), D("1.5"), D(1), D("0.1"), "max OR width in daily ATRs"),
        Param("g_min", D(5), D(30), D(10), D(5), "min revenue growth % for a long"),
    )

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        def keep(sym: str, bars: Sequence[Bar]) -> tuple[bool, str, int]:
            row = ctx.fundamentals.get(sym)
            filed = row.get("filed_on") if row is not None else None
            # today is the first session on or after the usable-from day (weekend/holiday
            # filings included): the last completed session is before it
            if row is None or filed is None or not fx.ist_day(bars[-1]) < filed <= ctx.day:
                return False, "", 0
            g, flags = growth_pct(row), fx.red_flags(row)
            if flags:
                return True, "results with red flags: " + ",".join(flags), -1
            if g is not None and g >= p["g_min"]:
                return True, f"results filed {row['filed_on']}: revenue {g:+.0f}% YoY", 1
            return False, "", 0

        return _orb(ctx, p, keep, "results day")


class FundEarningsAccel:
    """Swing after a filing: within ``fresh`` sessions of a results filing, revenue growth ≥
    ``g_min``% YoY, fundamental score ≥ ``fund_min`` and no red flags, and price confirms (close
    above SMA50 and above the reaction-day close). Buy-stop above today's high; stop 2 ATR;
    2R / ``target_r``; ≤ 20 sessions. (Annual data until quarterly results are stored.)"""

    id = "fund_earnings_accel"
    agent = "fundamental-trader"
    style: Style = "swing"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs = frozenset({"fundamentals"})
    params: tuple[Param, ...] = (
        Param("g_min", D(10), D(40), D(15), D(5), "min revenue growth % YoY"),
        Param("fund_min", D(40), D(70), D(50), D(10), "min fundamental score"),
        Param("fresh", D(3), D(20), D(10), D(1), "sessions since the filing"),
        Param("target_r", D(2), D(4), D(3), D(1), "final target in R"),
    )

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        out: list[tuple[Decimal, Signal]] = []
        for sym, b in ctx.bars.items():
            row = ctx.fundamentals.get(sym)
            if row is None or not _liquid(b, 60):
                continue
            t = reaction_index(b, row["filed_on"]) if row.get("filed_on") else None
            if t is None or not 0 <= len(b) - 1 - t <= int(p["fresh"]):
                continue
            g = growth_pct(row)
            if g is None or g < p["g_min"]:
                continue
            ok, why = fx.passes_fundamentals(ctx.fundamentals, sym, b[-1].close, p["fund_min"])
            s50, a = fx.sma_last(b, 50), fx.atr_last(b)
            if not ok or s50 is None or a is None:
                continue
            if b[-1].close <= s50 or b[-1].close <= b[t].close:
                continue
            e = fx.tick(b[-1].high * D("1.001"))
            s = fx.tick(e - 2 * a)
            out.append(
                (
                    g,
                    Signal(
                        sym,
                        "buy",
                        "stop",
                        e,
                        s,
                        _targets(e, s, D(2), p["target_r"]),
                        3,
                        20,
                        Segment.DELIVERY,
                        (
                            f"revenue {g:+.0f}% YoY, filed {row['filed_on']}",
                            why,
                            "price confirms: above SMA50 and the reaction-day close",
                        ),
                    ),
                )
            )
        out.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in out]


class FundQualityValue:
    """Long term P3 (port, monthly): quality at a fair price — fundamental score ≥ ``fund_min``,
    no red flags, earnings yield ≥ ``ey_min``%, close above SMA200. Top ``top_k`` by score.
    Stop ``atr_mult`` × weekly ATR, targets 2.5R / 4R, hold ≤ 250 sessions."""

    id = "fund_quality_value"
    agent = "fundamental-trader"
    style: Style = "long_term"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs = frozenset({"fundamentals"})
    params: tuple[Param, ...] = (
        Param("fund_min", D(50), D(80), D(60), D(5), "min fundamental score"),
        Param("ey_min", D(2), D(8), D(4), D(1), "min earnings yield %"),
        Param("atr_mult", D(2), D(4), D("2.5"), D("0.5"), "stop in weekly ATRs"),
        Param("top_k", D(3), D(10), D(5), D(1), "stocks bought per month"),
    )

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        if not _first_of_month(ctx):
            return []
        ranked: list[tuple[int, str, str]] = []
        for sym, b in ctx.bars.items():
            row = ctx.fundamentals.get(sym)
            if row is None or not _liquid(b, 201):
                continue
            px = b[-1].close
            ok, why = fx.passes_fundamentals(ctx.fundamentals, sym, px, p["fund_min"])
            s200 = fx.sma_last(b, 200)
            pat, sh = row.get("pat_cr"), row.get("shares_cr")
            ey = D(str(pat)) / D(str(sh)) / px * 100 if pat and sh and px > 0 else None
            if not ok or s200 is None or px <= s200 or ey is None or ey < p["ey_min"]:
                continue
            ranked.append((fx.fundamental_score(row, px), sym, f"{why}; earnings yield {ey:.1f}%"))
        ranked.sort(reverse=True)
        out = []
        for _, sym, why in ranked[: int(p["top_k"])]:
            b = ctx.bars[sym]
            wa = weekly_atr(b)
            if wa is None:
                continue
            e = fx.tick(b[-1].close * D("1.01"))
            s = fx.tick(e - p["atr_mult"] * wa)
            if s <= 0:
                continue
            out.append(
                Signal(
                    sym,
                    "buy",
                    "limit",
                    e,
                    s,
                    _targets(e, s, D("2.5"), D(4)),
                    2,
                    250,
                    Segment.DELIVERY,
                    (why, "above 200-day SMA"),
                )
            )
        return out


# ── News Trader (results = the scheduled news event) ────────────────────────────────────────
def _reaction_ok(b: Sequence[Bar], t: int, gap_min: Decimal, vol_x: Decimal) -> str | None:
    """Strong positive reaction on day T (results-season-playbook §3): gap up ≥ gap_min%, close
    in the top 25% of the day's range, volume ≥ vol_x × the prior 20-day average."""
    day, prev = b[t], b[t - 1].close
    rng = day.high - day.low
    av = fx.avg_volume(b[:t])
    if prev <= 0 or rng <= 0 or not av:
        return None
    gap, vx = (day.open / prev - 1) * 100, D(day.volume) / av
    if gap < gap_min or (day.close - day.low) / rng < D("0.75") or vx < vol_x:
        return None
    return f"results reaction: gap {gap:+.1f}%, close in top quarter, {vx:.1f}x volume"


class NewsResultsDrift:
    """Swing PEAD (results-season-playbook §4): after a strong positive results reaction on day
    T, buy the break of T's high within 5 sessions; stop under T's low; target ``target_r``;
    ≤ ``hold`` sessions."""

    id = "news_results_drift"
    agent = "news-trader"
    style: Style = "swing"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs = frozenset({"fundamentals"})
    params: tuple[Param, ...] = (
        Param("gap_min", D(2), D(6), D(3), D("0.5"), "min results-day gap %"),
        Param("vol_x", D(2), D(5), D(3), D("0.5"), "results-day volume vs 20-day avg"),
        Param("target_r", D(2), D(4), D(3), D("0.5"), "target in R"),
        Param("hold", D(5), D(20), D(15), D(5), "max holding days"),
    )

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        out: list[Signal] = []
        for sym, b in ctx.bars.items():
            row = ctx.fundamentals.get(sym)
            if row is None or not row.get("filed_on") or not _liquid(b, 30):
                continue
            t = reaction_index(b, row["filed_on"])
            if t is None or not 1 <= len(b) - 1 - t <= 5:
                continue
            why = _reaction_ok(b, t, p["gap_min"], p["vol_x"])
            if why is None or fx.red_flags(row) or b[-1].close < b[t].low:
                continue
            e, s = fx.tick(b[t].high * D("1.001")), fx.tick(b[t].low * D("0.995"))
            if b[-1].high >= e or e <= s:
                continue  # already broke out (would chase) or bad levels
            out.append(
                Signal(
                    sym,
                    "buy",
                    "stop",
                    e,
                    s,
                    _targets(e, s, D(2), p["target_r"]),
                    3,
                    int(p["hold"]),
                    Segment.DELIVERY,
                    (why, "entry: break of the results-day high (PEAD)"),
                )
            )
        return out


class NewsReratingHold:
    """Long term: a results re-rating that holds. Strong positive reaction on T (gap ≥
    ``gap_min``%), revenue growth ≥ ``g_min``% and no red flags, and exactly 10 sessions later
    the stock still closes above T's high. Stop under T's low; target ``target_pct``."""

    id = "news_rerating_hold"
    agent = "news-trader"
    style: Style = "long_term"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs = frozenset({"fundamentals"})
    CONFIRM = 10
    params: tuple[Param, ...] = (
        Param("gap_min", D(3), D(8), D(4), D(1), "min results-day gap %"),
        Param("g_min", D(5), D(30), D(10), D(5), "min revenue growth % YoY"),
        Param("target_pct", D(25), D(80), D(40), D(5), "target above entry (%)"),
        Param("hold", D(60), D(180), D(90), D(10), "max holding (sessions)"),
    )

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        out: list[Signal] = []
        for sym, b in ctx.bars.items():
            row = ctx.fundamentals.get(sym)
            if row is None or not row.get("filed_on") or not _liquid(b, 40):
                continue
            t = reaction_index(b, row["filed_on"])
            if t is None or len(b) - 1 - t != self.CONFIRM:
                continue
            why = _reaction_ok(b, t, p["gap_min"], D(2))
            g = growth_pct(row)
            if why is None or g is None or g < p["g_min"] or fx.red_flags(row):
                continue
            if b[-1].close <= b[t].high or min(x.low for x in b[t:]) < b[t].low:
                continue
            e = fx.tick(b[-1].close * D("1.01"))
            s = fx.tick(b[t].low * D("0.99"))
            if s >= e:
                continue
            out.append(
                Signal(
                    sym,
                    "buy",
                    "limit",
                    e,
                    s,
                    ((fx.tick(e * (1 + p["target_pct"] / 100)), 100),),
                    2,
                    int(p["hold"]),
                    Segment.DELIVERY,
                    (
                        why,
                        f"revenue {g:+.0f}% YoY; held above the results-day high "
                        f"for {self.CONFIRM} sessions",
                    ),
                )
            )
        return out


# ── Fundamental + Technical Trader ──────────────────────────────────────────────────────────
class FtQualityOrb:
    """Intraday: the 15-min opening-range breakout, long only, and only on quality names
    (fundamental score ≥ ``fund_min``, no red flags) when NIFTY is above its SMA50."""

    id = "ft_quality_orb"
    agent = "fundtech-trader"
    style: Style = "intraday"
    timeframe: Timeframe = "1m"
    decide_at = time(9, 30)
    needs = frozenset({"fundamentals", "intraday"})
    params: tuple[Param, ...] = (
        *_ORB_PARAMS,
        Param("fund_min", D(40), D(70), D(50), D(10), "min fundamental score"),
    )

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        def keep(sym: str, bars: Sequence[Bar]) -> tuple[bool, str, int]:
            ok, why = fx.passes_fundamentals(ctx.fundamentals, sym, bars[-1].close, p["fund_min"])
            return ok, why, 1

        return _orb(ctx, p, keep, "quality name")


ALL_AGENT = (
    TechOrb(),
    TechPullback(),
    Tech52wkBreakout(),
    TechTrendHold(),
    FundResultsDay(),
    FundEarningsAccel(),
    FundQualityValue(),
    NewsResultsDrift(),
    NewsReratingHold(),
    FtQualityOrb(),
)
