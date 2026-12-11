---
id: ai.trading-systems.robustness-walk-forward-stress-monte-carlo
title: Robustness for ML Strategies — Walk-forward Retraining, CPCV, Deflated Sharpe, PBO, Stress Testing and Monte Carlo
domain: trading-systems
subdomain: trading-systems
topics: [walk-forward-testing, combinatorial-purged-cv, deflated-sharpe-ratio, probability-of-backtest-overfitting, stress-testing, monte-carlo-simulation, bootstrap, scenario-analysis]
markets: [IN]
asset_classes: [equity, futures, options]
tech_stack: [numpy, scipy, polars]
doc_type: how-to
sources: [book-afml, paper-dsr-2014, paper-pbo-2017, paper-harvey-liu-zhu-2016, paper-diebold-mariano-1995]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, performance-reviewer]
related: [backtesting-engines-and-data.md, execution-costs-paper-and-live-safety.md, ../machine-learning/validation-and-leakage.md, ../foundations/statistics-and-hypothesis-testing.md, ../../17-quant/robustness-testing.md, ../../17-quant/strategy-evaluation-metrics.md]
tags: [wfo, anchored, rolling, cpcv, dsr, pbo, cscv, trial-count, block-bootstrap, regime-stress, 2020-covid, 2008, shock-scenarios, parameter-plateau]
---

# Robustness for ML Strategies

## Summary
General robustness methods (walk-forward analysis, parameter plateaus, sub-periods, perturbation, Monte Carlo,
placebo tests, complexity budget) are documented in `../../17-quant/robustness-testing.md`. ML models add specific
risks: **many trials** (hyperparameters, features, thresholds), **refitting** over time, and **unstable** feature
importance. This doc adds the ML-specific tools: walk-forward **retraining**, combinatorial purged CV (CPCV),
the **deflated Sharpe ratio** (`paper-dsr-2014`), the **probability of backtest overfitting** (`paper-pbo-2017`), and
stress/Monte Carlo checks of the final trading layer.

## Walk-forward retraining
- Refit the model at each step on data up to t (expanding or rolling window), predict t → t+h, roll forward; purge and
  embargo around boundaries when labels overlap (`../machine-learning/validation-and-leakage.md`).
- Report the **distribution** of per-step metrics, not just the aggregate; a model good in one regime only is fragile.
- Retcom splits: develop 2020-07-01 → 2023-06-30, validate → 2024-11-30, holdout from 2024-12-01 (read once per
  strategy family, `gates.toml`).

## CPCV (combinatorial purged cross-validation, `book-afml`)
Split time into N groups, test on every combination of k groups (purged/embargoed), and stitch test-group predictions
into many backtest paths. Gives a **distribution of Sharpe ratios** instead of one path. Costly; use for final
candidates.

## Deflated Sharpe ratio (DSR)
Adjusts the observed Sharpe for the number of trials, skewness, kurtosis and sample length:
`DSR = Φ( (SR̂ − SR₀) · √(T−1) / √(1 − γ₃·SR̂ + (γ₄−1)/4 · SR̂²) )`, where `SR₀` is the expected maximum Sharpe of N
unskilled trials (≈ `√V[SR] · ((1−γ)Φ⁻¹(1−1/N) + γΦ⁻¹(1−1/(N·e)))`, γ = Euler–Mascheroni ≈ 0.5772). DSR ≥ 0.95 is a
common bar **[Strategy]**. This needs an honest **trial count** — log every variant.

```python
import math
from scipy.stats import norm


def expected_max_sharpe(n_trials: int, var_sr: float) -> float:
    g = 0.5772156649
    return math.sqrt(var_sr) * (
        (1 - g) * norm.ppf(1 - 1 / n_trials) + g * norm.ppf(1 - 1 / (n_trials * math.e))
    )


def deflated_sharpe(
    sr: float, t: int, skew: float, kurt: float, n_trials: int, var_sr: float
) -> float:
    """sr, var_sr per-period (not annualised); kurt = raw kurtosis (3 for normal)."""
    if t < 2 or n_trials < 2:
        raise ValueError("need t >= 2 and n_trials >= 2")
    sr0 = expected_max_sharpe(n_trials, var_sr)
    denom = math.sqrt(1 - skew * sr + (kurt - 1) / 4 * sr**2)
    return float(norm.cdf((sr - sr0) * math.sqrt(t - 1) / denom))
```

## Probability of backtest overfitting (PBO)
Combinatorially symmetric CV (CSCV): split the performance matrix (time blocks × configurations) into halves; pick the
best configuration in-sample; check its out-of-sample rank; PBO = share of splits where the in-sample winner is below
the out-of-sample median. PBO > 0.5 → selection process is likely overfit.

## Model comparison
Compare a new model with the current one on the **same out-of-sample periods**: Diebold–Mariano test for forecast
losses (`paper-diebold-mariano-1995`), paired bootstrap of strategy returns, and a check that improvement survives costs.

## Stress testing and scenarios
| Test | How |
|---|---|
| Historical stress | Replay specific windows: 2020-03 COVID crash, 2022 rate-hike drawdown, high-VIX periods, results seasons, budget days |
| Shock scenarios | Gap of −5%/−10% overnight on open positions; IV +50% for short options; liquidity drop (spread × 3) |
| Regime split | Performance by regime label (`advisor/regime.py`) |
| Data perturbation | Noise on features, missing a data source, delayed news timestamps |
| Cost stress | Costs × 1.5 and × 2 — strategy must stay positive at × 1.5 **[Strategy]** |

## Monte Carlo on trade sequences
Block-bootstrap trade returns (keeps autocorrelation) to get distributions of drawdown, time-to-recover, and risk of
ruin at the planned sizing (0.5% risk per trade). Report the 5th-percentile path, not the median.

## Failure modes
Untracked trials; DSR with a guessed N; CPCV paths treated as independent; stress tests only on calm periods; Monte
Carlo with IID resampling of autocorrelated returns; reading the holdout repeatedly.

## References
`book-afml` (CPCV, DSR context), `paper-dsr-2014`, `paper-pbo-2017`, `paper-harvey-liu-zhu-2016`, `paper-diebold-mariano-1995`.

## Related
[Backtesting engines & data](backtesting-engines-and-data.md) · [Costs & safety](execution-costs-paper-and-live-safety.md) · [Validation & leakage](../machine-learning/validation-and-leakage.md) ·
[Statistics](../foundations/statistics-and-hypothesis-testing.md) · [Robustness testing](../../17-quant/robustness-testing.md) · [Evaluation metrics](../../17-quant/strategy-evaluation-metrics.md)
