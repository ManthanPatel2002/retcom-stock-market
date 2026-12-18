"""The 5 strategy templates the user asked for (strategies/PLAN-5-STYLES.md table).

Each has ≤ 5 tunable parameters with ranges; rules are plain and testable. All are defined-risk
(stop at entry; options are bought or spread, never sold naked). Knowledge used:
12-trading-styles (swing/positional/intraday playbooks), 03-fundamental-analysis (scorecard
pillars), 17-quant (momentum 12-1, walk-forward), 19-events/event-calendar (weekly expiry).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, time, timedelta
from decimal import Decimal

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
    Strategy,
    Style,
    Timeframe,
)
from retcom_market.strategies.synth import weekly_expiry

D = Decimal
MIN_TURNOVER_CR = D(10)  # ₹10 cr/day average traded value: liquid enough for paper size


def _r_targets(
    entry: Decimal, stop: Decimal, r1: Decimal, r2: Decimal
) -> tuple[tuple[Decimal, int], ...]:
    risk = abs(entry - stop)
    sign = 1 if entry > stop else -1
    t1, t2 = fx.tick(entry + sign * risk * r1), fx.tick(entry + sign * risk * r2)
    return ((t1, 50), (t2, 50)) if t1 != t2 else ((t1, 100),)


# 1 ─ Swing: fundamentals + breakout ─────────────────────────────────────────────────────────────
class SwingFT:
    """Quality stock (fundamental score ≥ fund_min, no red flags) in an uptrend (close > SMA50 >
    SMA200, NIFTY > its SMA50) closes at a ``lookback``-day high on ≥ 1.5× average volume.
    Buy-stop just above the day's high; stop ``atr_mult`` × ATR14 below entry; half at 1.5R, rest
    at ``target_r``; exit after ``hold`` days at most."""

    id = "swing_ft"
    agent = "fundtech-trader"
    style: Style = "swing"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs = frozenset({"fundamentals"})
    params: tuple[Param, ...] = (
        Param("lookback", D(20), D(55), D(20), D(5), "breakout window (days)"),
        Param("atr_mult", D("1.5"), D("3"), D(2), D("0.5"), "stop distance in ATRs"),
        Param("target_r", D(2), D(4), D(3), D(1), "final target in R"),
        Param("hold", D(5), D(20), D(10), D(5), "max holding days"),
        Param("fund_min", D(40), D(70), D(50), D(10), "min fundamental score"),
    )

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        if not fx.nifty_uptrend(ctx.index):
            return []
        n = int(p["lookback"])
        out: list[tuple[Decimal, Signal]] = []
        for sym, bars in ctx.bars.items():
            if len(bars) < 201 or fx.turnover_cr(bars) < MIN_TURNOVER_CR:
                continue
            b = bars[-1]
            s50, s200, atr = fx.sma_last(bars, 50), fx.sma_last(bars, 200), fx.atr_last(bars)
            if s50 is None or s200 is None or atr is None or not b.close > s50 > s200:
                continue
            prior_high = max(x.high for x in bars[-n - 1 : -1])
            vol_x = D(b.volume) / fx.avg_volume(bars[:-1]) if fx.avg_volume(bars[:-1]) else D(0)
            if b.close <= prior_high or vol_x < D("1.5"):
                continue
            why = ""
            if ctx.fundamentals_mode == "require":
                ok, why = fx.passes_fundamentals(ctx.fundamentals, sym, b.close, p["fund_min"])
                if not ok:
                    continue
            entry = fx.tick(b.high * D("1.001"))
            stop = fx.tick(entry - atr * p["atr_mult"])
            out.append(
                (
                    vol_x,
                    Signal(
                        sym,
                        "buy",
                        "stop",
                        entry,
                        stop,
                        _r_targets(entry, stop, D("1.5"), p["target_r"]),
                        valid_days=3,
                        holding_days_max=int(p["hold"]),
                        segment=Segment.DELIVERY,
                        reasons=(
                            f"{n}-day closing breakout on {vol_x:.1f}x volume",
                            "trend: close > SMA50 > SMA200; NIFTY above SMA50",
                            *((why,) if why else ()),
                        ),
                    ),
                )
            )
        out.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in out]


# 2 ─ Long term: quality + 12-1 momentum, monthly rebalance ─────────────────────────────────────
class LongTermFT:
    """First trading day of each month: among liquid stocks above their 200-day SMA with fundamental
    score ≥ fund_min, buy the ``top_k`` by 12-1 momentum. Stop ``stop_pct`` below entry, target
    ``target_pct`` above, time exit after ``hold`` trading days."""

    id = "longterm_ft"
    agent = "fundtech-trader"
    style: Style = "long_term"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs = frozenset({"fundamentals"})
    params: tuple[Param, ...] = (
        Param("top_k", D(3), D(10), D(5), D(1), "stocks bought per month"),
        Param("fund_min", D(40), D(70), D(55), D(5), "min fundamental score"),
        Param("stop_pct", D(12), D(30), D(20), D(2), "stop below entry (%)"),
        Param("target_pct", D(30), D(100), D(50), D(10), "target above entry (%)"),
        Param("hold", D(120), D(250), D(180), D(10), "max holding (trading days)"),
    )

    @staticmethod
    def _rebalance_day(ctx: Context) -> bool | None:
        """First trading day of the month (IST dates: bar ts is IST midnight = UTC previous
        day). None when the NIFTY series is too short to tell."""
        nb = ctx.index.get("NIFTY", ())
        if len(nb) < 2:
            return None
        return fx.ist_day(nb[-1]).month != fx.ist_day(nb[-2]).month

    def _ranked(self, ctx: Context, p: Params) -> list[tuple[Decimal, str, str]]:
        """The ``top_k`` that pass every filter today, best 12-1 momentum first."""
        ranked: list[tuple[Decimal, str, str]] = []
        for sym, bars in ctx.bars.items():
            if len(bars) < 253 or fx.turnover_cr(bars) < MIN_TURNOVER_CR:
                continue
            s200, mom = fx.sma_last(bars, 200), fx.momentum_12_1(bars)
            if s200 is None or mom is None or bars[-1].close <= s200 or mom <= 0:
                continue
            why = ""
            if ctx.fundamentals_mode == "require":
                ok, why = fx.passes_fundamentals(
                    ctx.fundamentals, sym, bars[-1].close, p["fund_min"]
                )
                if not ok:
                    continue
            ranked.append((mom, sym, why))
        ranked.sort(reverse=True)
        return ranked[: int(p["top_k"])]

    def setup(self, ctx: Context, p: Params) -> list[Forming]:
        """Between rebalances: today's top ``top_k`` pass every filter; the trigger is the
        calendar (the next month's first trading day), so there is no price level."""
        if self._rebalance_day(ctx) is not False:
            return []
        return [
            Forming(
                sym,
                "buy",
                "first trading day of next month (monthly rebalance)",
                None,
                (f"12-1 momentum {mom:.1f}%, rank {i} of {int(p['top_k'])}", "above 200-day SMA",
                 *((why,) if why else ())),
            )
            for i, (mom, sym, why) in enumerate(self._ranked(ctx, p), start=1)
        ]  # fmt: skip

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        if not self._rebalance_day(ctx):
            return []
        out = []
        for mom, sym, why in self._ranked(ctx, p):
            c = ctx.bars[sym][-1].close
            entry = fx.tick(c * D("1.02"))  # marketable buy-limit: fills at the next open
            stop = fx.tick(entry * (1 - p["stop_pct"] / 100))
            tgt = fx.tick(entry * (1 + p["target_pct"] / 100))
            out.append(
                Signal(
                    sym,
                    "buy",
                    "limit",
                    entry,
                    stop,
                    ((tgt, 100),),
                    valid_days=2,
                    holding_days_max=int(p["hold"]),
                    segment=Segment.DELIVERY,
                    reasons=(
                        f"12-1 momentum {mom:.1f}% (top {int(p['top_k'])} this month)",
                        "above 200-day SMA",
                        *((why,) if why else ()),
                    ),
                )
            )
        return out


# 3 ─ Intraday: stock in the news + opening-range breakout ──────────────────────────────────────
class IntradayNews:
    """09:45 IST. Stocks in play: fresh company news in the last 18 h (live) — in backtests the
    standard stand-in: opening gap ≥ ``gap_min``% with first-30-minute volume ≥ ``rvol`` × the
    usual share. No fundamental red flags (when filed data exists). Trade in the gap's direction
    when price holds beyond VWAP: stop-entry beyond the 09:15-09:45 range, stop at the other side
    (range ≤ ``max_or_pct``% of price), target ``target_r``; flat by 15:15."""

    id = "intraday_news"
    agent = "news-trader"
    style: Style = "intraday"
    timeframe: Timeframe = "1m"
    decide_at = time(9, 45)
    needs = frozenset({"fundamentals", "news", "intraday"})
    params: tuple[Param, ...] = (
        Param("gap_min", D(1), D(4), D(2), D("0.5"), "min opening gap %"),
        Param("rvol", D("1.5"), D(4), D(2), D("0.5"), "first-30-min volume vs normal"),
        Param("target_r", D("1.5"), D(3), D(2), D("0.5"), "target in R"),
        Param("max_or_pct", D("1"), D("3"), D("2"), D("0.5"), "max opening-range width %"),
    )
    NEWS_HOURS = 18
    FIRST_30_SHARE = D("0.25")  # ~25% of a day's volume trades in the first 30 minutes (typical)
    MAX_PER_DAY = 3

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        news_syms = self._news_symbols(ctx) if ctx.news_mode == "live" else None
        picks: list[tuple[Decimal, Signal]] = []
        for sym, bars in ctx.bars.items():
            if news_syms is not None and sym not in news_syms:
                continue
            if len(bars) < 21 or fx.turnover_cr(bars) < MIN_TURNOVER_CR:
                continue
            prev, op = bars[-1].close, ctx.open_today(sym)
            if op is None or abs((op / prev - 1) * 100) < p["gap_min"]:
                continue  # cheap pre-filter before loading 1-minute bars
            m = ctx.intraday(sym)
            if len(m) < 20:
                continue
            gap = (m[0].open / prev - 1) * 100
            vol30 = D(sum(x.volume for x in m))
            rv = (
                vol30 / (fx.avg_volume(bars) * self.FIRST_30_SHARE) if fx.avg_volume(bars) else D(0)
            )
            if rv < p["rvol"]:
                continue
            row = ctx.fundamentals.get(sym)
            if row is not None and fx.red_flags(row):
                continue
            hi, lo = max(x.high for x in m), min(x.low for x in m)
            if (hi - lo) / prev * 100 > p["max_or_pct"]:
                continue
            vw = fx.last(ind.vwap(m))
            if vw is None:
                continue
            last = m[-1].close
            tag = "fresh company news" if news_syms is not None else "gap+volume (news stand-in)"
            if gap > 0 and last > vw:
                e, s, side = fx.tick(hi * D("1.0005")), fx.tick(lo), "buy"
            elif gap < 0 and last < vw:
                e, s, side = fx.tick(lo * D("0.9995")), fx.tick(hi), "sell"
            else:
                continue
            if e == s:
                continue
            tgt = _r_targets(e, s, p["target_r"], p["target_r"])
            picks.append(
                (
                    abs(gap) * rv,
                    Signal(
                        sym,
                        side,  # type: ignore[arg-type]
                        "stop",
                        e,
                        s,
                        tgt,
                        valid_days=0,
                        holding_days_max=0,
                        segment=Segment.INTRADAY,
                        reasons=(
                            f"stock in play: {tag}; gap {gap:+.1f}%, {rv:.1f}x early volume",
                            f"holding {'above' if side == 'buy' else 'below'} VWAP",
                            "opening-range (09:15-09:45) breakout entry",
                        ),
                    ),
                )
            )
        picks.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in picks[: self.MAX_PER_DAY]]

    def _news_symbols(self, ctx: Context) -> set[str]:
        since = ctx.asof - timedelta(hours=self.NEWS_HOURS)
        out: set[str] = set()
        for n in ctx.news:
            if n["published_at"] >= since and n.get("impact", 0) >= 2:
                out.update(n.get("symbols", ()))
        return out


