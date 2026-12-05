"""Playbook scanners -> Candidates (levels computed here; agents never invent levels).

Swing (knowledge/20-recommendation-playbooks/swing-positional-playbook.md, 05-technical-
analysis/trading-setups.md):
- S1 trend pullback: close > SMA200, EMA20 > EMA50, SMA50 rising; low touched EMA20/EMA50 zone in
  the
  last 3 bars; RSI(14) 40-55; trigger = close above previous high. Entry = buy-stop above today's
  high
  + 0.1 ATR. Stop = pullback low - 0.25 ATR (must be 1-3 ATR).
- S2 52-week-high breakout: close >= 99% of 252-day high, volume >= 1.5x 50-day average, close >
  SMA50.
  Stop = 10-day low - 0.25 ATR.
Targets: T1 = 2R (50%), T2 = 3R (50%) + trail rule "CHANDELIER(3ATR) or CLOSE<EMA20"
[simplification:
the playbook trails the rest; T2 is a fixed stand-in so the record is complete]. Time stop 20
sessions.
Universe filters: ADV(20) >= Rs 10 crore; RS rank >= 70 (6-month return percentile in universe).
Long-term (P3-style): fundamental score >= 15/25, no red flags, close > SMA200; entry limit at
close; stop = 2.5 x weekly ATR below; targets 2.5R/4R; holding up to 365 days.
Intraday I1 (intraday-playbook.md): 15-min opening range breakout with index bias; needs broker
bars.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from retcom_market.advisor import indicators as ind
from retcom_market.advisor.models import Candidate

TICK = Decimal("0.05")
ADV_MIN_INR = Decimal("100000000")  # Rs 10 crore


def tick(x: Decimal) -> Decimal:
    return (x / TICK).quantize(Decimal(1), rounding=ROUND_HALF_UP) * TICK


@dataclass(frozen=True)
class ScanContext:
    symbol: str
    sector: str
    bars: Sequence[ind.Bar]
    rs_rank: Decimal | None
    snapshot_id: str
    as_of: datetime


@dataclass(frozen=True)
class Rejected:
    symbol: str
    setup: str
    reason: str


def adv_inr(bars: Sequence[ind.Bar], n: int = 20) -> Decimal:
    recent = bars[-n:]
    return (
        sum((b.close * b.volume for b in recent), Decimal(0)) / len(recent)
        if recent
        else Decimal(0)
    )


def rs_ranks(returns: dict[str, Decimal | None]) -> dict[str, Decimal | None]:
    vals = sorted(v for v in returns.values() if v is not None)
    out: dict[str, Decimal | None] = {}
    for k, v in returns.items():
        out[k] = (
            None
            if v is None or not vals
            else Decimal(sum(1 for x in vals if x <= v)) / len(vals) * 100
        )
    return out


def _candidate(
    ctx: ScanContext,
    setup: str,
    entry: Decimal,
    stop: Decimal,
    atr: Decimal,
    timeframe: str,
    targets_r: tuple[Decimal, Decimal],
    hold: int,
    entry_type: str,
    valid_days: int,
    impact: Decimal,
) -> dict[str, Any]:
    risk = entry - stop
    t1, t2 = tick(entry + targets_r[0] * risk), tick(entry + targets_r[1] * risk)
    return {
        "strategy_id": setup,
        "timeframe": timeframe,
        "instrument": {
            "exchange": "NSE",
            "symbol": ctx.symbol,
            "segment": "delivery",
            "sector": ctx.sector,
        },
        "side": "buy",
        "entry_type": entry_type,
        "entry": str(entry),
        "stop_loss": str(stop),
        "targets": [{"price": str(t1), "pct_qty": 50}, {"price": str(t2), "pct_qty": 50}],
        "valid_until": (ctx.as_of + timedelta(days=valid_days)).isoformat(),
        "atr": str(atr.quantize(Decimal("0.01"))),
        "impact_cost_pct": str(impact),
        "holding_days_max": hold,
        "snapshot_ids": [ctx.snapshot_id],
        "as_of": ctx.as_of.isoformat(),
    }


def impact_estimate(adv: Decimal) -> Decimal:
    """Rough impact-cost proxy from ADV (liquidity-spread-slippage.md). [Strategy] tune with
    data."""
    if adv >= Decimal("5000000000"):
        return Decimal("0.03")
    if adv >= Decimal("1000000000"):
        return Decimal("0.05")
    if adv >= ADV_MIN_INR:
        return Decimal("0.15")
    return Decimal("0.6")


@dataclass(frozen=True)
class SwingParams:
    """Tunable only through the change loop (backtest + shadow + CHANGELOG)."""

    rsi_lo: Decimal = Decimal(40)
    rsi_hi: Decimal = Decimal(55)
    vol_mult: Decimal = Decimal("1.5")
    t1_r: Decimal = Decimal(2)
    t2_r: Decimal = Decimal(3)
    hold: int = 20
    rs_min: Decimal = Decimal(70)

    def as_dict(self) -> dict[str, str]:
        return {k: str(v) for k, v in self.__dict__.items()}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> SwingParams:
        base = cls()
        kw: dict[str, Any] = {}
        for k, v in d.items():
            if k not in base.__dict__:
                raise ValueError(f"unknown param {k}")
            kw[k] = int(v) if k == "hold" else Decimal(str(v))
        return cls(**kw)


def swing(
    ctx: ScanContext, params: SwingParams | None = None
) -> tuple[list[dict[str, Any]], list[Rejected]]:
    pr = params or SwingParams()
    b = ctx.bars
    rej: list[Rejected] = []
    if len(b) < 260:
        return [], [Rejected(ctx.symbol, "swing", "history_lt_260_bars")]
    adv = adv_inr(b)
    if adv < ADV_MIN_INR:
        return [], [Rejected(ctx.symbol, "swing", "adv_below_10cr")]
    if ctx.rs_rank is None or ctx.rs_rank < pr.rs_min:
        return [], [Rejected(ctx.symbol, "swing", "rs_rank_below_70")]
    closes = [x.close for x in b]
    vals = (
        ind.sma(closes, 200)[-1],
        ind.sma(closes, 50)[-1],
        ind.sma(closes, 50)[-6],
        ind.ema(closes, 20)[-1],
        ind.ema(closes, 50)[-1],
        ind.rsi(closes, 14)[-1],
        ind.atr(b, 14)[-1],
    )
    sma200, sma50, sma50_5, e20, e50, rsi14, a = vals
    if (
        sma200 is None
        or sma50 is None
        or sma50_5 is None
        or e20 is None
        or e50 is None
        or rsi14 is None
        or a is None
    ):
        return [], [Rejected(ctx.symbol, "swing", "indicator_warmup")]
    last, prev = b[-1], b[-2]
    out: list[dict[str, Any]] = []
    impact = impact_estimate(adv)
    up = closes[-1] > sma200 and e20 > e50 and sma50 > sma50_5
    # S1 trend pullback
    zone_lo, zone_hi = min(e20, e50), max(e20, e50)
    touched = any(x.low <= zone_hi for x in b[-3:])
    if up and touched and pr.rsi_lo <= rsi14 <= pr.rsi_hi and last.close > prev.high:
        entry = tick(last.high + a / 10)
        stop = tick(min(x.low for x in b[-5:]) - a / 4)
        risk = entry - stop
        if a <= risk <= 3 * a and stop < zone_lo * Decimal("1.05"):
            out.append(
                _candidate(
                    ctx,
                    "swing_s1_pullback",
                    entry,
                    stop,
                    a,
                    "swing",
                    (pr.t1_r, pr.t2_r),
                    pr.hold,
                    "stop",
                    2,
                    impact,
                )
            )
        else:
            rej.append(Rejected(ctx.symbol, "swing_s1_pullback", "stop_outside_1_3_atr"))
    # S2 52-week-high breakout with volume
    hi252 = max(x.high for x in b[-252:])
    vol50 = Decimal(sum(x.volume for x in b[-51:-1])) / 50
    if (
        closes[-1] >= hi252 * Decimal("0.99")
        and vol50 > 0
        and last.volume >= pr.vol_mult * vol50
        and closes[-1] > sma50
    ):
        entry = tick(last.high + a / 10)
        stop = tick(min(x.low for x in b[-10:]) - a / 4)
        risk = entry - stop
        if a <= risk <= 3 * a:
            out.append(
                _candidate(
                    ctx,
                    "swing_s2_breakout",
                    entry,
                    stop,
                    a,
                    "swing",
                    (pr.t1_r, pr.t2_r),
                    pr.hold,
                    "stop",
                    2,
                    impact,
                )
            )
        else:
            rej.append(Rejected(ctx.symbol, "swing_s2_breakout", "stop_outside_1_3_atr"))
    if not out and not rej:
        rej.append(Rejected(ctx.symbol, "swing", "no_setup_today"))
    return out, rej


def weekly_bars(bars: Sequence[ind.Bar]) -> list[ind.Bar]:
    weeks: dict[tuple[int, int], list[ind.Bar]] = {}
    for x in bars:
        y, w, _ = x.ts.isocalendar()
        weeks.setdefault((y, w), []).append(x)
    out = []
    for grp in weeks.values():
        out.append(
            ind.Bar(
                grp[0].ts,
                grp[0].open,
                max(g.high for g in grp),
                min(g.low for g in grp),
                grp[-1].close,
                sum(g.volume for g in grp),
            )
        )
    return out


def long_term(
    ctx: ScanContext, fund_total: int | None, red_flags: Sequence[str]
) -> tuple[list[dict[str, Any]], list[Rejected]]:
    if fund_total is None:
        return [], [Rejected(ctx.symbol, "lt_p3_quality", "no_fundamentals_imported")]
    if red_flags:
        return [], [Rejected(ctx.symbol, "lt_p3_quality", "red_flags:" + ",".join(red_flags))]
    if fund_total < 15:
        return [], [Rejected(ctx.symbol, "lt_p3_quality", "fundamental_score_below_15")]
    closes = [x.close for x in ctx.bars]
    s200 = ind.sma(closes, 200)[-1]
    if s200 is None or closes[-1] <= s200:
        return [], [Rejected(ctx.symbol, "lt_p3_quality", "below_sma200")]
    wk = weekly_bars(ctx.bars)
    wa = ind.atr(wk, 14)[-1]
    if wa is None:
        return [], [Rejected(ctx.symbol, "lt_p3_quality", "weekly_atr_warmup")]
    entry = tick(closes[-1])
    stop = tick(entry - Decimal("2.5") * wa)
    return [
        _candidate(
            ctx,
            "lt_p3_quality",
            entry,
            stop,
            wa,
            "long_term",
            (Decimal("2.5"), Decimal(4)),
            365,
            "limit",
            5,
            impact_estimate(adv_inr(ctx.bars)),
        )
    ], []


def utc(dt: datetime) -> datetime:
    return dt.astimezone(UTC)


def validate(cands: Sequence[dict[str, Any]]) -> list[Candidate]:
    return [Candidate.model_validate(c) for c in cands]
