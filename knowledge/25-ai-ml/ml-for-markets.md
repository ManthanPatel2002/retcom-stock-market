# Machine Learning for Markets — Tasks, Models, Features, Leakage-safe Validation, Evaluation, Drift

## Summary
Machine learning (ML) can help with **ranking stocks**, **classifying regimes**, **forecasting
volatility**, **detecting anomalies**, **extracting data from filings** and **scoring news
sentiment**. It is weak at predicting short-term price direction: market data is noisy,
non-stationary and has few independent samples, so models **overfit** easily. The rules that
matter most are **point-in-time features**, **leakage-safe validation** (walk-forward, purged and
embargoed cross-validation), **evaluation in money terms after costs** (not only accuracy), and
**monitoring for drift**. Tree ensembles (gradient boosting) on well-built tabular features are the
usual strong baseline; deep sequence models (LSTM, Transformers) need far more data and rarely beat
simple models on daily Indian equity data **[Opinion — common practitioner finding; test it]**.
**[Fact]** A model's output is a forecast with uncertainty — never a market quote and never a
guaranteed signal.

## Detailed explanation

### 1. Matching tasks to methods
| Task | Type | Typical model | Output used for |
|---|---|---|---|
| Cross-sectional stock ranking (next 1–3 months) | Regression / ranking | Gradient boosting (XGBoost, LightGBM, CatBoost), random forest, linear factor model | Long-term / swing candidate list |
| Direction of next N days | Classification | Logistic regression, gradient boosting | Confidence input only |
| Volatility forecast | Regression | GARCH, HAR-RV, gradient boosting | Position sizing, option strategy choice |
| Market regime | Unsupervised / classification | Hidden Markov Model (HMM), clustering (k-means) on returns/vol/breadth | Regime classifier ([framework](../20-recommendation-playbooks/recommendation-framework.md) §2) |
| Anomaly / fraud flags | Unsupervised | Isolation forest, z-score rules | Red-flag alerts ([earnings quality](../03-fundamental-analysis/earnings-quality-red-flags.md)) |
| Sector/peer grouping | Clustering | Hierarchical clustering on return correlations or text | Peer sets for relative valuation |
| News/filing sentiment and event extraction | NLP | Fine-tuned transformer or LLM with schema output | [News scoring](../news/news-impact-playbook.md) §7 |
| Financial statement extraction | Document AI | LLM + table extraction, validated by accounting identities | Fundamental data store |
| Execution / sizing policy | Reinforcement learning | RL | Research only; very hard to validate **[Opinion]** |

### 2. Features (all point-in-time)
- Price/volume: returns over several windows, volatility (ATR, realised), RSI, distance from moving
  averages, relative strength vs Nifty and sector, delivery %, relative volume.
- Fundamental: growth, margins, ROCE, accruals, leverage, valuation ratios vs history — **as of filing date**.
- Derivatives: IV, IV percentile, PCR, OI change, basis.
- Macro/regime: VIX, breadth, 10Y yield change, USD-INR, FPI flows.
- Events: days to results, recent corporate action, news score.
**Feature engineering rules**: rank or z-score cross-sectionally each date; winsorise; no feature
computed with future data; record the feature version.

### 3. Labels
- Forward returns over a horizon, **net of costs**, often **excess vs benchmark/sector**.
- **Triple-barrier** labels: +1 if profit target hit first, −1 if stop hit first, 0 if time runs out —
  matches how trades are managed.
- Overlapping labels (20-day returns each day) make samples dependent → effective sample size is much smaller.

### 4. Validation (leakage-safe)
- **Walk-forward**: train on past, test on the next block, roll forward ([robustness](../17-quant/robustness-testing.md) §1).
- **Purged and embargoed k-fold**: drop training samples whose label window overlaps the test fold, plus a gap after it.
- Hyperparameter tuning **inside** the training folds only; one final untouched hold-out period.
- Compare with simple baselines (momentum rank, equal weight, buy-and-hold). If ML does not beat them after costs, do not ship it.

### 5. Evaluation metrics
```
classification: precision = TP/(TP+FP) ; recall = TP/(TP+FN) ; F1 = 2PR/(P+R) ; ROC-AUC ; log-loss
calibration: in each predicted-probability bucket, observed frequency ≈ predicted (reliability curve, Brier score)
regression: MAE = mean|y − ŷ| ; RMSE = sqrt(mean (y − ŷ)²) ; directional accuracy = mean(sign(y) == sign(ŷ))
ranking: information coefficient IC = SpearmanCorr(predicted_rank, realised_return) per date ; ICIR = mean(IC)/std(IC)
financial: backtest of a rule using the predictions → CAGR, Sharpe, max drawdown, turnover, after costs
```
**[Opinion]** In cross-sectional equity models a mean IC of 0.02–0.05 with a stable sign is already
useful; accuracy near 50–55 % can be profitable or useless depending on payoff size and costs.

### 6. Explainability, confidence and drift
- **SHAP values / feature importance** to explain each prediction ("why this stock") — required for
  user-facing reasons and for compliance review.
- **Confidence**: calibrated probability or prediction interval; show it, and suppress output when
  inputs are **out of distribution** (feature values outside the training range).
- **Drift monitoring**: feature drift (population stability index), prediction drift, and live
  performance vs backtest; retrain on a schedule and on alerts; keep model versions.
```
PSI = Σ_bins (actual_% − expected_%) × ln(actual_% / expected_%)   # > 0.25 = major shift  [Opinion]
```

## Formulas / examples (INR)
Example (illustrative): a classifier flags 200 swing setups; 90 of them hit target before stop
(precision 45 %). With target = 2R and stop = 1R, expectancy = 0.45 × 2 − 0.55 × 1 = **+0.35R** per
trade before costs — useful even though "accuracy" is below 50 %. If costs are 0.15R per trade,
net = +0.20R.

## How to use it in trading/investing
- Use ML as **one input** to the confidence score and ranking, not as the only decision maker.
- Every model card stores: data period, features, label, validation method, metrics after costs,
  known failure regimes, owner, version.

## Common mistakes
- Random train/test split on time series (leakage).
- Tuning on the test set; reporting the best of many runs.
- Using features that are revised later (fundamentals, macro) without vintages.
- Treating LSTM/Transformer complexity as an edge by itself.

## Sources
- López de Prado, M. *Advances in Financial Machine Learning* (2018) — triple-barrier labels, purged CV, feature importance.
- Gu, S., Kelly, B., Xiu, D. (2020), "Empirical Asset Pricing via Machine Learning", *Review of Financial Studies* 33(5).
- Lundberg, S. & Lee, S.-I. (2017), "A Unified Approach to Interpreting Model Predictions" (SHAP), NeurIPS.
- Hamilton, J. (1989), "A New Approach to the Economic Analysis of Nonstationary Time Series…" — regime switching (HMM), *Econometrica* 57(2).
- Corsi, F. (2009), "A Simple Approximate Long-Memory Model of Realized Volatility" (HAR-RV), *J. Financial Econometrics* 7(2).
- Ke, G. et al. (2017), "LightGBM", NeurIPS; Chen, T. & Guestrin, C. (2016), "XGBoost", KDD.