def index_vwap(m: Sequence[Bar]) -> Decimal | None:
    """Session VWAP; an index has no volume, so fall back to the mean typical price."""
    vw = fx.last(ind.vwap(m))
    if vw is not None or not m:
        return vw
    return sum(((b.high + b.low + b.close) / 3 for b in m), Decimal(0)) / len(m)


# 4 ─ Intraday index options: buy ATM CE/PE on an index opening-range breakout ─────────────────
class OptionsIntraday:
    """09:45 IST on NIFTY. If the first 30 minutes hold above VWAP (and the daily trend agrees when
    ``trend`` = 1) → buy ATM CE with a stop-entry above the range high; mirror → buy ATM PE.
    Underlying stop at the other side of the range (or ``stop_pct``% if tighter); target
    ``target_r``. Skips days with India VIX above ``vix_max`` and the weekly expiry day."""

    id = "options_intraday"
    agent = "option-trader"
    style: Style = "options_intraday"
    timeframe: Timeframe = "1m"
    decide_at = time(9, 45)
    needs = frozenset({"options", "intraday"})
    params: tuple[Param, ...] = (
        Param("target_r", D("1.5"), D(3), D(2), D("0.5"), "target in R (underlying)"),
        Param("vix_max", D(14), D(26), D(20), D(2), "skip when India VIX is above"),
        Param("min_or_pct", D("0.2"), D("0.8"), D("0.3"), D("0.1"), "min range width %"),
        Param("stop_pct", D("0.3"), D("0.8"), D("0.5"), D("0.1"), "max stop distance %"),
        Param("trend", D(0), D(1), D(1), D(1), "1 = trade only with the daily SMA20 trend"),
    )
    UNDERLYING = "NIFTY"

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        if weekly_expiry(ctx.day) == ctx.day:
            return []
        vix = ctx.index.get("INDIAVIX", ())
        daily = ctx.index.get(self.UNDERLYING, ())
        if not vix or len(daily) < 21 or vix[-1].close > p["vix_max"]:
            return []
        m = ctx.intraday(self.UNDERLYING)
        if len(m) < 20:
            return []
        hi, lo, last = max(x.high for x in m), min(x.low for x in m), m[-1].close
        if (hi - lo) / last * 100 < p["min_or_pct"]:
            return []
        vw = index_vwap(m)
        s20 = fx.sma_last(daily, 20)
        if vw is None or s20 is None:
            return []
        up_ok = p["trend"] == 0 or daily[-1].close > s20
        dn_ok = p["trend"] == 0 or daily[-1].close < s20
        cap = p["stop_pct"] / 100
        if last > vw and up_ok:
            e = fx.tick(hi + 1)
            s = fx.tick(max(lo, e * (1 - cap)))
            side, leg = "buy", ("buy", "CE", 0, 1)
        elif last < vw and dn_ok:
            e = fx.tick(lo - 1)
            s = fx.tick(min(hi, e * (1 + cap)))
            side, leg = "sell", ("buy", "PE", 0, 1)
        else:
            return []
        return [
            Signal(
                self.UNDERLYING,
                side,  # type: ignore[arg-type]
                "stop",
                e,
                s,
                _r_targets(e, s, p["target_r"], p["target_r"]),
                valid_days=0,
                holding_days_max=0,
                segment=Segment.OPTIONS,
                reasons=(
                    f"NIFTY range breakout {'up' if side == 'buy' else 'down'}, VWAP side agrees",
                    f"India VIX {vix[-1].close} ≤ {p['vix_max']}; not expiry day",
                    f"buy ATM {leg[1]} (defined risk: premium)",
                ),
                legs=(leg,),
            )
        ]


