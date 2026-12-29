"""Extra backtest numbers next to ``evaluate.report``: risk-adjusted return, streaks, costs,
exposure, results per market regime, and NIFTY buy-and-hold over the same days.

Returns use the report's fixed-fractional equity curve (each trade risks the same share of
equity). The regime of a trade is NIFTY's trend at the close of its signal day, so it uses only
what was known then."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Any

from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.regime import classify_trend
from retcom_market.backtest import gates as rg
from retcom_market.backtest import stats
from retcom_market.strategies.engine import TradeRecord
from retcom_market.strategies.factors import ist_day

REGIME_BARS = 320  # enough for the 200-day average, its slope and ADX
DAYS_PER_YEAR = 365.25
_ZERO = Decimal(0)


def loss_streak(rs: Sequence[float]) -> int:
    worst = run = 0
    for r in rs:
        run = 0 if r > 0 else run + 1
        worst = max(worst, run)
    return worst


def sortino(rs: Sequence[float]) -> float | None:
    """Per-trade Sortino: mean R over the root mean square of losing trades (target 0)."""
    if len(rs) < 2:
        return None
    down = math.sqrt(sum(min(r, 0.0) ** 2 for r in rs) / len(rs))
    return None if down == 0 else sum(rs) / len(rs) / down


def _r(x: float | None, nd: int = 4) -> float | None:
    return None if x is None else round(x, nd)


def _group(rs: Sequence[float]) -> dict[str, Any]:
    wins = sum(1 for r in rs if r > 0)
    ci = stats.wilson(wins, len(rs))
    return {
        "trades": len(rs),
        "win_rate": round(wins / len(rs), 4),
        "win_rate_ci95": None if ci is None else [round(ci[0], 4), round(ci[1], 4)],
        "expectancy_r": round(sum(rs) / len(rs), 4),
    }


def by_regime(trades: Sequence[TradeRecord], index: Sequence[Bar]) -> dict[str, Any]:
    days = [ist_day(b) for b in index]
    trend: dict[date, str] = {}
    groups: dict[str, list[float]] = {}
    for t in trades:
        if t.day not in trend:
            n = sum(1 for d in days if d <= t.day)
            trend[t.day] = classify_trend(index[max(0, n - REGIME_BARS) : n])[0]
        groups.setdefault(trend[t.day], []).append(float(t.r))
    return {k: _group(v) for k, v in sorted(groups.items())}


def benchmark(index: Sequence[Bar], start: date, end: date) -> dict[str, Any] | None:
    closes = [float(b.close) for b in index if start <= ist_day(b) <= end]
    if len(closes) < 2 or closes[0] <= 0:
        return None
    return {
        "name": "NIFTY buy and hold (price only)",
        "return_pct": round((closes[-1] / closes[0] - 1) * 100, 2),
        "max_drawdown_pct": round(stats.max_drawdown(closes) * 100, 2),
    }


def extended(
    trades: Sequence[TradeRecord], index: Sequence[Bar], start: date, end: date
) -> dict[str, Any]:
    rs = [float(t.r) for t in trades]
    wins, losses = [r for r in rs if r > 0], [r for r in rs if r <= 0]
    eq = stats.equity_curve(rs, rg.DEFAULT_RISK)
    dd, ret = stats.max_drawdown(eq), eq[-1] - 1
    years = max((end - start).days / DAYS_PER_YEAR, 1 / 12)
    per_year = len(rs) / years
    sharpe, sort = stats.sharpe(rs), sortino(rs)
    market = {d for b in index if start <= (d := ist_day(b)) <= end}
    held = {
        d
        for t in trades
        for d in market
        if t.entry_at.date() <= d <= t.exit_at.date()
    }  # fmt: skip
    avg_loss = sum(losses) / len(losses) if losses else 0.0
    return {
        "wins": len(wins),
        "losses": len(losses),
        "return_pct": round(ret * 100, 2),
        "risk_per_trade_pct": rg.DEFAULT_RISK * 100,
        "sharpe_per_trade": _r(sharpe),
        "sharpe_annual": _r(None if sharpe is None else sharpe * math.sqrt(per_year), 2),
        "sortino_per_trade": _r(sort),
        "sortino_annual": _r(None if sort is None else sort * math.sqrt(per_year), 2),
        "recovery_factor": _r(None if dd == 0 else ret / dd, 2),
        "reward_risk": _r(sum(wins) / len(wins) / -avg_loss if wins and avg_loss < 0 else None, 2),
        "max_losing_streak": loss_streak(rs),
        "trades_per_year": round(per_year, 1),
        "avg_holding_days": _r(
            sum((t.exit_at - t.entry_at).total_seconds() for t in trades) / 86400 / len(rs), 1
        )
        if rs
        else None,
        "exposure_pct": round(100 * len(held) / len(market), 1) if market else None,
        "charges_inr_fixed_units": str(sum((t.charges for t in trades), start=_ZERO)),
        "regimes": by_regime(trades, index) if index else {},
        "benchmark": benchmark(index, start, end),
    }
