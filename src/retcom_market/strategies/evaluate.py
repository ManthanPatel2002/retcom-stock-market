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
import inspect
import itertools
import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from retcom_market import fundamentals as fe
from retcom_market import lineage as lin
from retcom_market import options_capability as opcap
from retcom_market.advisor.paper import LiquidityCap
from retcom_market.advisor.rules import Rules
from retcom_market.backtest import gates as rg
from retcom_market.backtest import stats
from retcom_market.backtest.walkforward import Window, wfe, windows
from retcom_market.fundamentals import freshness
from retcom_market.sim.rules import SimRules, cost_basis, provenance
from retcom_market.strategies import checkpoint as ckpt
from retcom_market.strategies import engine, factors
from retcom_market.strategies.base import Params, Strategy, check_params, defaults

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


LINEAGE_VERSION = "backtest-lineage.v2"
UNIVERSE_METHOD = {
    "instrument_master": "every NSE stock with an active NFO future today, plus the main indices",
    "file": "a recorded universe replayed from a file (same members on every date)",
    "wide_liquidity": "the 300 most traded NSE shares of the months before each month",
    "universe_history": "point-in-time membership: a stock is offered only while a member",
}
MC_SEED = 7  # backtest/stats.monte_carlo default: reports are seeded, so they repeat
ADJUSTMENT_POLICY = (
    "vendor back-adjusted for splits/bonuses as of each download (Angel One SmartAPI); no own "
    "corporate-action factors applied; download date per bar not stored"
)
MISSING_DATA_POLICY = "no fill, no forward-fill; invalid bars skipped and counted (load_issues)"
FUND_AVAILABILITY = (
    "filed_on = vendor results date + 1 day, else period end + 61 days (LODR 60-day deadline)"
)


