---
id: ai.machine-learning.feature-engineering-and-selection
title: Feature Engineering, Feature Selection and Dimensionality Reduction for Market Models
domain: artificial-intelligence
subdomain: machine-learning
topics: [feature-engineering, feature-selection, dimensionality-reduction, point-in-time, normalization, fractional-differencing, cross-sectional-rank, mdi, mda, shap]
markets: [IN, global]
asset_classes: [equity, index, options]
tech_stack: [polars, numpy, scikit-learn, shap, lightgbm]
doc_type: how-to
sources: [book-afml, book-esl, arxiv-1705.07874, lib-scikit-learn, lib-shap, lib-polars, paper-gu-kelly-xiu-2020]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, technical-trader, fundamental-trader, fundtech-trader]
related: [validation-and-leakage.md, unsupervised-learning-and-anomaly-detection.md, ../../25-ai-ml/ml-for-markets.md, ../../20-recommendation-playbooks/data-inputs-catalogue.md, ../../23-financial-data/data-engineering.md]
tags: [features, pit, as_of, zscore, rank-transform, winsorize, permutation-importance, collinearity, polars]
---

# Feature Engineering, Selection and Dimensionality Reduction

## Summary
In financial ML, **features matter more than the algorithm**. A good feature is (1) **point-in-time** — knowable at
decision time, (2) **stationary-ish** — comparable across years and stocks, (3) **economically motivated**, and
(4) **robust** — not tuned to one period. Feature selection removes noise features that cause overfitting;
dimensionality reduction (PCA) compresses correlated features. The feature families and data inputs are listed in
`../../25-ai-ml/ml-for-markets.md` §2 and `../../20-recommendation-playbooks/data-inputs-catalogue.md`.

## Feature families (with point-in-time rule)
| Family | Examples | Point-in-time rule |
|---|---|---|
| Price/return | 1/5/20/60/120/250-day returns, distance from 52-week high, gap % | Use bars closed before the decision; skip the last month for 12-1 momentum. |
| Volatility | ATR/close, realised vol (close-to-close, Parkinson, Garman–Klass), vol of vol | Trailing windows only. |
| Volume/liquidity | Relative volume, delivery %, turnover, Amihud illiquidity | Delivery data is published after the close — usable next session only. |
| Technical | RSI, MACD histogram, ADX, Bollinger %b, MA slopes | Compute from the same adjusted series as labels. |
| Relative strength | Return vs Nifty / sector index, sector rank | Index constituents as of date t (survivorship!). |
| Fundamental | ROE, ROCE, debt/equity, earnings growth, accruals, F-score, valuation ratios | Use **filing date** (`filed_on`), never period end; restatements → keep the first-published value. |
| Flows | FII/DII net, delivery, bulk/block deals, promoter pledge changes, F&O OI change | Published after close or with lag; record the publish timestamp. |
| Options | ATM IV, IV rank/percentile, put–call ratio, skew, OI concentration | Snapshot time must precede the decision time. |
| News/NLP | Sentiment score, event type, novelty, source tier | Use the article **first-seen timestamp** in our pipeline, not the article's claimed time. |
| Calendar | Day of week, days to expiry, results season, holidays | Known in advance — safe. |
| Macro/global | GIFT Nifty, US close, USD/INR, crude, India VIX | Respect time zones (US close is before the Indian open). |

## Transformations
- **Cross-sectional normalisation per date:** rank → uniform [0,1] or z-score within the date (and optionally within
  sector). Removes market-wide level shifts; standard for ranking models (`paper-gu-kelly-xiu-2020` uses rank-normalised characteristics).
- **Time-series normalisation:** rolling z-score with a trailing window only.
- **Winsorise** at the 1st/99th percentile per date (outliers from data errors and corporate actions).
- **Volatility scaling:** divide returns by trailing vol.
- **Fractional differencing** (`book-afml`): makes a price series stationary while keeping more memory than first
  differences; useful for level-like features. Choose the smallest d that passes ADF.
