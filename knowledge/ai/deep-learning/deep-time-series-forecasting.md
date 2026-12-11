---
id: ai.deep-learning.deep-time-series-forecasting
title: Deep Time-Series Forecasting — TFT, N-BEATS, N-HiTS, DeepAR, PatchTST and Foundation Forecasters
domain: artificial-intelligence
subdomain: deep-learning
topics: [temporal-fusion-transformer, n-beats, n-hits, deepar, patchtst, dlinear, time-series-foundation-models, probabilistic-forecasting, multi-horizon]
markets: [global, IN]
asset_classes: [equity, index, multi]
tech_stack: [pytorch, pytorch-forecasting, neuralforecast]
doc_type: comparison
sources: [arxiv-1912.09363, arxiv-1905.10437, arxiv-2201.12886, arxiv-1704.04110, arxiv-2211.14730, arxiv-2205.13504, arxiv-2403.07815, arxiv-2310.10688, lib-pytorch-forecasting, lib-neuralforecast, book-fpp3]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents]
related: [sequence-models-and-transformers.md, ../quant-finance/forecasting-targets-horizons-uncertainty.md, ../quant-finance/volatility-forecasting.md, ../time-series/arima-family.md]
tags: [tft, nbeats, nhits, deepar, patchtst, chronos, timesfm, quantile-loss, global-model, covariates]
---

# Deep Time-Series Forecasting Architectures

## Summary
These architectures were built and benchmarked mostly on **demand, energy, traffic and weather** data — series with
strong seasonality and high signal-to-noise. Financial returns have little seasonality and a very low signal-to-noise
ratio, so published accuracy gains **do not transfer automatically**. In Retcom they are **experimental**; realistic
targets are **volatility, volume and liquidity** forecasts (more predictable) rather than returns. Any use must beat
HAR/GARCH (volatility) or naive/linear baselines (returns) out of sample.

## Architecture comparison
| Model | Paper (peer review) | Idea | Inputs | Output | Notes for finance |
|---|---|---|---|---|---|
| **TFT** Temporal Fusion Transformer | `arxiv-1912.09363` (IJF 2021) | LSTM encoder–decoder + variable-selection networks + interpretable multi-head attention | Static covariates, known-future (calendar, expiry), observed past | Multi-horizon quantiles | Handles known-future events (results dates, expiries); heavy, many hyper-parameters. |
| **N-BEATS** | `arxiv-1905.10437` (ICLR 2020) | Stacks of MLP blocks with backcast/forecast residual decomposition (trend/seasonality basis option) | Univariate history | Point forecast | No covariates in the original; strong on M4; good as an "is deep worth it?" check. |
| **N-HiTS** | `arxiv-2201.12886` (AAAI 2023) | N-BEATS + multi-rate pooling + hierarchical interpolation | History (+ covariates in implementations) | Point/quantiles | Efficient long horizons. |
| **DeepAR** | `arxiv-1704.04110` (IJF 2020) | Autoregressive RNN fitting a likelihood (Gaussian, Student-t, negative binomial) across many related series | History + covariates | Full predictive distribution (sampling) | Global model across stocks; Student-t likelihood suits fat tails. |
| **PatchTST** | `arxiv-2211.14730` (ICLR 2023) | Transformer over patches of the series, channel-independent | History | Point | Strong long-horizon benchmarks; still must beat DLinear. |
| **DLinear** (baseline) | `arxiv-2205.13504` (AAAI 2023) | Trend/remainder decomposition + linear layers | History | Point | **Mandatory baseline** for any deep forecaster. |
| **Foundation forecasters** (Chronos, TimesFM) | `arxiv-2403.07815` (TMLR 2024), `arxiv-2310.10688` (ICML 2024) | Pretrained on large corpora of series; zero-shot | History | Quantiles / point | Zero-shot convenience; pretraining corpora are mostly non-financial; check licence of weights **[Uncertain]**. |

## Libraries (versions checked 2026-12-12; optional, not installed)
- **PyTorch Forecasting** 1.8.0 (`lib-pytorch-forecasting`): TFT, N-BEATS, N-HiTS, DeepAR with a `TimeSeriesDataSet`
  abstraction (Lightning-based).
- **NeuralForecast** 3.4.0 (`lib-neuralforecast`, Nixtla): NBEATS, NHITS, TFT, PatchTST, DeepAR and many more with a
  uniform `fit/predict` and built-in cross-validation over time windows.
Check each library's current API before use — both have changed APIs across major versions.

## How to set up a fair experiment
1. **Target:** e.g. next-5-day realised volatility (log), or next-day volume; for returns, vol-scaled forward return.
2. **Baselines:** naive (last value / historical mean), seasonal naive (intraday volume profile), HAR-RV (vol),
   ARIMA/ETS, DLinear, LightGBM on lag features.
3. **Splits:** rolling-origin evaluation (many forecast origins), purged; same origins for every model.
4. **Covariates:** only those known at forecast time (calendar, scheduled events) as "known future"; everything else
   past-observed.
5. **Metrics:** MASE/sMAPE (scale-free), QLIKE/MSE on log-variance (volatility), pinball loss and coverage for
   quantiles, Diebold–Mariano tests vs the best baseline; for trading use, the after-cost strategy metrics.
6. **Compute budget** and number of configurations tried — report both.

## Python sketch (NeuralForecast cross-validation, illustrative API — verify against current docs)
```python
# pip install neuralforecast  (optional research dependency)
from neuralforecast import NeuralForecast
from neuralforecast.models import NHITS, DLinear


def compare(df_long, horizon: int = 5):
    """df_long columns: unique_id (symbol), ds (date), y (target, e.g. log realised vol). No future rows."""
    nf = NeuralForecast(
        models=[
            NHITS(h=horizon, input_size=60, max_steps=500),
            DLinear(h=horizon, input_size=60, max_steps=500),
        ],
        freq="B",
    )
    return nf.cross_validation(df=df_long, n_windows=20, step_size=horizon)  # rolling origins
```
Note `freq="B"` (business days) ignores NSE holidays; build an explicit session index or use integer time steps.

## Failure modes
Benchmarks chosen to make the deep model win; evaluating on a single origin; using scaled targets with full-series
statistics; ignoring that predictions of returns near zero minimise MSE but carry no tradable information; reading TFT
attention as causal explanation; GPU non-determinism; forgetting holidays/half-sessions in the calendar.

## When to choose
Choose these only after the baselines are in place and when you have many related series and enough history (or
need multi-horizon probabilistic outputs with known-future covariates, where TFT/DeepAR are natural).
Otherwise prefer HAR/GARCH for volatility and GBDT for cross-sectional prediction.

## References
Papers above; `book-fpp3` for forecasting evaluation principles; library docs.

## Related
[Sequence models](sequence-models-and-transformers.md) · [Forecasting targets & uncertainty](../quant-finance/forecasting-targets-horizons-uncertainty.md) ·
[Volatility forecasting](../quant-finance/volatility-forecasting.md) · [ARIMA](../time-series/arima-family.md)
