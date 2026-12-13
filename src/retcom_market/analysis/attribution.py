"""Strategy attribution: paper results vs the backtest, with uncertainty.

Uses ``advisor.perf.metrics`` (expectancy, profit factor, drawdown, 90% CI of expectancy) and the
Wilson interval from ``backtest.stats`` for the win rate. Compares with the stored out-of-sample
backtest metrics, splits by regime, measures cost drag and loss clustering. Small samples are said
to be small: the comparison is "inconclusive" when perf says the sample is not enough."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from retcom_market.advisor import perf
from retcom_market.backtest.stats import wilson

D = Decimal


def _q(x: Decimal, p: str = "0.01") -> Decimal:
    return x.quantize(D(p), ROUND_HALF_UP)


@dataclass(frozen=True)
class TradeOutcome:
    net_pnl: Decimal
    r_multiple: Decimal
    exit_at: datetime
    charges: Decimal = Decimal(0)
    regime: str | None = None
    slippage_bps: Decimal | None = None  # actual fill vs the model's fill


@dataclass
class Attribution:
    strategy_id: str
    paper: dict[str, Any]
    win_rate_ci95_pct: tuple[Decimal, Decimal] | None  # Wilson, same unit as perf win_rate (%)
    backtest: dict[str, Any]
    verdict: str  # "inconclusive" | "in_line" | "below_backtest" | "above_backtest"
    expectancy_gap_r: Decimal | None
    cost_drag_pct: Decimal | None  # charges / gross P&L before charges (absolute)
    max_consecutive_losses: int
    by_regime: dict[str, dict[str, Any]]
    avg_slippage_bps: Decimal | None
    notes: list[str] = field(default_factory=list)


def _dec(v: Any) -> Decimal | None:
    try:
        return None if v is None else D(str(v))
    except ArithmeticError:
        return None


def attribute(
    strategy_id: str, outcomes: Sequence[TradeOutcome], backtest_oos: Mapping[str, Any] | None
) -> Attribution:
    ordered = sorted(outcomes, key=lambda o: o.exit_at)
    m = perf.metrics([perf.Outcome(strategy_id, o.net_pnl, o.r_multiple) for o in ordered])
    ci = wilson(m.wins, m.n)
    bt = dict(backtest_oos or {})
    bt_exp = _dec(bt.get("expectancy_r"))
    gap = _q(m.expectancy_r - bt_exp) if m.expectancy_r is not None and bt_exp is not None else None
    streak = best = 0
    for o in ordered:
        streak = streak + 1 if o.net_pnl < 0 else 0
        best = max(best, streak)
    gross = sum((abs(o.net_pnl + o.charges) for o in ordered), D(0))
    charges = sum((o.charges for o in ordered), D(0))
    regimes: dict[str, list[TradeOutcome]] = {}
    for o in ordered:
        regimes.setdefault(o.regime or "unknown", []).append(o)
    slips = [o.slippage_bps for o in ordered if o.slippage_bps is not None]
    out = Attribution(
        strategy_id=strategy_id,
        paper={k: v for k, v in m.as_dict().items()},
        win_rate_ci95_pct=(_q(D(ci[0]) * 100), _q(D(ci[1]) * 100)) if ci else None,
        backtest=bt,
        verdict="inconclusive",
        expectancy_gap_r=gap,
        cost_drag_pct=_q(charges / gross * 100) if gross > 0 else None,
        max_consecutive_losses=best,
        by_regime={
            k: perf.metrics([perf.Outcome(k, o.net_pnl, o.r_multiple) for o in v]).as_dict()
            for k, v in regimes.items()
        },
        avg_slippage_bps=_q(sum(slips, D(0)) / len(slips)) if slips else None,
    )
    if m.n == 0:
        out.notes.append("No closed paper trades yet.")
        return out
    if not m.sample_ok:
        out.notes.append(f"Only {m.n} closed paper trades: too few to judge against the backtest.")
        return out
    if bt_exp is None:
        out.notes.append("No out-of-sample backtest expectancy stored for this strategy.")
    elif m.expectancy_r is not None and m.ci90_low_r is not None:
        # perf gives the lower bound of a normal 90% interval; the upper bound is symmetric.
        hi = m.expectancy_r + (m.expectancy_r - m.ci90_low_r)
        if bt_exp < m.ci90_low_r:
            out.verdict = "above_backtest"
        elif bt_exp > hi:
            out.verdict = "below_backtest"
        else:
            out.verdict = "in_line"
        out.notes.append(
            f"Backtest expectancy {bt_exp}R vs paper 90% interval {_q(m.ci90_low_r)}R to {_q(hi)}R."
        )
    if m.ci90_low_r is not None and m.ci90_low_r <= 0:
        out.notes.append("The 90% interval of paper expectancy includes zero or less.")
    return out
