"""Reports and walk-forward tuning for the strategy library.

``report`` turns trades into the numbers the Paper Trading UI shows: win rate with a 95% CI,
expectancy (R and ₹), profit factor, max drawdown, per-year rows, an equity curve, and the
robustness gates (deflated Sharpe, PBO, Monte Carlo, anti-fake). Win rate is a tier, never the
objective (PLAN-5-STYLES "Honest limits").

``walk_forward`` picks parameters on each training window (best IS expectancy with enough trades),
then trades the next unseen test window with them; only test-window trades are reported. That is
the "self-improvement" step: parameters move only when out-of-sample evidence supports them.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from retcom_market import fundamentals as fe
from retcom_market.advisor.rules import Rules
from retcom_market.backtest import gates as rg
from retcom_market.backtest import stats
from retcom_market.backtest.walkforward import Window, wfe, windows
from retcom_market.sim.rules import cost_basis, provenance
from retcom_market.strategies import engine, factors
from retcom_market.strategies.base import Strategy, check_params, defaults

THRESHOLDS = {
    "swing": rg.SWING,
    "long_term": rg.LONG_TERM,
    "intraday": rg.INTRADAY,
    "options_intraday": rg.OPTIONS,
    "options_weekly": rg.OPTIONS,
}
MAX_GRID = 48
MIN_IS_TRADES = 20


def expectancy(rs: Sequence[float]) -> float | None:
    return sum(rs) / len(rs) if rs else None


def profit_factor(rs: Sequence[float]) -> float | None:
    gain = sum(r for r in rs if r > 0)
    loss = -sum(r for r in rs if r < 0)
    if loss == 0:
        return None
    return gain / loss


LINEAGE_VERSION = "backtest-lineage.v1"


def lineage(
    strategy_id: str,
    params: Mapping[str, Any],
    coverage: Mapping[str, Any],
    *,
    technical_only: bool = False,
) -> dict[str, Any]:
    """What a backtest result depends on, as ids and hashes (docs/DATA_LINEAGE.md).

    Same code + same parameters + same rules hash + same data files give the same trades. Not
    covered: the daily and minute bar files are not hashed, so a re-download can change them
    without changing this block (their date span is recorded)."""
    prof = fe.profile(factors.PROFILE)
    blob = json.dumps({k: str(v) for k, v in params.items()}, sort_keys=True).encode()
    return {
        "lineage_version": LINEAGE_VERSION,
        "strategy_id": strategy_id,
        "params_hash": "sha256:" + hashlib.sha256(blob).hexdigest()[:16],
        "fundamentals": None
        if technical_only
        else {
            "profile": prof.name,
            "profile_hash": prof.hash,
            "dataset": coverage.get("fundamentals_dataset"),
            "max_age_days": coverage.get("fundamentals_max_age_days"),
        },
        "bars": {"daily_span": coverage.get("daily_span"), "files_hashed": False},
        "simulator": provenance(),
    }


def report(
    trades: Sequence[engine.TradeRecord],
    style: str,
    n_variants: int = 1,
    pbo_value: float | None = None,
    mc_runs: int = 2000,
) -> dict[str, Any]:
    rs = [float(t.r) for t in trades]
    th = THRESHOLDS.get(style, rg.SWING)
    eq = stats.equity_curve(rs, rg.DEFAULT_RISK)
    by_year: dict[int, list[engine.TradeRecord]] = defaultdict(list)
    for t in trades:
        by_year[t.day.year].append(t)
    years = []
    for y in sorted(by_year):
        ys = [float(t.r) for t in by_year[y]]
        years.append(
            {
                "year": y,
                "trades": len(ys),
                "win_rate": round(sum(1 for r in ys if r > 0) / len(ys), 4),
                "expectancy_r": round(sum(ys) / len(ys), 4),
                "net_inr": str(sum((t.net for t in by_year[y]), Decimal(0))),
            }
        )
    exits: dict[str, int] = defaultdict(int)
    for t in trades:
        exits[t.exit_reason] += 1
    e = expectancy(rs)
    pf = profit_factor(rs)
    step = max(1, len(eq) // 200)
    return {
        "trades": len(rs),
        "synthetic": any(t.synthetic for t in trades),
        "expectancy_r": None if e is None else round(e, 4),
        "profit_factor": None if pf is None else round(pf, 3),
        "net_inr": str(sum((t.net for t in trades), Decimal(0))),
        "max_dd": round(stats.max_drawdown(eq), 4),
        "avg_win_r": _avg([r for r in rs if r > 0]),
        "avg_loss_r": _avg([r for r in rs if r <= 0]),
        "exits": dict(exits),
        "years": years,
        "equity": [round(x, 4) for x in eq[::step]],
        "gates": rg.robustness(rs, n_variants, th, pbo_value=pbo_value, mc_runs=mc_runs),
        "provenance": provenance(),
        "cost_basis": cost_basis(t.day for t in trades),
    }


def _avg(xs: Sequence[float]) -> float | None:
    return round(sum(xs) / len(xs), 4) if xs else None


def grid(strat: Strategy, max_points: int = MAX_GRID) -> list[dict[str, Decimal]]:
    """Parameter grid, thinned evenly to ``max_points`` (defaults always included)."""
    axes = [p.grid() for p in strat.params]
    names = [p.name for p in strat.params]
    full = [dict(zip(names, combo, strict=True)) for combo in itertools.product(*axes)]
    if len(full) > max_points:
        k = len(full) / (max_points - 1)
        full = [full[int(i * k)] for i in range(max_points - 1)]
    d = defaults(strat)
    if d not in full:
        full.append(d)
    return full


@dataclass
class WalkForward:
    strategy_id: str
    windows: list[dict[str, Any]] = field(default_factory=list)
    oos_trades: list[engine.TradeRecord] = field(default_factory=list)
    n_variants: int = 0
    is_expectancy: float | None = None
    oos_expectancy: float | None = None
    wfe: float | None = None
    chosen: dict[str, str] = field(default_factory=dict)  # params of the last window
    pbo: float | None = None


def walk_forward(
    strat: Strategy,
    data: engine.Dataset,
    rules: Rules,
    start: date,
    end: date,
    train_days: int,
    test_days: int,
    purge_days: int,
    max_points: int = MAX_GRID,
) -> WalkForward:
    cands = grid(strat, max_points)
    out = WalkForward(strat.id, n_variants=len(cands))
    is_rs: list[float] = []
    per_variant_oos: list[list[engine.TradeRecord]] = [[] for _ in cands]
    for w in windows(start, end, train_days, test_days, purge_days=purge_days):
        best, best_e, best_trades = defaults(strat), float("-inf"), 0
        for p in cands:
            tr = engine.run(strat, data, rules, w.train_start, w.train_end, p).trades
            ev = expectancy([float(t.r) for t in tr])
            if ev is not None and len(tr) >= MIN_IS_TRADES and ev > best_e:
                best, best_e, best_trades = p, ev, len(tr)
        test = {
            i: engine.run(strat, data, rules, w.test_start, w.test_end, p).trades
            for i, p in enumerate(cands)
        }
        for i, tr in test.items():
            per_variant_oos[i].extend(tr)
        chosen = test[cands.index(best)]
        out.oos_trades.extend(chosen)
        if best_e != float("-inf"):
            is_rs.append(best_e)
        out.windows.append(_window_row(w, best, best_e, best_trades, chosen))
        out.chosen = {k: str(v) for k, v in check_params(strat, best).items()}
    out.is_expectancy = sum(is_rs) / len(is_rs) if is_rs else None
    out.oos_expectancy = expectancy([float(t.r) for t in out.oos_trades])
    out.wfe = wfe(out.is_expectancy, out.oos_expectancy)
    if len(cands) >= 2:
        out.pbo = stats.pbo(_period_matrix(per_variant_oos))
    return out


def _window_row(
    w: Window,
    p: dict[str, Decimal],
    is_e: float,
    is_n: int,
    oos: Sequence[engine.TradeRecord],
) -> dict[str, Any]:
    rs = [float(t.r) for t in oos]
    return {
        **w.as_dict(),
        "params": {k: str(v) for k, v in p.items()},
        "is_expectancy_r": None if is_e == float("-inf") else round(is_e, 4),
        "is_trades": is_n,
        "oos_trades": len(rs),
        "oos_expectancy_r": None if not rs else round(sum(rs) / len(rs), 4),
    }


def _period_matrix(
    variants: Sequence[Sequence[engine.TradeRecord]], periods: int = 16
) -> list[list[float]]:
    """Variant × period mean R, for PBO (periods split by trade day)."""
    days = sorted({t.day for v in variants for t in v})
    if len(days) < periods:
        return []
    edges = [days[int(i * len(days) / periods)] for i in range(periods)] + [date.max]
    out = []
    for v in variants:
        row = []
        for a, b in itertools.pairwise(edges):
            rs = [float(t.r) for t in v if a <= t.day < b]
            row.append(sum(rs) / len(rs) if rs else 0.0)
        out.append(row)
    return out
