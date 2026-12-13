"""Point-in-time replay of the advisor chat's swing entry plan (M12 recommendation evaluation).

The chat's plan (technical specialist -> ``entry_plan.build`` -> validation engine) is wrapped as
a strategy template so the existing engine replays it day by day with the same look-ahead rules,
fill model, Indian charges and holdout lock as every registered strategy. It is evaluation only:
the template is never added to the strategy registry, so it cannot trade or publish.

What the replay can and cannot see (documented limits): no news history (the news checks are
treated as passed), no live quote (the last close stands in, as in the chat after hours), no
fundamentals. A limit buy at the top of the entry zone stands in for "enter inside the zone".
"""

from __future__ import annotations

import argparse
import json
import math
import time as _time
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any

from retcom_market.advisor.costs import Segment
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.regime import classify_trend
from retcom_market.advisor.rules import Rules, load_rules
from retcom_market.analysis import entry_plan
from retcom_market.backtest import stats
from retcom_market.backtest.walkforward import HoldoutLock
from retcom_market.md import bulk
from retcom_market.specialists import config as scfg
from retcom_market.specialists import technical
from retcom_market.specialists.inputs import PriceSeries, Request
from retcom_market.strategies import data as sdata
from retcom_market.strategies import engine
from retcom_market.strategies import factors as fx
from retcom_market.strategies.base import Context, Param, Params, Signal, Style, Timeframe
from retcom_market.strategies.evaluate import report
from retcom_market.validation.engine import validate
from retcom_market.validation.models import LastBar, QuoteIn, ValidationInput

D = Decimal
LOOKBACK_BARS = 420  # what the chat tool reads (advisor_chat tools.analysis)
MIN_TURNOVER_CR = D(10)  # same liquidity floor as the swing templates
SLIPPAGE_MULTIPLIERS = (D("0.5"), D(1), D(2))


class ChatEntryPlan:
    """The chat's long-only swing entry plan, replayed after each close. Eval only (no registry)."""

    id = "chat_entry_plan"
    agent = "advisor-chat"
    style: Style = "swing"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs = frozenset[str]()
    params: tuple[Param, ...] = (
        Param("hold", D(5), D(20), D(10), D(5), "max holding days"),
        Param("valid", D(1), D(5), D(3), D(1), "days the entry order stays open"),
    )

    def __init__(self) -> None:
        # decisions depend only on bars and params, not on fill rules: slippage re-runs reuse them
        self._memo: dict[tuple[date, tuple[tuple[str, Decimal], ...]], list[Signal]] = {}

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        key = (ctx.day, tuple(sorted(p.items())))
        if key not in self._memo:
            self._memo[key] = self._signals(ctx, p)
        return self._memo[key]

    def _signals(self, ctx: Context, p: Params) -> list[Signal]:
        cfg = scfg.get()
        nifty = ctx.index.get("NIFTY")
        idx = _series("NIFTY", nifty, ctx.asof) if nifty else None
        out: list[tuple[Decimal, Signal]] = []
        for sym, bars in ctx.bars.items():
            if len(bars) < cfg.technical.min_bars or fx.turnover_cr(bars) < MIN_TURNOVER_CR:
                continue
            sig = plan_signal(sym, bars, idx, ctx.asof, int(p["hold"]), int(p["valid"]))
            if sig is not None:
                out.append(sig)
        out.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in out]


def _series(sym: str, bars: Sequence[Bar], asof: datetime) -> PriceSeries:
    tail = tuple(bars[-LOOKBACK_BARS:])
    return PriceSeries(sym, tail, f"replay:{sym}:{tail[-1].ts.date()}", "replay", asof)


def plan_signal(
    sym: str,
    bars: Sequence[Bar],
    index: PriceSeries | None,
    asof: datetime,
    hold: int,
    valid: int,
) -> tuple[Decimal, Signal] | None:
    """The chat's decision for one symbol on one day, from bars closed by ``asof`` only."""
    ps = _series(sym, bars, asof)
    last = ps.bars[-1]
    tech = technical.run(Request(sym, "swing", asof, last.ts.date()), ps, scfg.get(), index=index)
    quote = QuoteIn(price=last.close, live=False, ts=asof, snapshot_id=ps.snapshot_id)
    plan = entry_plan.build(sym, "swing", tech, quote)
    if plan.status != "plan" or plan.trade_plan is None or plan.stop is None:
        return None
    if plan.entry_high is None or len(plan.targets) < 2:
        return None
    v = validate(
        ValidationInput(
            now=asof,
            horizon="swing",
            plan=plan.trade_plan,
            specialists=(tech,),
            quote=quote,
            last_bar=LastBar(close=last.close, session=last.ts.date(), snapshot_id=ps.snapshot_id),
            atr=plan.atr,
            adv_inr=plan.adv_inr,
        )
    )
    if v.verdict not in ("ok", "conditional"):
        return None
    entry = plan.entry_high
    if not plan.stop < entry < plan.targets[0]:
        return None
    sig = Signal(
        sym,
        "buy",
        "limit",
        entry,
        plan.stop,
        ((plan.targets[0], 50), (plan.targets[-1], 50)),
        valid_days=valid,
        holding_days_max=hold,
        segment=Segment.DELIVERY,
        reasons=(
            f"verdict:{v.verdict}",
            *((f"score:{tech.ranking_score}",) if tech.ranking_score is not None else ()),
        ),
    )
    return (tech.ranking_score or D(0), sig)


