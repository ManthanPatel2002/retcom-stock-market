"""Backtest one strategy version on the fixed split and record the evidence (ARCHITECTURE §5.4).

develop = in-sample (Gate 2), validate = out-of-sample (Gate 3) + Monte Carlo (Gate 5); the
walk-forward option adds PBO over the parameter grid (Gate 4). The test window is the engine's
locked holdout: ``final=True`` reads it once per strategy family (HoldoutLock ledger).

Results are evidence only: a version that passes moves ``candidate → backtested`` (engine move);
paper trading and approval stay the user's decisions. Nothing here changes a trading version's
parameters.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Literal, Protocol

from sqlalchemy.orm import Session

from retcom_market.advisor import db
from retcom_market.agents import gates, lifecycle
from retcom_market.agents.catalog import meta
from retcom_market.strategies import engine, evaluate
from retcom_market.strategies.base import Strategy
from retcom_market.strategies.extended import extended

# Walk-forward shapes (train, test, purge days ≥ max holding) that fit the ~3-year develop window
# of gates.toml. Long-term keeps the engine's shape: its purge (≥ 1 year holding) cannot fit until
# older charges are in rules.toml, so Gate 4 does not run and long-term versions cannot pass yet.
WF_FIT = {
    "swing": (365, 182, 30),
    "intraday": (365, 91, 1),
    "options_intraday": (365, 91, 1),
    "options_weekly": (365, 182, 10),
}


Check = Literal["wide", "real_options"]


class Runner(Protocol):
    """Runs a strategy over a date range and returns ``evaluate.report``-shaped dicts."""

    def report(
        self, strat: Strategy, start: date, end: date, params: Mapping[str, Decimal], final: bool
    ) -> tuple[dict[str, Any], int]: ...


@dataclass
class EngineRunner:
    """The real engine on a loaded ``Dataset`` (built once for the whole split)."""

    data: engine.Dataset
    rules: Any
    n_variants: int = 1  # versions of this strategy tried so far (deflates the Sharpe check)

    def report(
        self, strat: Strategy, start: date, end: date, params: Mapping[str, Decimal], final: bool
    ) -> tuple[dict[str, Any], int]:
        r = engine.run(
            strat,
            self.data,
            self.rules,
            start,
            end,
            params,
            mode="final-validation" if final else "research",
        )
        rep = evaluate.report(r.trades, strat.style, n_variants=self.n_variants)
        rep["extended"] = extended(r.trades, self.data.index.get("NIFTY", ()), start, end)
        rep["signals"], rep["expired"] = r.signals, r.expired
        rep["recent_trades"] = [t.as_dict() for t in r.trades[-100:]]
        return rep, len(r.trades)


def windows(strat: Strategy, first_day: date | None = None) -> dict[str, tuple[date, date]]:
    """The fixed split, with starts clipped to the first day the style has data."""
    sp = gates.split()
    if first_day is None:
        return sp
    return {k: (max(a, first_day), b) for k, (a, b) in sp.items()}


def evaluate_version(
    s: Session,
    runner: Runner,
    strat: Strategy,
    version: int,
    *,
    first_day: date | None = None,
    final: bool = False,
    pbo: float | None = None,
    extra: Mapping[str, Any] | None = None,
    check: Check | None = None,
) -> dict[str, Any]:
    """``check``: a robustness check stored beside the normal evidence; it never passes or fails a
    gate. ``wide`` = the point-in-time top-300 universe (strategies/wide.py), ``real_options`` =
    real option prices instead of modelled ones (strategies/realopt.py)."""
    if check and final:
        raise ValueError("the locked test window is read once, on the normal universe")
    row = s.get(db.StrategyVersion, (strat.id, version))
    if row is None:
        raise LookupError(f"unknown version {strat.id} v{version}")
    params = {k: Decimal(str(v)) for k, v in (row.params or {}).items()}
    m = meta(strat)
    w = windows(strat, first_day)
    reps: dict[str, dict[str, Any]] = {}
    for split in ("develop", "validate", *(("test",) if final else ())):
        a, b = w[split]
        rep, n = runner.report(strat, a, b, params, split == "test")
        rep = json.loads(json.dumps(rep, default=str))
        reps[split] = rep
        s.add(
            db.StrategyBacktest(
                id=f"bt-{datetime.now(UTC):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}",
                strategy_id=strat.id,
                kind=check or "split",
                start_day=a,
                end_day=b,
                params={k: str(v) for k, v in params.items()},
                synthetic=bool(rep.get("synthetic")),
                trades=n,
                report=rep,
                agent=m.agent,
                horizon=m.horizon,
                strategy_version=version,
                split=split,
            )
        )
    if check:
        ins, oos = _brief(reps["develop"]), _brief(reps["validate"])
        res = {
            "in_sample": ins,
            "out_of_sample": oos,
            "holds": all((x["expectancy_r"] or 0) > 0 for x in (ins, oos)),
            "evaluated_at": datetime.now(UTC).isoformat(),
            **(dict(extra) if extra else {}),
        }
        row.metrics = {**(row.metrics or {}), check: res}
        s.flush()
        return {"strategy_id": strat.id, "version": version, check: res}
    verdict = gates.backtest_gates(reps["develop"], reps["validate"], m.horizon, pbo)
    metrics = dict(row.metrics or {})
    metrics.update(
        {
            "in_sample": _brief(reps["develop"]),
            "out_of_sample": _brief(reps["validate"]),
            "passed_backtest_gates": verdict.passed,
            "gate_reasons": list(verdict.reasons),
            "notes": list(verdict.notes),
            "evaluated_at": datetime.now(UTC).isoformat(),
            # evidence an approval records (lifecycle.approval_evidence)
            "data_range": {k: [a.isoformat(), b.isoformat()] for k, (a, b) in w.items()},
            "provenance": reps["validate"].get("provenance") or {},
            "synthetic": any(bool(r.get("synthetic")) for r in reps.values()),
            **({"test": _brief(reps["test"])} if "test" in reps else {}),
            **(dict(extra) if extra else {}),
        }
    )
    row.metrics = metrics
    moved = None
    if verdict.passed and row.status == "candidate":
        lifecycle.move(
            s, strat.id, version, "backtested", actor="engine", note="passed backtest gates 2-5"
        )
        moved = "backtested"
    s.flush()
    return {
        "strategy_id": strat.id,
        "version": version,
        "agent": m.agent,
        "horizon": m.horizon,
        "windows": {k: [a.isoformat(), b.isoformat()] for k, (a, b) in w.items()},
        "passed": verdict.passed,
        "reasons": list(verdict.reasons),
        "notes": list(verdict.notes),
        "moved_to": moved,
        "status": row.status,
        "in_sample": metrics["in_sample"],
        "out_of_sample": metrics["out_of_sample"],
    }


def _risk_inr() -> Decimal:
    """₹ risked per trade by the advisor (risk.toml: capital × risk per trade)."""
    from retcom_market.advisor.risk import load_risk_config

    cfg = load_risk_config()
    return cfg.capital_inr * cfg.risk_per_trade_pct / 100


def _brief(rep: Mapping[str, Any]) -> dict[str, Any]:
    keep: Sequence[str] = (
        "trades",
        "expectancy_r",
        "profit_factor",
        "max_dd",
        "net_inr",
        "avg_win_r",
        "avg_loss_r",
        "synthetic",
        "years",
    )
    out = {k: rep.get(k) for k in keep}
    out["n"] = int(rep.get("trades") or 0)  # store.submit reads ``n`` (pf.Metrics shape)
    # The engine trades fixed 100-unit lots (R is size-independent), so its ₹ total depends on
    # share prices. Report it under an explicit name and add ₹ at the advisor's real sizing.
    fixed = out.pop("net_inr", None)
    out["net_inr_fixed_units"] = (
        None if fixed is None else str(Decimal(str(fixed)).quantize(Decimal("0.01")))
    )
    e, n = rep.get("expectancy_r"), int(rep.get("trades") or 0)
    sum_r = None if e is None else (Decimal(str(e)) * n).quantize(Decimal("0.01"))
    out["sum_r"] = None if sum_r is None else str(sum_r)
    out["net_inr_at_risk"] = (
        None if sum_r is None else str((sum_r * _risk_inr()).quantize(Decimal(1)))
    )
    out["max_drawdown_pct"] = (
        None if rep.get("max_dd") is None else round(float(rep["max_dd"]) * 100, 2)
    )
    g = rep.get("gates") or {}
    out["win_rate"], out["win_rate_ci95"] = g.get("win_rate"), g.get("win_rate_ci95")
    out["monte_carlo"] = g.get("monte_carlo")
    out["deflated_sharpe"] = g.get("deflated_sharpe")
    out["extended"] = rep.get("extended") or {}
    return out
