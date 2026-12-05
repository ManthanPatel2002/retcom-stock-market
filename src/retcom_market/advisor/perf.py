"""Performance metrics (knowledge/17-quant/strategy-evaluation-metrics.md,
05-technical-analysis/risk-management-position-sizing.md#6).

Every closed recommendation counts, winners and losers alike. Metrics on net results (after
charges).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

ZERO = Decimal(0)
MIN_SAMPLE = 30


@dataclass(frozen=True)
class Outcome:
    group: str
    net_pnl: Decimal
    r_multiple: Decimal


@dataclass(frozen=True)
class Metrics:
    n: int
    wins: int
    win_rate: Decimal | None
    expectancy_r: Decimal | None
    avg_win_r: Decimal | None
    avg_loss_r: Decimal | None
    profit_factor: Decimal | None
    net_pnl: Decimal
    max_drawdown_inr: Decimal
    sample_ok: bool
    ci90_low_r: Decimal | None  # normal approx. of expectancy's 90% CI lower bound

    def as_dict(self) -> dict[str, str | int | bool | None]:
        def s(x: Decimal | None) -> str | None:
            return None if x is None else str(x.quantize(Decimal("0.0001")))

        return {
            "n": self.n,
            "wins": self.wins,
            "win_rate": s(self.win_rate),
            "expectancy_r": s(self.expectancy_r),
            "avg_win_r": s(self.avg_win_r),
            "avg_loss_r": s(self.avg_loss_r),
            "profit_factor": s(self.profit_factor),
            "net_pnl_inr": s(self.net_pnl),
            "max_drawdown_inr": s(self.max_drawdown_inr),
            "sample_ok": self.sample_ok,
            "ci90_low_r": s(self.ci90_low_r),
        }


def max_drawdown(pnls: Sequence[Decimal]) -> Decimal:
    peak = eq = dd = ZERO
    for p in pnls:
        eq += p
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    return dd


def metrics(outcomes: Sequence[Outcome]) -> Metrics:
    n = len(outcomes)
    rs = [o.r_multiple for o in outcomes]
    pn = [o.net_pnl for o in outcomes]
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]
    gross_win = sum((p for p in pn if p > 0), ZERO)
    gross_loss = -sum((p for p in pn if p <= 0), ZERO)
    exp = sum(rs, ZERO) / n if n else None
    ci = None
    if n >= 2 and exp is not None:
        var = sum(((r - exp) ** 2 for r in rs), ZERO) / (n - 1)
        ci = exp - Decimal("1.645") * (var.sqrt() / Decimal(n).sqrt())
    return Metrics(
        n=n,
        wins=len(wins),
        win_rate=Decimal(len(wins)) / n * 100 if n else None,
        expectancy_r=exp,
        avg_win_r=sum(wins, ZERO) / len(wins) if wins else None,
        avg_loss_r=sum(losses, ZERO) / len(losses) if losses else None,
        profit_factor=gross_win / gross_loss if gross_loss > 0 else None,
        net_pnl=sum(pn, ZERO),
        max_drawdown_inr=max_drawdown(pn),
        sample_ok=n >= MIN_SAMPLE,
        ci90_low_r=ci,
    )


def by_group(outcomes: Sequence[Outcome]) -> dict[str, Metrics]:
    groups: dict[str, list[Outcome]] = {}
    for o in outcomes:
        groups.setdefault(o.group, []).append(o)
    return {g: metrics(v) for g, v in sorted(groups.items())}


@dataclass(frozen=True)
class ViewScore:
    agent: str
    n: int
    accuracy: Decimal | None  # % correct among non-flat outcomes
    brier: Decimal | None  # lower is better; p = 0.5 + strength/2 for the stated direction


def score_view(bias: str, move_pct: Decimal, flat_band_pct: Decimal) -> str:
    if abs(move_pct) < flat_band_pct:
        return "flat"
    if bias == "neutral":
        return "wrong"
    return "correct" if (move_pct > 0) == (bias == "bull") else "wrong"


def agent_scores(rows: Sequence[tuple[str, str, Decimal, str]]) -> list[ViewScore]:
    """rows: (agent, bias, strength, outcome) for scored directional views."""
    per: dict[str, list[tuple[str, Decimal, str]]] = {}
    for agent, bias, strength, outcome in rows:
        per.setdefault(agent, []).append((bias, strength, outcome))
    out = []
    for agent, items in sorted(per.items()):
        decided = [(b, s, o) for b, s, o in items if o in ("correct", "wrong") and b != "neutral"]
        acc = (
            Decimal(sum(1 for _, _, o in decided if o == "correct")) / len(decided) * 100
            if decided
            else None
        )
        brier: Decimal | None = None
        if decided:
            sq = [
                ((Decimal("0.5") + s / 2) - (Decimal(1) if o == "correct" else ZERO)) ** 2
                for _, s, o in decided
            ]
            brier = sum(sq, ZERO) / len(decided)
        out.append(ViewScore(agent, len(items), acc, brier))
    return out


def phase_gate(
    m: Metrics, months: Decimal, rule_breaches: int, max_dd_limit_inr: Decimal
) -> dict[str, bool]:
    """Phase 1 -> 2 exit criteria (ARCHITECTURE.md#11). All must be True."""
    return {
        "months_ge_3": months >= 3,
        "closed_ge_30": m.n >= MIN_SAMPLE,
        "expectancy_positive": m.expectancy_r is not None and m.expectancy_r > 0,
        "ci90_low_gt_minus_0_05r": m.ci90_low_r is not None and m.ci90_low_r > Decimal("-0.05"),
        "profit_factor_ge_1_2": m.profit_factor is not None and m.profit_factor >= Decimal("1.2"),
        "drawdown_within_limit": m.max_drawdown_inr <= max_dd_limit_inr,
        "no_rule_breaches": rule_breaches == 0,
    }