def lineage(
    strategy_id: str,
    params: Mapping[str, Any],
    coverage: Mapping[str, Any],
    *,
    technical_only: bool = False,
    data: engine.Dataset | None = None,
    strategy: Strategy | None = None,
    window: Mapping[str, date] | None = None,
    trades: Sequence[engine.TradeRecord] | None = None,
    code: Mapping[str, Any] | None = None,
    env: Mapping[str, Any] | None = None,
    sim_rules: SimRules | None = None,
    snapshot: Mapping[str, Any] | None = None,
    execution: engine.Execution | None = None,
    liquidity: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """The reproducibility manifest of one backtest (docs/DATA_LINEAGE.md §6), as ids and hashes.

    v2 is additive over v1 (every v1 key keeps its meaning). ``reproducibility.complete`` is
    True only when every input below is pinned: code commit (clean tree), lockfile, bar content
    hashes, universe members, fundamentals file and output hashes. It never covers accuracy:
    the ``caveats`` list what the hashes cannot vouch for (survivorship, point-in-time, costs)."""
    prof = fe.profile(factors.PROFILE)
    plain = {k: str(v) for k, v in params.items()}
    blob = json.dumps(plain, sort_keys=True).encode()
    missing: list[str] = []
    caveats = [
        "exchange charge rate unverified against the exchange circular (docs/HISTORICAL_COSTS.md)",
        "prices are vendor back-adjusted as of download; adjustment basis per bar not recorded",
        "trading calendar is a proxy (NIFTY daily bars), not an exchange holiday table",
    ]
    fund: dict[str, Any] | None = None
    if not technical_only:
        meta = coverage.get("fundamentals_dataset")
        fund = {
            "profile": prof.name,
            "profile_hash": prof.hash,
            "dataset": meta,
            "max_age_days": coverage.get("fundamentals_max_age_days"),
            "availability": FUND_AVAILABILITY,
            "point_in_time_verified": False,
            "proposed_freshness_policy": {"version": freshness.policy().version, "applied": False},
        }
        caveats.append("fundamentals are not point-in-time verified (dates estimated, restated)")
        if isinstance(meta, Mapping) and not meta.get("present", True):
            missing.append("fundamentals file absent")
    bars: dict[str, Any] = {"daily_span": coverage.get("daily_span"), "files_hashed": False}
    universe: dict[str, Any] | None = None
    if data is None:
        missing.append("bars and universe not hashed (no dataset given)")
    else:
        # Milestone E: hashes detect a changed bar file; only a dataset snapshot (md/registry.py)
        # can give the old bars back, so a run without one is not reproducible later.
        bars["snapshot"] = dict(snapshot) if snapshot else None
        if not snapshot:
            missing.append("bars not pinned to a dataset snapshot (backtest --snapshot)")
        minute = getattr(data.minute, "files_read", None)
        bars.update(
            files_hashed=True,
            daily=lin.series_manifest(data.daily),
            index=lin.series_manifest(data.index),
            minute=None
            if minute is None
            else {
                "files": dict(sorted(minute.items())),
                "sha256": lin.digest(minute),
                "load_issues": {
                    k: dict(v)
                    for k, v in sorted(getattr(data.minute, "issues", {}).items())
                    if any(v.values())
                },
            },
            load_issues={k: dict(v) for k, v in sorted(data.load_issues.items())},
            adjustment_policy=ADJUSTMENT_POLICY,
            missing_data_policy=MISSING_DATA_POLICY,
            timezone="UTC timestamps; IST session dates",
            calendar=_calendar(data),
        )
        members = [list(m) for m in data.universe]
        hist = data.membership
        pit_cov: dict[str, Any] | None = None
        biased = True
        if hist is not None:
            days = [
                d
                for d in data.days_of("NIFTY")
                if window is None or window["start"] <= d <= window["end"]
            ]
            pit_cov = {
                "version": "universe-history.v1",
                "name": hist.name,
                "source": hist.source,
                "sha256": hist.digest(),
                "covers": {"from": hist.covers_from.isoformat(), "to": hist.covers_to.isoformat()},
                **hist.coverage_of(days),
            }
            biased = pit_cov["days_static_fallback"] > 0 or not days
            if data.universe_source == "wide_liquidity":
                biased = True
                caveats.append(
                    "universe: shares delisted before December 2026 are not in the database, so "
                    "survivorship bias is smaller than with the F&O list but not gone"
                )
        universe = {
            "source": data.universe_source,
            "method": UNIVERSE_METHOD.get(data.universe_source, "unknown"),
            "survivorship_biased": biased,
            "point_in_time": pit_cov,
            "count": len(members),
            "sha256": lin.digest(members),
            "members": members,
        }
        if not members:
            missing.append("universe members not recorded")
        if pit_cov is None:
            caveats.append("universe: one static list used for all past years (survivorship bias)")
        elif pit_cov["days_static_fallback"] > 0:
            caveats.append(
                f"universe: {pit_cov['days_static_fallback']} of {pit_cov['days']} sessions "
                "outside the point-in-time history used the static list (survivorship bias)"
            )
        if data.news:
            missing.append("news items are not hashed")
    options = None
    if strategy is not None and "options" in strategy.needs:
        missing.append("option lot sizes come from today's instrument master (not replayable)")
        if data is not None and data.real_options is not None:
            caveats.append("real 1-minute option prices from an unofficial history, no bid/ask")
        else:
            caveats.append("options are priced synthetically with today's lot sizes")
        caveats.append("option results are research-only (options_capability.py)")
        options = opcap.table()
    code = dict(code) if code is not None else lin.code_revision()
    env = dict(env) if env is not None else lin.environment()
    if code.get("commit") is None:
        missing.append("code revision unknown")
    elif code.get("dirty"):
        missing.append("uncommitted code changes")
    if env.get("lockfile_sha256") is None:
        missing.append("no dependency lockfile")
    outputs = None
    if trades is None:
        missing.append("outputs not hashed")
    else:
        outputs = {"trades": len(trades), "sha256": lin.digest([t.as_dict() for t in trades])}
    return {
        "lineage_version": LINEAGE_VERSION,
        "canonical_version": lin.CANON_VERSION,
        "strategy_id": strategy_id,
        "strategy_code_sha256": None if strategy is None else _code_hash(strategy),
        "params": plain,
        "params_hash": "sha256:" + hashlib.sha256(blob).hexdigest()[:16],
        "params_sha256": lin.digest(plain),
        "window": None if window is None else {k: v.isoformat() for k, v in sorted(window.items())},
        "fundamentals": fund,
        "bars": bars,
        "universe": universe,
        "simulator": provenance(sim_rules),
        "options_capability": options,
        "execution": {
            **(execution or engine.LEGACY).describe(),
            "liquidity_events": dict(sorted((liquidity or {}).items())),
        },
        "costs": {
            "model": "sim rules file (brokerage, STT, exchange, SEBI, stamp, GST): rules_version",
            "slippage": "impact_cost_pct per signal (default 0.05%)",
            "exchange_charge_verified": False,
        },
        "regime": {"snapshots_used": False, "source": "templates compute it from index bars"},
        "random": {"monte_carlo_seed": MC_SEED},
        "code": code,
        "environment": env,
        "outputs": outputs,
        "reproducibility": {"complete": not missing, "missing": missing, "caveats": caveats},
    }


def _calendar(data: engine.Dataset) -> dict[str, Any]:
    days = data.days_of("NIFTY")
    return {
        "source": "NIFTY daily bars (proxy)",
        "sessions": len(days),
        "sha256": lin.digest([d.isoformat() for d in days]),
    }


def _code_hash(strategy: Strategy) -> str | None:
    try:
        src = inspect.getsource(type(strategy))
    except (OSError, TypeError):
        return None
    return "sha256:" + hashlib.sha256(src.encode("utf-8")).hexdigest()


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
    resumed_windows: int = 0  # windows taken from a checkpoint instead of recomputed


def liquidity_sensitivity(
    strat: Strategy,
    data: engine.Dataset,
    rules: Rules,
    start: date,
    end: date,
    params: Params | None,
    base: engine.Execution,
    caps: Sequence[Decimal | None],
) -> list[dict[str, Any]]:
    """The same backtest under several volume caps (same sizing, policies and data): how much
    of the result depends on fills the market may not have had room for."""
    out = []
    for c in caps:
        cap = (
            None
            if c is None
            else LiquidityCap(
                c,
                base.cap.on_short if base.cap else "partial",
                base.cap.missing_volume if base.cap else "reject",
            )
        )
        ex = engine.Execution(cap=cap, position_value=base.position_value)
        r = engine.run(strat, data, rules, start, end, params, execution=ex)
        rep = report(r.trades, strat.style)
        out.append(
            {
                "max_participation": None if c is None else str(c),
                "trades": len(r.trades),
                "expectancy_r": rep.get("expectancy_r"),
                "net_pnl": str(sum((t.net for t in r.trades), Decimal(0))),
                "liquidity_events": dict(sorted(r.liquidity.items())),
            }
        )
    return out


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
    execution: engine.Execution = engine.LEGACY,
    checkpoint: ckpt.Checkpoint | None = None,
) -> WalkForward:
    """``checkpoint``: finished windows are saved after each one and skipped on a rerun with the
    same key (see ``strategies/checkpoint.py``); the file is removed once the run completes."""
    cands = grid(strat, max_points)
    out = WalkForward(strat.id, n_variants=len(cands))
    is_rs: list[float] = []
    per_variant_oos: list[list[engine.TradeRecord]] = [[] for _ in cands]
    done = checkpoint.load(len(cands)) if checkpoint else {}
    for wi, w in enumerate(windows(start, end, train_days, test_days, purge_days=purge_days)):
        if wi in done:
            d = done[wi]
            best = d.best
            best_e = float("-inf") if d.best_e is None else d.best_e
            best_trades = d.best_trades
            test = dict(enumerate(d.test))
            out.resumed_windows += 1
        else:
            best, best_e, best_trades = defaults(strat), float("-inf"), 0
            for p in cands:
                tr = engine.run(
                    strat, data, rules, w.train_start, w.train_end, p, execution=execution
                ).trades
                ev = expectancy([float(t.r) for t in tr])
                if ev is not None and len(tr) >= MIN_IS_TRADES and ev > best_e:
                    best, best_e, best_trades = p, ev, len(tr)
            test = {
                i: engine.run(
                    strat, data, rules, w.test_start, w.test_end, p, execution=execution
                ).trades
                for i, p in enumerate(cands)
            }
            if checkpoint:
                done[wi] = ckpt.WindowDone(
                    dict(best),
                    None if best_e == float("-inf") else best_e,
                    best_trades,
                    [list(test[i]) for i in range(len(cands))],
                )
                checkpoint.save(done)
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
    if checkpoint:
        checkpoint.clear()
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
