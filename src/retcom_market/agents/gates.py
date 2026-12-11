"""Promotion gates and the fixed data split (``advisor/defaults/gates.toml``, ARCHITECTURE §5.4).

``gate6`` judges paper results against the backtest; ``drift`` decides when the engine suspends a
version. Both are pure functions on metrics so they are unit-tested.
"""

from __future__ import annotations

import math
import tomllib
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

from retcom_market.advisor import perf as pf

D = Decimal
PATH = Path(__file__).resolve().parents[1] / "advisor" / "defaults" / "gates.toml"


@lru_cache(maxsize=1)
def load(path: str | None = None) -> dict[str, Any]:
    return tomllib.loads(Path(path or PATH).read_text(encoding="utf-8"))


def split() -> dict[str, tuple[date, date]]:
    sp = load()["split"]
    return {
        k: (date.fromisoformat(sp[k][0]), date.fromisoformat(sp[k][1]))
        for k in ("develop", "validate", "test")
    }


def checklist() -> list[dict[str, str]]:
    """Human-readable gate list for the Strategy Factory screen."""
    g = load()
    g3, g6 = g["gate3_out_of_sample"], g["gate6_paper"]
    return [
        {
            "gate": "1 data",
            "rule": "survivorship-free universe, adjusted prices, point-in-time "
            "fundamentals, costs and slippage",
        },
        {
            "gate": "2 in-sample",
            "rule": f"expectancy ≥ {g['gate2_in_sample']['min_expectancy_r']}R"
            f", PF ≥ {g['gate2_in_sample']['min_profit_factor']}, "
            f"≥ {g['gate2_in_sample']['min_trades']} trades",
        },
        {
            "gate": "3 out-of-sample",
            "rule": f"PF ≥ {g3['min_profit_factor']}, max DD ≤ "
            f"{g3['max_drawdown_pct']}% after costs",
        },
        {
            "gate": "4 robustness",
            "rule": f"±{g['gate4_robustness']['param_shift_pct']}% params, "
            f"{g['gate4_robustness']['min_regimes_ok']} of 3 regimes, "
            f"PBO < {g['gate4_robustness']['max_pbo']}",
        },
        {"gate": "5 Monte Carlo", "rule": f"P(ruin) < {g['gate5_monte_carlo']['max_p_ruin']}"},
        {
            "gate": "6 paper",
            "rule": f"≥ {g6['min_trades']} trades and {g6['min_days']} days; "
            f"within {g6['max_gap_pct']}% of backtest",
        },
        {"gate": "7 approval", "rule": "your manual approval (paper only, no live orders)"},
    ]


@dataclass(frozen=True)
class Gate6:
    passed: bool
    reasons: tuple[str, ...]
    paper: dict[str, Any]


def _ci_low(rs: list[Decimal], level: Decimal) -> Decimal | None:
    """Lower bound of a normal-approximation CI on the mean R."""
    n = len(rs)
    if n < 2:
        return None
    mean = sum(rs, D(0)) / n
    var = sum(((x - mean) ** 2 for x in rs), D(0)) / (n - 1)
    z = D("1.645") if level == D("0.90") else D("1.96")
    return mean - z * D(str(math.sqrt(float(var)))) / D(str(math.sqrt(n)))


def gate6(paper_r: list[Decimal], days: int, backtest_expectancy_r: Decimal | None) -> Gate6:
    """Paper results of a version against its backtest (knowledge Gate 6 + design gap rule)."""
    g = load()["gate6_paper"]
    m = pf.metrics([pf.Outcome("x", r, r) for r in paper_r])
    reasons: list[str] = []
    if m.n < int(g["min_trades"]):
        reasons.append(f"only {m.n} paper trades (< {g['min_trades']})")
    if days < int(g["min_days"]):
        reasons.append(f"only {days} paper days (< {g['min_days']})")
    if backtest_expectancy_r is None:
        reasons.append("no backtest expectancy to compare with")
    elif m.expectancy_r is None or m.expectancy_r <= 0:
        reasons.append("paper expectancy is not positive")
    else:
        gap = abs(m.expectancy_r - backtest_expectancy_r) / abs(backtest_expectancy_r) * 100
        if gap > D(str(g["max_gap_pct"])):
            reasons.append(f"paper expectancy {gap:.0f}% away from backtest")
    return Gate6(not reasons, tuple(reasons), m.as_dict())


