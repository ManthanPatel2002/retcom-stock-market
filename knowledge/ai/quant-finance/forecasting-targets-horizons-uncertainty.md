---
id: ai.quant-finance.forecasting-targets-horizons-uncertainty
title: Financial Forecasting — Targets (Price, Return, Volatility, Direction), Multi-horizon Forecasts and Forecast Uncertainty
domain: quantitative-finance
subdomain: quant-finance
topics: [price-forecasting, return-forecasting, volatility-forecasting, direction-classification, multi-horizon-forecasting, forecast-uncertainty, quantile-regression, conformal-prediction, forecast-evaluation]
markets: [IN, global]
asset_classes: [equity, index, options, multi]
tech_stack: [numpy, scikit-learn, lightgbm, statsmodels]
doc_type: concept
sources: [book-fpp3, paper-diebold-mariano-1995, arxiv-2107.07511, book-afml, arxiv-2205.13504, paper-gu-kelly-xiu-2020]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, financial-advisor, performance-reviewer]
related: [volatility-forecasting.md, cross-sectional-ranking-and-factor-models.md, signal-generation-and-ensembles.md, ../deep-learning/deep-time-series-forecasting.md, ../governance/explainability-calibration-uncertainty.md, ../../25-ai-ml/ml-for-markets.md]
tags: [target-design, horizon, quantiles, prediction-interval, coverage, pinball-loss, out-of-sample-r2, hit-rate, no-guarantee]
---

# Financial Forecasting: Targets, Horizons, Uncertainty

## Summary
**What you forecast decides whether forecasting can work.** Price levels are non-stationary and essentially a random
walk at short horizons; forecasting them produces impressive-looking but useless charts. Better targets are
**volatility** (persistent, forecastable), **relative returns across stocks** (ranking), **setup outcomes**
(triple-barrier), and **distributions/quantiles** rather than point values. Every forecast shown by Retcom must carry
its **uncertainty** and must never be presented as a guarantee **[Fact — product rule]**.

## Target types
| Target | Predictability | Typical metric | Retcom use |
|---|---|---|---|
| Price level P_{t+h} | Very low beyond persistence | — (don't) | None. Levels come from the scanner rules, not from forecasts. |
| Return r_{t→t+h} (single stock, time series) | Very low; out-of-sample R² near 0 | OOS R² vs historical mean, DM test | Rarely; as a weak input. |
| **Cross-sectional relative return** (rank) | Low but exploitable | Rank IC, top–bottom spread | Long-term/swing candidate ranking. |
| **Direction** (up/down) | Low; ~50–55% hit rates are typical for honest models **[Opinion]** | Log loss, AUC, calibration | Confidence input; never a standalone signal. |
| **Setup outcome** (target before stop, triple-barrier) | Moderate (path + volatility) | Log loss, precision at chosen threshold, expectancy of taken trades | Meta-label filter for scanner setups. |
| **Volatility / range** | High (clustering) | QLIKE, MSE on log variance | Sizing, stops, options. |
| Volume / liquidity | High (seasonality) | MASE | Execution, liquidity filters. |
| Event reaction (results-day move size) | Moderate for magnitude, low for sign | Pinball loss, coverage | Options around events; risk. |

## Multi-horizon forecasting
- **Direct** (one model per horizon h) vs **recursive** (one-step model iterated — errors compound) vs **multi-output**
  (one model, vector output: TFT, N-HiTS).
- Horizons should match decisions: intraday (minutes–hours), swing (2–20 sessions), long-term (3–12 months).
- Labels for different horizons overlap → purge with the **longest** horizon.
- Check **coherence**: forecasts across horizons should not contradict (e.g. 5-day vol forecast below 1-day vol × √5
  by a lot is suspicious).

## Forecast uncertainty
1. **Model-based intervals** (ARIMA/GARCH): assume the model is right; too narrow in crises.
2. **Quantile regression / pinball loss** (`LightGBM objective="quantile"`, `GradientBoostingRegressor(loss="quantile")`):
   direct conditional quantiles (e.g. 10/50/90%). Watch for quantile crossing (sort or fit jointly).
3. **Probabilistic models** (DeepAR, Student-t GARCH): full predictive distributions.
4. **Ensembles** (seeds, bootstrap, model families): spread of member forecasts ≈ epistemic uncertainty.
5. **Conformal prediction** (`arxiv-2107.07511`): distribution-free intervals with coverage guarantees under
   exchangeability; for time series use **adaptive/rolling conformal** variants because exchangeability fails —
   calibrate residual quantiles on the most recent window and monitor realised coverage.

**Rule:** if an interval's realised coverage on recent data deviates from nominal by more than ~5 points (e.g. 80%
intervals covering only 70%), widen/recalibrate and lower the displayed confidence **[Strategy]**.

## Python: empirical rolling-conformal interval
```python
import numpy as np
import numpy.typing as npt


def rolling_conformal_interval(
    point: float, past_abs_errors: npt.NDArray[np.float64], coverage: float = 0.8, min_n: int = 50
) -> tuple[float, float]:
    """Symmetric interval from the (1-alpha) quantile of recent absolute OOS errors (most recent window only)."""
    e = past_abs_errors[~np.isnan(past_abs_errors)]
    if e.size < min_n:
        raise ValueError("not enough out-of-sample errors to calibrate")
    q = np.quantile(e, min(1.0, coverage * (1 + 1 / e.size)))  # finite-sample correction
    return point - q, point + q
```
Errors must be **out-of-sample** errors of the same model on earlier dates, never in-sample residuals.

## Evaluation (forecast level)
- Point: MAE/RMSE/MASE vs naive; OOS R² `1 − Σ(y−ŷ)²/Σ(y−ȳ_train)²`.
- Direction: hit rate with a binomial CI; log loss; balanced accuracy.
- Distribution: pinball loss per quantile, interval coverage and width, CRPS.
- Comparison: Diebold–Mariano (`paper-diebold-mariano-1995`) vs the best baseline.
- **Economic value:** a forecast matters only through a decision rule — evaluate the trading rule after costs.

## Communicating forecasts (product rules)
- Show ranges, not single numbers; label "model estimate, not a promise".
- Show model track record (calibration, hit rate on recent n) next to the forecast.
- Never say a model "predicts" a price target; Retcom targets come from rule-based levels with R:R.

## Failure modes
Forecasting levels; evaluating on in-sample fits; reporting accuracy on imbalanced up/down labels; confusing a
smoothed curve with a forecast; ignoring regime change (forecast skill decays); presenting point forecasts without
intervals.

## References
`book-fpp3` (forecast evaluation), `paper-diebold-mariano-1995`, `arxiv-2107.07511` (conformal), `book-afml`
(triple-barrier), `arxiv-2205.13504`, `paper-gu-kelly-xiu-2020`.

## Related
[Volatility forecasting](volatility-forecasting.md) · [Ranking & factors](cross-sectional-ranking-and-factor-models.md) · [Signals & ensembles](signal-generation-and-ensembles.md) ·
[Deep forecasting](../deep-learning/deep-time-series-forecasting.md) · [Calibration](../governance/explainability-calibration-uncertainty.md) · [ML for markets](../../25-ai-ml/ml-for-markets.md)
