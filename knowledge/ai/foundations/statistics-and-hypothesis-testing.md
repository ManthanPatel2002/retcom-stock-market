---
id: ai.foundations.statistics-and-hypothesis-testing
title: Statistics and Hypothesis Testing for Strategy and Model Evaluation
domain: artificial-intelligence
subdomain: foundations
topics: [hypothesis-testing, p-values, confidence-intervals, bootstrap, multiple-testing, deflated-sharpe, diebold-mariano, stationarity-tests, effect-size]
markets: [global, IN]
asset_classes: [multi]
tech_stack: [numpy, scipy, statsmodels]
doc_type: concept
sources: [paper-harvey-liu-zhu-2016, paper-dsr-2014, paper-pbo-2017, paper-diebold-mariano-1995, lib-statsmodels, lib-scipy, book-islp]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2029-12-12
version: 1.0.1
license: internal
reliability: high
status: draft
agents: [coding-agents, performance-reviewer]
related: [probability-bayesian-and-information-theory.md, regression-and-econometrics.md, ../trading-systems/robustness-walk-forward-stress-monte-carlo.md, ../../17-quant/statistics-for-markets.md, ../../17-quant/robustness-testing.md, ../../17-quant/strategy-evaluation-metrics.md]
tags: [t-test, block-bootstrap, adf, kpss, bonferroni, fdr, sharpe-se, newey-west, hac]
---

# Statistics and Hypothesis Testing for Strategy and Model Evaluation

## Summary
A backtest or model result is a **sample statistic**. The questions are always: how uncertain is it, is it different
from zero (or from a baseline), and how many tries did it take to find it? Market data breaks textbook assumptions
(autocorrelation, heteroskedasticity, fat tails), so use **robust standard errors, block bootstrap, and
multiple-testing corrections**. This doc extends `../../17-quant/statistics-for-markets.md` §7 with the engineering
detail coding agents need.

## Core concepts
- **Null hypothesis H₀** (e.g. "mean daily strategy return = 0"), **test statistic**, **p-value** = P(statistic at
  least this extreme | H₀). A p-value is not the probability the strategy works.
- **Type I error** (false discovery) vs **Type II** (missed edge); **power** depends on effect size, noise and n.
- **Confidence interval** — the range that would contain the true value in 95% of repeated samples.
- **Effect size** matters more than significance: a significant 0.01R expectancy is useless after costs.
- **Stationarity:** constant mean/variance/autocorrelation over time. Prices are non-stationary; returns are closer.

## Key tests and formulas
| Question | Test / tool | Notes |
|---|---|---|
| Mean return ≠ 0 | t-test with **HAC (Newey–West)** standard errors | Autocorrelated returns make naive SE too small. `statsmodels` OLS with `cov_type="HAC"`. |
| Sharpe ratio significance | SE(SR) ≈ √((1 + SR²/2)/T) for i.i.d. returns (per-period SR); adjust for skew/kurtosis | Annual SR 1.0 on 1 year of daily data is not significant. |
| Many strategies tried | **Deflated Sharpe Ratio** (`paper-dsr-2014`), **PBO** via CSCV (`paper-pbo-2017`), Bonferroni / Benjamini–Hochberg FDR | Harvey–Liu–Zhu argue t > 3.0 for new factors (`paper-harvey-liu-zhu-2016`). |
| Model A forecasts better than B | **Diebold–Mariano** on the loss differential (`paper-diebold-mariano-1995`) | Use HAC variance; for nested models prefer Clark–West. |
| CI for any metric (expectancy, PF, max DD) | **Block / stationary bootstrap** | Resample blocks (length ≈ T^(1/3) or by trade clusters) to keep dependence. |
| Unit root (non-stationary) | **ADF** (H₀: unit root), **KPSS** (H₀: stationary) | Use both; they can disagree. |
| Normality | Jarque–Bera | Almost always rejected for returns — that is the point. |
| Autocorrelation | Ljung–Box on returns and squared returns | Squared-return autocorrelation = volatility clustering (GARCH). |
| Two win rates differ | Two-proportion z-test or Fisher exact (small n) | Or Bayesian Beta comparison. |