def _score(t: engine.TradeRecord) -> float | None:
    for r in t.reasons:
        if r.startswith("score:"):
            return float(r.removeprefix("score:"))
    return None


def _by_verdict(trades: Sequence[engine.TradeRecord]) -> dict[str, dict[str, Any]]:
    """Calibration of the chat's own label: do "ok" plans do better than "conditional" ones?"""
    groups: dict[str, list[float]] = {}
    for t in trades:
        v = next((r.removeprefix("verdict:") for r in t.reasons if r.startswith("verdict:")), "?")
        groups.setdefault(v, []).append(float(t.r))
    return {
        v: {"trades": len(rs), **_wilson(rs), "expectancy_r": round(sum(rs) / len(rs), 4)}
        for v, rs in sorted(groups.items())
    }


def _sortino(xs: Sequence[float]) -> float | None:
    if len(xs) < 2:
        return None
    mean = sum(xs) / len(xs)
    down = [min(0.0, x) ** 2 for x in xs]
    dd = math.sqrt(sum(down) / len(xs))
    return None if dd == 0 else round(mean / dd, 4)


def _wilson(rs: Sequence[float]) -> dict[str, Any]:
    wins = sum(1 for r in rs if r > 0)
    ci = stats.wilson(wins, len(rs)) if rs else None
    return {
        "hit_rate": round(wins / len(rs), 4) if rs else None,
        "hit_rate_ci95": [round(ci[0], 4), round(ci[1], 4)] if ci else None,
    }


def _calibration(trades: Sequence[engine.TradeRecord]) -> list[dict[str, Any]]:
    """Hit rate by ranking-score tercile: does a higher score mean better outcomes?"""
    scored = sorted(
        ((s, float(t.r)) for t in trades if (s := _score(t)) is not None), key=lambda x: x[0]
    )
    if len(scored) < 30 or len({x for x, _ in scored}) < 3:
        return []  # too few trades, or no score spread to rank by: not measurable
    k = len(scored) // 3
    bands = (scored[:k], scored[k : 2 * k], scored[2 * k :])
    return [
        {
            "band": name,
            "score_range": [b[0][0], b[-1][0]],
            "trades": len(b),
            **_wilson([r for _, r in b]),
            "expectancy_r": round(sum(r for _, r in b) / len(b), 4),
        }
        for name, b in zip(("low", "mid", "high"), bands, strict=True)
    ]


def _by_regime(
    trades: Sequence[engine.TradeRecord], nifty: Sequence[Bar] | None
) -> dict[str, dict[str, Any]]:
    """NIFTY trend (regime.classify_trend) on the decision day, from bars up to that day."""
    if not nifty:
        return {}
    days = [b.ts.date() for b in nifty]
    groups: dict[str, list[float]] = defaultdict(list)
    for t in trades:
        n = sum(1 for d in days if d <= t.day)
        trend, _ = classify_trend(nifty[:n])
        groups[str(trend)].append(float(t.r))
    return {
        k: {"trades": len(v), "expectancy_r": round(sum(v) / len(v), 4), **_wilson(v)}
        for k, v in sorted(groups.items())
    }


def _with_slippage(rules: Rules, mult: Decimal) -> Rules:
    sim = rules.sim
    fills = sim.fills.model_copy(update={"slippage_bps": sim.fills.slippage_bps * mult})
    return load_rules(sim=sim.model_copy(update={"fills": fills}))