def drifted(paper_r: list[Decimal], backtest_expectancy_r: Decimal | None) -> str | None:
    """Reason to suspend, or None: after ``drift.min_trades`` paper trades the upper 90% bound of
    paper expectancy is below the backtest expectancy (the edge is not showing up)."""
    if backtest_expectancy_r is None or len(paper_r) < int(load()["drift"]["min_trades"]):
        return None
    low = _ci_low([-x for x in paper_r], D("0.90"))  # upper bound of mean = -(low of negated)
    if low is None:
        return None
    upper = -low
    if upper < backtest_expectancy_r:
        return (
            f"paper expectancy upper bound {upper:.2f}R < backtest "
            f"{backtest_expectancy_r:.2f}R after {len(paper_r)} trades"
        )
    return None


@dataclass(frozen=True)
class BacktestVerdict:
    passed: bool
    reasons: tuple[str, ...]
    notes: tuple[str, ...] = ()


def backtest_gates(
    in_sample: dict[str, Any],
    out_of_sample: dict[str, Any],
    horizon: str,
    pbo: float | None = None,
) -> BacktestVerdict:
    """Gates 2-5 on the develop (in-sample) and validate (out-of-sample) reports produced by
    ``strategies.evaluate.report``. Missing numbers fail: no gate passes by default."""
    g = load()
    g2, g3, g5 = g["gate2_in_sample"], g["gate3_out_of_sample"], g["gate5_monte_carlo"]
    reasons: list[str] = []

    def num(rep: dict[str, Any], k: str) -> Decimal | None:
        v = rep.get(k)
        return None if v is None else D(str(v))

    min_n = int(g2["min_trades_long_term" if horizon == "long_term" else "min_trades"])
    ie, ipf, n = (
        num(in_sample, "expectancy_r"),
        num(in_sample, "profit_factor"),
        in_sample.get("trades", 0),
    )
    if n < min_n:
        reasons.append(f"in-sample: {n} trades (< {min_n})")
    if ie is None or ie < D(str(g2["min_expectancy_r"])):
        reasons.append(f"in-sample expectancy {ie}R < {g2['min_expectancy_r']}R")
    if ipf is None or ipf < D(str(g2["min_profit_factor"])):
        reasons.append(f"in-sample PF {ipf} < {g2['min_profit_factor']}")
    oe, opf, dd = (
        num(out_of_sample, "expectancy_r"),
        num(out_of_sample, "profit_factor"),
        num(out_of_sample, "max_dd"),
    )
    if opf is None or opf < D(str(g3["min_profit_factor"])):
        reasons.append(f"out-of-sample PF {opf} < {g3['min_profit_factor']}")
    if oe is None or ie is None or ie <= 0 or oe < ie * D(str(g3["min_expectancy_ratio"])):
        reasons.append(f"out-of-sample expectancy {oe}R < {g3['min_expectancy_ratio']} x in-sample")
    if dd is None or dd * 100 > D(str(g3["max_drawdown_pct"])):
        reasons.append(f"out-of-sample max drawdown {dd} > {g3['max_drawdown_pct']}%")
    mc = (out_of_sample.get("gates") or {}).get("monte_carlo") or {}
    p_ruin = mc.get("p_ruin")
    if p_ruin is None or D(str(p_ruin)) >= D(str(g5["max_p_ruin"])):
        reasons.append(f"Monte Carlo P(ruin) {p_ruin} (needs < {g5['max_p_ruin']})")
    max_pbo = D(str(g["gate4_robustness"]["max_pbo"]))
    if pbo is None:
        reasons.append("Gate 4 not run: no PBO (needs a walk-forward grid that fits the split)")
    elif D(str(pbo)) >= max_pbo:
        reasons.append(f"PBO {pbo:.2f} (needs < {max_pbo})")
    notes = (
        *(
            ("synthetic option prices (labelled): forward paper (Gate 6) decides",)
            if in_sample.get("synthetic") or out_of_sample.get("synthetic")
            else ()
        ),
    )
    return BacktestVerdict(not reasons, tuple(reasons), notes)