**[Fact]** If you test k independent strategies at α = 0.05, the chance of at least one false positive is
1 − 0.95^k (k = 20 → 64%).

## Python implementation
```python
from collections.abc import Callable

import numpy as np
import numpy.typing as npt
import statsmodels.api as sm


def mean_return_hac(
    returns: npt.NDArray[np.float64], lags: int | None = None
) -> tuple[float, float]:
    """Return (mean, HAC t-stat) for a 1-D return series."""
    r = returns[~np.isnan(returns)]
    if r.size < 30:
        raise ValueError("need at least 30 observations")
    lags = (
        lags if lags is not None else int(4 * (r.size / 100) ** (2 / 9))
    )  # Newey-West rule of thumb
    res = sm.OLS(r, np.ones_like(r)).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return float(res.params[0]), float(res.tvalues[0])


def stationary_bootstrap_ci(
    x: npt.NDArray[np.float64],
    stat: Callable[[npt.NDArray[np.float64]], float],
    n_boot: int = 2000,
    mean_block: int = 10,
    alpha: float = 0.10,
    seed: int = 7,
) -> tuple[float, float]:
    """Politis-Romano stationary bootstrap CI for stat(x); keeps serial dependence."""
    rng = np.random.default_rng(seed)
    n, p = x.size, 1.0 / mean_block
    out = np.empty(n_boot)
    for b in range(n_boot):
        idx = np.empty(n, dtype=np.int64)
        idx[0] = rng.integers(n)
        for t in range(1, n):
            idx[t] = rng.integers(n) if rng.random() < p else (idx[t - 1] + 1) % n
        out[b] = stat(x[idx])
    lo, hi = np.quantile(out, [alpha / 2, 1 - alpha / 2])
    return float(lo), float(hi)
```
Stationarity: `statsmodels.tsa.stattools.adfuller`, `kpss`. Ljung–Box: `statsmodels.stats.diagnostic.acorr_ljungbox`.

## Financial use cases in Retcom
- Gate 6 ("paper expectancy inside the backtest 90% CI") needs a bootstrap CI of backtest expectancy — compute it by
  trade-level block bootstrap, not i.i.d. resampling of days.
- Gate 4 PBO < 0.3 (`advisor/defaults/gates.toml`): CSCV implementation per `paper-pbo-2017`.
- Comparing a new forecast model to the current one: Diebold–Mariano on out-of-sample losses.
- Drift monitor: test whether recent paper expectancy is below the backtest CI after ≥ 20 trades.

## Evaluation of the tests themselves
Simulate: generate data under H₀ (e.g. random-entry strategy with the same holding period and costs) and confirm the
false positive rate ≈ α. This "random strategy benchmark" is also the best baseline for trading rules.

## Strengths, limitations, failure modes
- **Failure modes:** i.i.d. bootstrap on autocorrelated data (CIs too narrow); testing on the data used to choose
  parameters; reporting the best of many backtests without deflation; p-hacking by changing the window; treating
  "not significant" as "no effect" with tiny n; ignoring that regimes change (a significant 2021 result may not hold in 2025).
- **Limitation:** all frequentist tests assume the past distribution is informative about the future.

## Alternatives
Bayesian estimation (posterior intervals, Bayes factors); permutation tests (shuffle signal vs return alignment
within blocks); out-of-sample paper trading as the final test.

## References
`paper-harvey-liu-zhu-2016`, `paper-dsr-2014`, `paper-pbo-2017`, `paper-diebold-mariano-1995`, statsmodels docs.

## Related
[Probability & Bayes](probability-bayesian-and-information-theory.md) · [Robustness testing](../trading-systems/robustness-walk-forward-stress-monte-carlo.md) ·
[Strategy evaluation metrics](../../17-quant/strategy-evaluation-metrics.md) · [Robustness (existing)](../../17-quant/robustness-testing.md)