def run(
    data: engine.Dataset,
    start: date,
    end: date,
    rules: Rules | None = None,
    lock: HoldoutLock | None = None,
    params: Mapping[str, Decimal] | None = None,
) -> dict[str, Any]:
    """Replay ``start``..``end`` (research mode: the holdout lock raises past its start)."""
    rules = rules or load_rules()
    strat = ChatEntryPlan()
    base = engine.run(strat, data, rules, start, end, params, lock=lock)
    rs = [float(t.r) for t in base.trades]
    rep = report(base.trades, strat.style)
    rep.update(
        {
            "strategy": strat.id,
            "window": {"start": start.isoformat(), "end": end.isoformat()},
            "signals": base.signals,
            "expired": base.expired,
            "skipped_busy": base.skipped_busy,
            **_wilson(rs),
            "sharpe_per_trade": None if (s := stats.sharpe(rs)) is None else round(s, 4),
            "sortino_per_trade": _sortino(rs),
            "calibration": (cal := _calibration(base.trades)),
            "calibration_note": None
            if cal
            else "not measurable: the plans carry no ranking score (the technical specialist sets "
            "none), or too few trades; see by_verdict",
            "by_verdict": _by_verdict(base.trades),
            "by_regime": _by_regime(base.trades, data.index.get("NIFTY")),
            "slippage": {},
            "limits": [
                "no news history: news checks treated as passed",
                "last close stands in for a live quote",
                "no fundamentals in the plan",
                "universe as recorded in the data set (survivorship possible)",
            ],
        }
    )
    for m in SLIPPAGE_MULTIPLIERS:
        if m == 1:
            rep["slippage"]["x1"] = {"expectancy_r": rep["expectancy_r"], "net_inr": rep["net_inr"]}
            continue
        alt = engine.run(strat, data, _with_slippage(rules, m), start, end, params, lock=lock)
        ra = [float(t.r) for t in alt.trades]
        rep["slippage"][f"x{m}"] = {
            "expectancy_r": round(sum(ra) / len(ra), 4) if ra else None,
            "net_inr": str(sum((t.net for t in alt.trades), D(0))),
        }
    return rep


def _jobs(cache: Path, max_symbols: int) -> list[bulk.Job]:
    """Stocks from the advisor's bar cache (``angel:NSE:<token>`` tickers) plus the index jobs."""
    raw = json.loads(cache.read_text(encoding="utf-8"))
    stocks = []
    for name, row in sorted(raw.get("data", {}).items()):
        parts = str(row.get("ticker", "")).split(":")
        if len(parts) == 3 and parts[1] == "NSE" and parts[2].isdigit():
            stocks.append(bulk.Job(name, "NSE", parts[2]))
    return bulk.universe_indices() + stocks[:max_symbols]


def main(argv: Sequence[str] | None = None) -> int:
    """Offline replay over recorded daily bar files: no database. Research windows by default;
    ``--final`` reads the locked holdout once and records it in ``--ledger``."""
    ap = argparse.ArgumentParser(prog="python -m retcom_market.analysis.replay")
    ap.add_argument("--data-dir", required=True, help="market data dir holding hist/")
    ap.add_argument("--universe-cache", required=True, help="advisor bar cache (universe.json)")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--max-symbols", type=int, default=60)
    ap.add_argument(
        "--final", action="store_true", help="read the locked holdout once (needs --ledger)"
    )
    ap.add_argument("--ledger", help="holdout ledger (JSON lines); required with --final")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.final and not a.ledger:
        ap.error("--final needs --ledger")
    start, end = date.fromisoformat(a.start), date.fromisoformat(a.end)
    # Check (and, for --final, record) the holdout read once, before any bar is loaded; the
    # base run and the slippage variants then share that one read.
    HoldoutLock(engine.HOLDOUT_START, Path(a.ledger) if a.ledger else None).check(
        end, "final-validation" if a.final else "research", family=ChatEntryPlan.id, note="replay"
    )
    jobs = _jobs(Path(a.universe_cache), a.max_symbols)
    t0 = _time.time()
    data = sdata.build(None, Path(a.data_dir), start, end, fundamentals_mode="ignore", jobs=jobs)
    rep = run(data, start, end, lock=HoldoutLock(date.max) if a.final else None)
    rep["mode"] = "final-validation (holdout, read once)" if a.final else "research"
    rep["coverage"] = sdata.coverage(data)
    rep["universe"] = {
        "source": "advisor bar cache (today's list: survivorship bias)",
        "stocks": sum(1 for j in jobs if not j.is_index),
    }
    rep["seconds"] = round(_time.time() - t0, 1)
    Path(a.out).write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
    keys = ("trades", "hit_rate", "hit_rate_ci95", "expectancy_r", "profit_factor", "max_dd")
    print(json.dumps({k: rep.get(k) for k in keys}, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
