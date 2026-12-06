"""Robustness gates on a list of trade R-multiples (strategies PLAN §E-§F; knowledge
17-quant/strategy-evaluation-metrics.md §4 Gates 4-5).

Every gate reports ``pass`` / ``fail`` / ``not_run`` with the reason, so a missing test is never
shown as a pass. Thresholds per category are [Strategy] choices from PLAN §F.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from retcom_market.backtest import stats

Verdict = Literal["pass", "fail", "not_run"]


@dataclass(frozen=True)
class Thresholds:
    mc_dd_p95: float  # Monte Carlo 95th-pct drawdown limit (fraction)
    p_ruin: float = 0.01
    dsr_min: float = 0.95
    pbo_max: float = 0.30
    worst_r: float = -3.0
    cvar5_r: float = -2.0
    min_trades: int = 100


SWING = Thresholds(mc_dd_p95=0.22)
INTRADAY = Thresholds(mc_dd_p95=0.15, min_trades=300)
LONG_TERM = Thresholds(mc_dd_p95=0.35, min_trades=100)
OPTIONS = Thresholds(mc_dd_p95=0.22)
DEFAULT_RISK = 0.005  # 0.5% of equity per trade (PLAN decision A5)


def _g(verdict: Verdict, **detail: Any) -> dict[str, Any]:
    return {"verdict": verdict, **detail}


def robustness(
    rs: Sequence[float],
    n_variants: int,
    th: Thresholds = SWING,
    risk: float = DEFAULT_RISK,
    pbo_value: float | None = None,
    mc_runs: int = 10_000,
) -> dict[str, Any]:
    """Gate 4 (deflated Sharpe, PBO), Gate 5 (Monte Carlo) and the anti-fake checks."""
    n = len(rs)
    wins = sum(1 for r in rs if r > 0)
    ci = stats.wilson(wins, n)
    out: dict[str, Any] = {
        "trades": n,
        "win_rate": None if n == 0 else round(wins / n, 4),
        "win_rate_ci95": None if ci is None else [round(ci[0], 4), round(ci[1], 4)],
        "n_variants": n_variants,
        "risk_per_trade": risk,
    }
    if n < 30:
        reason = f"only {n} trades (need ≥ 30 to test robustness)"
        for k in ("deflated_sharpe", "pbo", "monte_carlo", "anti_fake"):
            out[k] = _g("not_run", reason=reason)
        out["passed"] = False
        return out

    dsr = stats.deflated_sharpe(rs, max(1, n_variants))
    out["deflated_sharpe"] = (
        _g("not_run", reason="Sharpe undefined (no variation)")
        if dsr is None
        else _g(
            "pass" if dsr >= th.dsr_min else "fail",
            value=round(dsr, 4),
            min=th.dsr_min,
            note="trial Sharpe variance unknown: estimator variance used",
        )
    )
    out["pbo"] = (
        _g("not_run", reason="needs the returns of every variant tried (parameter grid run)")
        if pbo_value is None
        else _g(
            "pass" if pbo_value < th.pbo_max else "fail", value=round(pbo_value, 4), max=th.pbo_max
        )
    )
    mc = stats.monte_carlo(rs, risk, runs=mc_runs)
    if mc is None:  # unreachable with ≥ 30 trades; keeps the type narrow without assert
        raise ValueError("monte carlo needs trades")
    mc_ok = mc.dd_p95 <= th.mc_dd_p95 and mc.p_ruin < th.p_ruin
    out["monte_carlo"] = _g(
        "pass" if mc_ok else "fail", **mc.as_dict(), max_dd_p95=th.mc_dd_p95, max_p_ruin=th.p_ruin
    )
    worst = min(rs)
    cv = stats.cvar(rs, 0.05)
    if cv is None:
        raise ValueError("cvar needs trades")
    fake_ok = worst >= th.worst_r and cv >= th.cvar5_r
    out["anti_fake"] = _g(
        "pass" if fake_ok else "fail",
        worst_r=round(worst, 4),
        cvar5_r=round(cv, 4),
        min_worst_r=th.worst_r,
        min_cvar5_r=th.cvar5_r,
    )
    verdicts = [out[k]["verdict"] for k in ("deflated_sharpe", "pbo", "monte_carlo", "anti_fake")]
    out["passed"] = n >= th.min_trades and all(v == "pass" for v in verdicts)
    if n < th.min_trades:
        out["note"] = f"{n} trades < {th.min_trades} required for this category"
    return out
