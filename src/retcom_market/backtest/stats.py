"""Strategy statistics for the backtest gates (strategies PLAN §D-§F).

Money stays Decimal elsewhere; these are dimensionless statistics (R-multiples, ratios,
probabilities), so they use float. Formulas:
- Wilson interval: knowledge/17-quant/statistics-for-markets.md §8
- Deflated Sharpe, PBO (CSCV), Benjamini-Hochberg:
  knowledge/05-technical-analysis/evidence-and-backtesting.md §5
- Monte Carlo (order shuffle, random skip, 95th-pct drawdown):
  knowledge/17-quant/robustness-testing.md §5
"""

from __future__ import annotations

import itertools
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import NormalDist, fmean, pstdev

N01 = NormalDist()
EULER_GAMMA = 0.5772156649015329


def wilson(wins: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """Wilson score interval for a win rate; None when there are no trades."""
    if n <= 0:
        return None
    if not 0 <= wins <= n:
        raise ValueError("wins must be between 0 and n")
    p = wins / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def moments(xs: Sequence[float]) -> tuple[float, float, float, float]:
    """mean, population stdev, skewness γ3, (non-excess) kurtosis γ4."""
    if len(xs) < 2:
        raise ValueError("need at least 2 observations")
    m, sd = fmean(xs), pstdev(xs)
    if sd == 0:
        return m, 0.0, 0.0, 3.0
    g3 = fmean([((x - m) / sd) ** 3 for x in xs])
    g4 = fmean([((x - m) / sd) ** 4 for x in xs])
    return m, sd, g3, g4


def sharpe(xs: Sequence[float]) -> float | None:
    """Per-observation Sharpe (mean / stdev), not annualised. None if undefined."""
    if len(xs) < 2:
        return None
    m, sd, _, _ = moments(xs)
    return None if sd == 0 else m / sd


def sr_variance(sr: float, t: int, g3: float, g4: float) -> float:
    """Variance of the Sharpe estimator (Mertens/Lo, as used inside the DSR denominator)."""
    return (1 - g3 * sr + (g4 - 1) / 4 * sr * sr) / (t - 1)


def expected_max_sharpe(n_trials: int, sr_var: float) -> float:
    """SR0: expected maximum Sharpe of N unskilled trials (Bailey & López de Prado 2014)."""
    if n_trials <= 1:
        return 0.0
    a = N01.inv_cdf(1 - 1 / n_trials)
    b = N01.inv_cdf(1 - 1 / (n_trials * math.e))
    return math.sqrt(max(sr_var, 0.0)) * ((1 - EULER_GAMMA) * a + EULER_GAMMA * b)


def deflated_sharpe(
    xs: Sequence[float], n_trials: int, trials_sr_var: float | None = None
) -> float | None:
    """Probability that the true Sharpe beats the best of ``n_trials`` unskilled variants.

    ``trials_sr_var`` is the variance of Sharpe ratios across the variants tried. When it is not
    known it falls back to the estimator variance of this series ([Strategy] assumption, stated in
    the report). None when the Sharpe is undefined or there are fewer than 3 observations.
    """
    if len(xs) < 3 or n_trials < 1:
        return None
    m, sd, g3, g4 = moments(xs)
    if sd == 0:
        return None
    sr, t = m / sd, len(xs)
    var = trials_sr_var if trials_sr_var is not None else sr_variance(sr, t, g3, g4)
    sr0 = expected_max_sharpe(n_trials, var)
    den = 1 - g3 * sr + (g4 - 1) / 4 * sr * sr
    if den <= 0:
        return None
    return N01.cdf((sr - sr0) * math.sqrt(t - 1) / math.sqrt(den))


def pbo(matrix: Sequence[Sequence[float]], blocks: int = 16) -> float | None:
    """Probability of Backtest Overfitting by CSCV.

    ``matrix[v][t]`` is variant v's return in period t (all the same length). The periods are cut
    into ``blocks`` equal blocks; for every way of choosing half of them as in-sample, the best
    in-sample variant (by mean) is ranked out of sample. PBO = share of splits where that variant
    is at or below the out-of-sample median (logit ≤ 0). None if there is too little data.
    """
    n_var = len(matrix)
    if n_var < 2 or blocks < 2 or blocks % 2:
        return None
    t = len(matrix[0])
    if any(len(row) != t for row in matrix):
        raise ValueError("all variants need the same number of periods")
    size = t // blocks
    if size < 1:
        return None
    cuts = [(i * size, (i + 1) * size) for i in range(blocks)]

    def mean_over(row: Sequence[float], ids: Sequence[int]) -> float:
        vals = [x for i in ids for x in row[cuts[i][0] : cuts[i][1]]]
        return fmean(vals)

    below = total = 0
    for ins in itertools.combinations(range(blocks), blocks // 2):
        oos = [i for i in range(blocks) if i not in ins]
        is_scores = [mean_over(row, ins) for row in matrix]
        best = max(range(n_var), key=lambda v: (is_scores[v], -v))
        oos_scores = [mean_over(row, oos) for row in matrix]
        rank = 1 + sum(1 for s in oos_scores if s < oos_scores[best])  # 1 = worst
        omega = rank / (n_var + 1)
        total += 1
        if math.log(omega / (1 - omega)) <= 0:
            below += 1
    return below / total


def benjamini_hochberg(pvals: Sequence[float], q: float = 0.10) -> list[bool]:
    """Which hypotheses are rejected (discoveries) at false-discovery rate q."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    k = 0
    for rank, i in enumerate(order, start=1):
        if pvals[i] <= rank / m * q:
            k = rank
    keep = set(order[:k])
    return [i in keep for i in range(m)]


def max_drawdown(equity: Sequence[float]) -> float:
    """Largest peak-to-trough fall as a fraction of the peak (0.25 = 25%)."""
    peak, worst = -math.inf, 0.0
    for e in equity:
        peak = max(peak, e)
        if peak > 0:
            worst = max(worst, (peak - e) / peak)
    return worst


def equity_curve(rs: Sequence[float], risk: float, start: float = 1.0) -> list[float]:
    """Compounded equity when each trade risks ``risk`` of current equity (fixed-fractional)."""
    out, e = [start], start
    for r in rs:
        e = max(0.0, e * (1 + r * risk))
        out.append(e)
    return out


def cvar(rs: Sequence[float], tail: float = 0.05) -> float | None:
    """Average of the worst ``tail`` share of trades (at least one trade)."""
    if not rs:
        return None
    k = max(1, math.floor(len(rs) * tail))
    return fmean(sorted(rs)[:k])


@dataclass(frozen=True)
class MonteCarlo:
    runs: int
    dd_p5: float
    dd_p50: float
    dd_p95: float
    ret_p5: float
    ret_p50: float
    ret_p95: float
    p_ruin: float

    def as_dict(self) -> dict[str, float | int]:
        return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in self.__dict__.items()}


def _pct(sorted_xs: Sequence[float], p: float) -> float:
    i = min(len(sorted_xs) - 1, max(0, math.ceil(p * len(sorted_xs)) - 1))
    return sorted_xs[i]


def monte_carlo(
    rs: Sequence[float],
    risk: float,
    runs: int = 10_000,
    seed: int = 7,
    skip: float = 0.0,
    ruin: float = 0.30,
) -> MonteCarlo | None:
    """Trade-order shuffle (optionally dropping ``skip`` of trades at random).

    Reports drawdown and total-return percentiles and P(ruin) = share of runs whose equity ever
    falls ``ruin`` below the start. Seeded, so the same inputs give the same report.
    """
    if not rs or runs < 1:
        return None
    rng = random.Random(seed)  # noqa: S311 - seeded resampling for reproducible reports, not security
    dds: list[float] = []
    rets: list[float] = []
    ruined = 0
    base = list(rs)
    for _ in range(runs):
        xs = [x for x in base if rng.random() >= skip] if skip else base[:]
        rng.shuffle(xs)
        eq = equity_curve(xs, risk)
        dds.append(max_drawdown(eq))
        rets.append(eq[-1] - 1)
        if min(eq) <= 1 - ruin:
            ruined += 1
    dds.sort()
    rets.sort()
    return MonteCarlo(
        runs,
        _pct(dds, 0.05),
        _pct(dds, 0.50),
        _pct(dds, 0.95),
        _pct(rets, 0.05),
        _pct(rets, 0.50),
        _pct(rets, 0.95),
        ruined / runs,
    )