# 5 ─ Weekly expiry options: debit spread in a trend, iron fly in a range ──────────────────────
class OptionsWeekly:
    """Day after the previous weekly expiry, 15:45 IST, on NIFTY; held to expiry.
    Trend (ADX14 ≥ ``adx_min``): bull call / bear put debit spread (buy ATM, sell ``width``
    strikes out). Range (ADX14 < ``adx_min``) and India VIX ≤ ``vix_max``: long-winged iron fly
    (sell ATM CE+PE, buy wings ``wing`` strikes out). Max loss is fixed at entry."""

    id = "options_weekly"
    agent = "option-trader"
    style: Style = "options_weekly"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs = frozenset({"options"})
    params: tuple[Param, ...] = (
        Param("adx_min", D(18), D(30), D(22), D(2), "trend vs range split"),
        Param("width", D(2), D(6), D(4), D(1), "debit spread width (strikes)"),
        Param("wing", D(3), D(8), D(5), D(1), "iron fly wing (strikes)"),
        Param("vix_max", D(14), D(24), D(18), D(2), "no iron fly above this VIX"),
    )
    UNDERLYING = "NIFTY"

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        daily = ctx.index.get(self.UNDERLYING, ())
        vix = ctx.index.get("INDIAVIX", ())
        if len(daily) < 60 or not vix:
            return []
        yday = ctx.day - timedelta(days=1)
        prev_exp = weekly_expiry(yday - timedelta(days=6))
        if not (prev_exp < ctx.day and _first_day_after(daily, prev_exp, ctx.day)):
            return []
        expiry = weekly_expiry(ctx.day + timedelta(days=1))
        hold = _weekdays_between(ctx.day, expiry)
        adx = fx.last(ind.adx(daily[-60:]))
        s20 = fx.sma_last(daily, 20)
        if adx is None or s20 is None:
            return []
        c = daily[-1].close
        w = int(p["width"])
        if adx >= p["adx_min"]:
            up = c > s20
            kind = "CE" if up else "PE"
            off = w if up else -w
            legs: tuple[tuple[str, str, int, int], ...] = (
                ("buy", kind, 0, 1),
                ("sell", kind, off, 1),
            )
            label = f"{'bull call' if up else 'bear put'} spread, width {w} strikes"
        elif vix[-1].close <= p["vix_max"]:
            g = int(p["wing"])
            legs = (
                ("sell", "CE", 0, 1),
                ("sell", "PE", 0, 1),
                ("buy", "CE", g, 1),
                ("buy", "PE", -g, 1),
            )
            label = f"iron fly, wings {g} strikes"
        else:
            return []
        # Hold to expiry: the underlying stop/target are far away (exit by time); risk = max loss.
        entry = fx.tick(c * D("1.01"))  # marketable
        return [
            Signal(
                self.UNDERLYING,
                "buy",
                "limit",
                entry,
                fx.tick(c * D("0.7")),
                ((fx.tick(c * D("1.3")), 100),),
                valid_days=1,
                holding_days_max=hold,
                segment=Segment.OPTIONS,
                reasons=(
                    f"ADX14 {adx:.1f} → {'trend' if adx >= p['adx_min'] else 'range'}",
                    f"{label}; expiry {expiry.isoformat()}; India VIX {vix[-1].close}",
                ),
                legs=legs,
                meta={"expiry": "this_week"},
            )
        ]


def _first_day_after(bars: Sequence[Bar], prev_exp: date, day: date) -> bool:
    """True when ``day`` is the first trading day after ``prev_exp`` (the context's last daily
    bar is ``day`` itself for daily strategies)."""
    if len(bars) < 2:
        return False
    return fx.ist_day(bars[-1]) == day and fx.ist_day(bars[-2]) <= prev_exp


def _weekdays_between(a: date, b: date) -> int:
    """Trading days after ``a`` up to and including ``b`` (weekdays; holidays ignored)."""
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return max(n, 1)


ALL: tuple[Strategy, ...] = (
    SwingFT(),
    LongTermFT(),
    IntradayNews(),
    OptionsIntraday(),
    OptionsWeekly(),
)


def _all() -> tuple[Strategy, ...]:
    from retcom_market.strategies.agent_templates import ALL_AGENT

    return (*ALL, *ALL_AGENT)


REGISTRY: dict[str, Strategy] = {s.id: s for s in _all()}