- **Interactions:** tree models find them; for linear models add a few economically motivated ones only.
- **Missing values:** keep a "missing" indicator; never forward-fill fundamentals past the next filing date; never
  back-fill.

## Python (polars, leakage-safe)
```python
import polars as pl


def momentum_features(bars: pl.DataFrame) -> pl.DataFrame:
    """bars: symbol, session_date, adj_close (sorted). Features use data up to and including the session close,
    so they are valid for decisions taken after that close (next session)."""
    return (
        bars.sort(["symbol", "session_date"])
        .with_columns(
            ret_20=pl.col("adj_close").pct_change(20).over("symbol"),
            ret_12_1=(pl.col("adj_close").shift(21) / pl.col("adj_close").shift(250) - 1).over(
                "symbol"
            ),
            vol_20=pl.col("adj_close").pct_change().rolling_std(20).over("symbol"),
        )
        .with_columns(  # cross-sectional rank per date, in [0, 1]
            pl.col(c)
            .rank("average")
            .over("session_date")
            .truediv(pl.len().over("session_date"))
            .alias(f"{c}_xr")
            for c in ["ret_20", "ret_12_1", "vol_20"]
        )
    )
```
**Leakage test (mandatory):** compute features on the full history and on the history truncated at date t; the rows
≤ t must be identical. Write it as a pytest.

## Feature selection
| Method | How | Notes |
|---|---|---|
| Domain filter | Keep features with an economic story | First and cheapest. |
| Correlation/VIF filter | Drop one of pairs with \|ρ\| > 0.9 | Reduces substitution effects. |
| L1 (lasso) / elastic net | Coefficients shrink to 0 | Fit inside folds. |
| MDI (impurity importance) | Tree split gains | Biased toward high-cardinality/continuous features; in-sample. |
| **MDA / permutation importance** | Drop in OOS score when a feature is shuffled | Use on validation folds; correlated features share importance → permute clusters of features (`book-afml`). |
| **SHAP** | Shapley-value attributions (`arxiv-1705.07874`) | Good for explanation; for selection, use on OOS data. |
| Mutual information | Non-linear dependence | Inside folds only. |
| Recursive elimination | Fit, drop weakest, repeat | Expensive; easy to overfit the validation set. |

**[Fact]** Any selection done on the full sample before cross-validation leaks information and inflates OOS
results. The whole pipeline (scaling → selection → model) must be fitted per fold (`sklearn.pipeline.Pipeline`).

## Dimensionality reduction
PCA on standardised, correlated features (e.g. 15 momentum windows → 3 components); fit PCA inside each fold.
Autoencoders are the non-linear alternative (`../deep-learning/representation-learning-autoencoders-gnn.md`) — rarely
worth it for tabular market features **[Opinion]**.

## Evaluation
Feature-level: single-feature rank IC per date (mean, t-stat, % positive dates), decay of IC with horizon, stability
by year and regime. Model-level: OOS gain from adding the feature family (ablation).

## Failure modes
Look-ahead through `filed_on`; survivorship (features computed only for stocks alive today); normalising with
full-sample mean/std; target leakage via features derived from the label window; hundreds of features on a few
thousand samples; features that only work in one regime.

## Integration in Retcom
Feature code is a pure module reused by research, backtest and live scoring (one implementation, no train/serve skew).
Inputs come from the `hist` store and advisor CLIs with `snapshot_id`; persist feature tables as Parquet partitioned by
date with the code version (see `../mlops/data-pipelines-tracking-and-registry.md`).

## References
`book-afml` (fractional differencing, MDA, clustered importance), `book-esl`, `arxiv-1705.07874` (SHAP),
`paper-gu-kelly-xiu-2020`, scikit-learn and polars docs.

## Related
[Validation & leakage](validation-and-leakage.md) · [PCA/unsupervised](unsupervised-learning-and-anomaly-detection.md) ·
[ML for markets](../../25-ai-ml/ml-for-markets.md) · [Data inputs](../../20-recommendation-playbooks/data-inputs-catalogue.md) · [Data engineering](../../23-financial-data/data-engineering.md)
