"""Walk-forward backtest of the swing scanner on daily bars.

Knowledge: 17-quant/robustness-testing.md, strategy-evaluation-metrics.md#4.
Signals use only bars up to day t (no look-ahead); fills and exits
use the same conservative paper simulator and real charges. No portfolio limits (per-signal test).
Gates implemented: Gate 2 (in-sample) and Gate 3 (out-of-sample, last 30%). Gates 4-6 (robustness,
Monte Carlo, paper shadow) are reported as not run and must pass before promotion.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any

from retcom_market.advisor import perf as pf
from retcom_market.advisor import scan
from retcom_market.advisor.costs import Segment
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.paper import PaperInput, simulate
from retcom_market.advisor.rules import Rules

QTY = 100  # fixed units; R-multiples are size-independent


@dataclass(frozen=True)
class Trade:
    symbol: str
    setup: str
    day_index: int
    r: Decimal
    net: Decimal


def run_swing(
    universe: Mapping[str, Sequence[Bar]],
    sectors: Mapping[str, str],
    params: scan.SwingParams,
    rules: Rules,
    start: int = 260,
    step: int = 1,
) -> list[Trade]:
    trades: list[Trade] = []
    longest = max((len(b) for b in universe.values()), default=0)
    busy_until: dict[str, int] = {}
    for t in range(start, longest - 1, step):
        rets: dict[str, Decimal | None] = {}
        for sym, bars in universe.items():
            if len(bars) > t and t >= 126:
                rets[sym] = (bars[t].close / bars[t - 126].close - 1) * 100
        ranks = scan.rs_ranks(rets)
        for sym, bars in universe.items():
            if len(bars) <= t + 1 or busy_until.get(sym, -1) >= t:
                continue
            ctx = scan.ScanContext(
                sym,
                sectors.get(sym, "unknown"),
                bars[: t + 1],
                ranks.get(sym),
                "backtest",
                bars[t].ts,
            )
            cands, _ = scan.swing(ctx, params)
            for c in cands[:1]:
                entry, stop = Decimal(c["entry"]), Decimal(c["stop_loss"])
                p = PaperInput(
                    side="buy",
                    entry_type="stop",
                    entry=entry,
                    stop=stop,
                    targets=tuple((Decimal(x["price"]), int(x["pct_qty"])) for x in c["targets"]),
                    quantity=QTY,
                    created_at=bars[t + 1].ts,
                    valid_until=bars[t].ts + timedelta(days=3),
                    timeframe="swing",
                    segment=Segment.DELIVERY,
                    holding_days_max=params.hold,
                    impact_cost_pct=Decimal(c["impact_cost_pct"]),
                    invalidation_rule=f"CLOSE_BELOW({stop})",
                )
                res = simulate(p, bars[t + 1 :], rules)
                if res.r_multiple is not None and res.net_pnl is not None:
                    trades.append(Trade(sym, c["strategy_id"], t, res.r_multiple, res.net_pnl))
                    held = len([b for b in bars[t + 1 :] if res.exit_at and b.ts <= res.exit_at])
                    busy_until[sym] = t + held
    return trades


def gates(trades: Sequence[Trade]) -> dict[str, Any]:
    ordered = sorted(trades, key=lambda x: x.day_index)
    cut = int(len(ordered) * 0.7)
    ins = pf.metrics([pf.Outcome("is", x.net, x.r) for x in ordered[:cut]])
    oos = pf.metrics([pf.Outcome("oos", x.net, x.r) for x in ordered[cut:]])
    g2 = (
        ins.n >= 100
        and ins.expectancy_r is not None
        and ins.expectancy_r >= Decimal("0.1")
        and ins.profit_factor is not None
        and ins.profit_factor >= Decimal("1.3")
    )
    g3 = (
        oos.expectancy_r is not None
        and ins.expectancy_r is not None
        and ins.expectancy_r > 0
        and oos.expectancy_r >= ins.expectancy_r / 2
        and oos.profit_factor is not None
        and oos.profit_factor >= Decimal("1.2")
    )
    return {
        "in_sample": ins.as_dict(),
        "out_of_sample": oos.as_dict(),
        "gate2_in_sample": g2,
        "gate3_out_of_sample": g3,
        "gates_not_run": ["gate4_robustness", "gate5_monte_carlo", "gate6_paper_shadow"],
        "passed_backtest_gates": g2 and g3,
    }
