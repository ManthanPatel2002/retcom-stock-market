---
id: ai.quant-finance.signal-generation-and-ensembles
title: Quantitative Signal Generation — Momentum, Mean Reversion, Statistical Arbitrage, Meta-labelling and Model/Signal Ensembles
domain: quantitative-finance
subdomain: quant-finance
topics: [signal-generation, momentum, mean-reversion, statistical-arbitrage, meta-labelling, model-ensembles, signal-combination, decay, capacity]
markets: [IN, global]
asset_classes: [equity, index, futures, options]
tech_stack: [polars, numpy, scikit-learn, lightgbm]
doc_type: how-to
sources: [paper-jegadeesh-titman-1993, paper-gatev-2006, book-afml, paper-dsr-2014, paper-pbo-2017]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [financial-advisor, technical-trader, fundtech-trader, news-trader, coding-agents]
related: [forecasting-targets-horizons-uncertainty.md, cross-sectional-ranking-and-factor-models.md, ../time-series/var-vecm-cointegration.md, ../architecture/agent-integration.md, ../../17-quant/mean-reversion-and-pairs.md, ../../05-technical-analysis/trading-setups.md]
tags: [signal, alpha, momentum, reversal, stat-arb, residual, meta-label, stacking, consensus, correlation-discount, decay]
---

# Quantitative Signal Generation and Ensembles

## Summary
A **signal** is a rule or model output at time t that maps to an action (enter/exit/size) with known risk. Retcom's
signals come from **rule-based strategies** (scanner templates per agent) and, in future, **ML filters and rankers**.
Classic families are **momentum**, **mean reversion** and **statistical arbitrage**; ML adds **meta-labelling** (decide
which rule signals to take) and **ensembles** (combine signals). Ensembling only helps when members are accurate *and*
diverse; the consensus engine already encodes this with a correlation discount.

## Signal families (engineering checklist)
| Family | Typical rule | Horizon | Data | Key risks | Existing knowledge |
|---|---|---|---|---|---|
| Time-series momentum / trend | Price above rising MA; breakout of N-day high with volume | Swing–positional | Daily OHLCV | Whipsaws in ranges; gap risk | `../../05-technical-analysis/trading-setups.md` |
| Cross-sectional momentum | Top decile by 12-1 return (`paper-jegadeesh-titman-1993`) | 1–6 months | Daily closes, PIT universe | Momentum crashes at sharp reversals | `../../17-quant/factor-investing-india.md` |
| Short-term mean reversion | RSI(2) oversold in an uptrend; z-score of close vs VWAP intraday | 1–5 days / intraday | OHLCV, VWAP | Catching falling knives on news; costs | `../../17-quant/mean-reversion-and-pairs.md` |
| Pairs / stat-arb | Cointegrated spread z > 2 → short rich, long cheap (`paper-gatev-2006`) | Days–weeks | Adjusted prices; F&O for shorts | Breakdown of relation; short constraints | `../time-series/var-vecm-cointegration.md` |
| Residual (PCA/factor) reversion | Fade stock's residual after removing market/sector factors | Days | Return panel | Model risk; crowding | `../machine-learning/unsupervised-learning-and-anomaly-detection.md` |
| Event-driven | Post-results drift; news-driven gap continuation/fade | Intraday–weeks | Filings, news with timestamps | Look-ahead on timestamps; priced-in | `../nlp/news-relevance-credibility-and-event-signals.md` |
| Volatility | Sell premium when IV ≫ forecast RV, defined risk | Days to expiry | Option chain, RV | Tail events; liquidity | `volatility-forecasting.md` |

## Signal quality metrics
Hit rate, expectancy (R), profit factor, average holding time, **decay** (IC or expectancy vs delay of entry by 0,1,2 bars —
a signal that dies with a 1-bar delay is mostly execution-sensitive), **turnover and capacity**, correlation with
other signals and with the market, behaviour by regime, and stability by year.

## Meta-labelling (recommended ML entry point) **[Strategy]**
1. The primary rule (scanner) emits candidate trades with entry/stop/target (unchanged).
2. Label each historical candidate by its outcome (triple-barrier with the actual stop/target/time exit, after costs).
3. Train a classifier on features available at the signal time (regime, volatility, RS, volume, news state, sector
   breadth, time of day).
4. Use P(success) to **filter** (take only if P > threshold chosen on validation) and/or **size** (scale risk with
   calibrated probability, within risk limits).
Benefits: the model never invents levels (Retcom rule "agents never invent levels"), the base rate is higher than for
raw direction prediction, and the effect is directly measurable in expectancy (`book-afml`).

## Ensembles
| Method | How | When |
|---|---|---|
| Equal-weight average of standardised signals | z-score each signal per date, average | Default; robust when estimates are noisy. |
| Inverse-variance / IC-weighted | weight ∝ IC / var | Enough history to estimate ICs stably. |
| Stacking | meta-model on out-of-fold predictions | Many base models, lots of data. |
| Rule-based consensus (Retcom) | weighted votes, correlation discount × 0.8 for correlated agents, thresholds, veto rules (`agents/consensus.py`) | Few heterogeneous agents, explainability required. |
| Seed/bootstrap ensembles | same model, different seeds/samples | Reduce variance of NN/GBDT. |

**[Fact]** For K signals each with variance σ² and average pairwise correlation ρ, the variance of their average is
σ²(ρ + (1−ρ)/K) → correlation limits diversification. Technical and F+T agents share momentum features, hence the
discount.

## Python: combine standardised signals with a correlation-aware weight
```python
import numpy as np
import numpy.typing as npt


def combine_signals(
    S: npt.NDArray[np.float64], weights: npt.NDArray[np.float64]
) -> npt.NDArray[np.float64]:
    """S: n_assets x k signals (already z-scored per date, NaN = no view). Weighted mean over available signals."""
    if S.ndim != 2 or weights.shape != (S.shape[1],) or np.any(weights < 0):
        raise ValueError("bad shapes or negative weights")
    mask = ~np.isnan(S)
    num = np.nansum(S * weights, axis=1)
    den = (mask * weights).sum(axis=1)
    return np.where(den > 0, num / np.where(den > 0, den, 1.0), np.nan)
```

## Failure modes
Signal mining without trial counting (deflate: `paper-dsr-2014`, `paper-pbo-2017`); ensembles of near-identical
signals presented as "confirmation"; stacking trained on in-sample predictions; ignoring execution delay; adding an
ML layer that silently changes rule levels; momentum signals that are all the same bet in a crash.

## Integration in Retcom
Signals live as versioned strategies in the REGISTRY (`strategies/`, `agents/registry.py`) and follow the strategy
lifecycle (hypothesis → rules → backtest → gates → paper → user approval). ML filters are new strategy **versions**
(e.g. `tech_breakout v3 = v2 + meta-label filter`), so they can be rolled back.

## References
`paper-jegadeesh-titman-1993`, `paper-gatev-2006`, `book-afml` (meta-labelling, bet sizing), `paper-dsr-2014`, `paper-pbo-2017`.

## Related
[Forecast targets](forecasting-targets-horizons-uncertainty.md) · [Ranking](cross-sectional-ranking-and-factor-models.md) · [Cointegration](../time-series/var-vecm-cointegration.md) ·
[Agent integration](../architecture/agent-integration.md) · [Mean reversion & pairs](../../17-quant/mean-reversion-and-pairs.md) · [Trading setups](../../05-technical-analysis/trading-setups.md)
