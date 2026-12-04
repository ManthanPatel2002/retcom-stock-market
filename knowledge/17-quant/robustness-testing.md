# Robustness Testing — Walk-Forward, Out-of-Sample, Parameter Stability, Monte Carlo, Regime Splits

## Summary
A backtest shows one path through history with one set of parameters. **Robustness testing**
asks whether the edge survives **new data** (out-of-sample, walk-forward), **nearby parameters**
(plateau, not spike), **different regimes** (bull, bear, range, high/low volatility), **different
instruments** (other stocks, indices, timeframes), **perturbed data** (noise, delayed entries) and
**different trade sequences** (Monte Carlo). Biases and multiple-testing corrections (deflated
Sharpe, PBO, Bonferroni) are in [evidence and backtesting](../05-technical-analysis/evidence-and-backtesting.md).
Approval gates are in [evaluation metrics](strategy-evaluation-metrics.md).

## Detailed explanation

### 1. Data split and walk-forward analysis (WFA)
```
reserve final 20–30% of history as a LOCKED holdout (touch once, at the end)
on the remaining data, anchored or rolling WFA:
  window_IS = 3–5 years (daily strategies) ; window_OOS = 6–12 months ; step = window_OOS
  for each step: optimise parameters on IS (small grid) → trade OOS with chosen params → append OOS results
walk_forward_efficiency (WFE) = annualised OOS return / annualised IS return     # ≥ 0.5 acceptable [Opinion]
stitched OOS equity curve = the only "honest" backtest curve
```
**Purged/embargoed cross-validation** (López de Prado): when labels overlap in time (e.g. 20-day
holding periods), remove training samples within the label horizon of the test fold and add an
embargo gap. Otherwise information leaks.

### 2. Parameter stability (plateau test)
```
grid around chosen params (±20–50% each, 5–9 points per dimension)
heat-map of expectancy_R / Sharpe
robust if ≥ 70% of neighbours have expectancy ≥ 50% of the best value and the same sign
choose the CENTRE of the plateau, not the peak
```

### 3. Regime and sub-period split
| Split | Example cuts (India) |
|---|---|
| Market regime | Nifty above/below 200-DMA; bull (2003–07, 2014–17, 2020–24), bear (2008, 2011, 2020 crash), range (2010–13, 2018–19) |
| Volatility | India VIX percentile < 30 / 30–80 / > 80 |
| Size | Large / mid / small cap |
| Structural changes | T+1 (2023), F&O rule changes (Nov 2024, 2025), closing auction (Aug 2026), STT changes (Oct 2024, Apr 2026) |
Strategy is acceptable if it is profitable in most regimes, or if it is explicitly regime-gated
(then test the gate out-of-sample too).

### 4. Data perturbation and execution tests
- **Entry delay**: enter 1 bar later. A large drop in edge means the system depends on perfect fills.
- **Price noise**: add ±0.1–0.2 × ATR random noise to OHLC; rerun 100×; the edge should degrade
  gracefully.
- **Cost stress**: double the slippage; edge must stay positive.
- **Remove best trades**: drop the top 1–5% of trades; is it still profitable? (Fat right tail is
  normal for trend following. Check that it is not one lucky event.)
- **Cross-instrument**: same rules on other liquid stocks/indices without re-optimising.

### 5. Monte Carlo methods
| Method | What it tests |
|---|---|
| Trade-order shuffle | Drawdown distribution for the same trades |
| Bootstrap with replacement (trades or blocks of days) | Uncertainty of CAGR, DD, Sharpe |
| Random skip (drop 10–20% of trades at random) | Dependence on specific trades |
| Synthetic price paths (block bootstrap of returns) | Rule behaviour on alternative histories |
Output: distributions with 5th/50th/95th percentiles. Use the **95th-percentile drawdown** for
sizing decisions ([drawdown control](../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md)).

### 6. Placebo and null tests
- **Random-entry benchmark**: same exposure, holding period and exits, random entry dates (1,000
  runs). The real strategy should beat ≥ 95% of random runs.
- **Shuffled-signal test**: permute signal dates. The edge should vanish.
- **Level placebo** (for S/R, Fibonacci, OI levels): compare reaction rates at real levels vs
  random levels.

### 7. Complexity budget
Rules of thumb **[Opinion]**: ≤ 3–5 tunable parameters per strategy; ≥ 10× more trades than
free parameters (preferably 30×); simpler beats clever when performance is similar (lower
overfitting risk).

## Formulas / examples (INR)
WFA of a swing breakout system, 2010–2024 (illustrative numbers): IS CAGR 24% → stitched OOS CAGR 13%
→ **WFE 0.54** (acceptable). Plateau: lookback 15–30 days and volume filter 1.3–2.0× all positive;
best at (20, 1.5) and neighbours within 30% → choose (20, 1.5). Locked holdout 2024–2026: expectancy
0.14R vs OOS 0.18R → within the CI → approve for paper trading.

## How to use it in trading/investing
- Automate this pipeline. A strategy version cannot reach users without a robustness report.
- Log the number of variants tried so the deflated Sharpe can be computed honestly.
- Re-run robustness yearly and after any structural market change (new rules, new costs).

## Common mistakes
- Re-optimising after peeking at the holdout ("holdout contamination").
- Treating WFA as automatically robust (it can still be overfit if the optimiser has many knobs).
- Running Monte Carlo on trades that are serially dependent without block bootstrap.

## Sources
- Pardo, R. *The Evaluation and Optimization of Trading Strategies* (2008) — walk-forward analysis, WFE.
- López de Prado, M. *Advances in Financial Machine Learning* (2018) — purged k-fold, embargo, PBO.
- Bailey, D., Borwein, J., López de Prado, M., Zhu, Q. (2017), "The Probability of Backtest Overfitting", *J. Computational Finance* 20(4).
- Aronson, D. *Evidence-Based Technical Analysis* (2006) — data-mining bias, Monte Carlo permutation.
- White, H. (2000), "A Reality Check for Data Snooping", *Econometrica* 68(5).
- Politis, D. & Romano, J. (1994), "The Stationary Bootstrap", *JASA* 89(428).
