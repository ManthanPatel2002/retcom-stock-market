---
id: ai.quant-finance.cross-sectional-ranking-and-factor-models
title: Cross-sectional Stock Ranking, Factor Investing and Factor Risk Models (ML engineering view)
domain: quantitative-finance
subdomain: quant-finance
topics: [cross-sectional-ranking, factor-investing, factor-models, alpha-factors, information-coefficient, learning-to-rank, quantile-portfolios, turnover, risk-models]
markets: [IN, global]
asset_classes: [equity]
tech_stack: [polars, numpy, lightgbm, statsmodels]
doc_type: how-to
sources: [paper-fama-french-1993, paper-jegadeesh-titman-1993, paper-gu-kelly-xiu-2020, paper-harvey-liu-zhu-2016, book-afml, lib-lightgbm]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [fundamental-trader, fundtech-trader, coding-agents, performance-reviewer]
related: [../machine-learning/tree-ensembles-and-boosting.md, ../machine-learning/feature-engineering-and-selection.md, portfolio-optimization-and-risk-models.md, ../../17-quant/factor-investing-india.md, ../../20-recommendation-playbooks/long-term-investing-playbook.md, ../../03-fundamental-analysis/screening-checklist.md]
tags: [rank-ic, ic-ir, decile-spread, lambdarank, ndcg, neutralisation, sector-neutral, survivorship, capacity]
---

# Cross-sectional Ranking and Factor Models

## Summary
Instead of asking "will this stock go up?", **cross-sectional ranking** asks "which stocks will do better than the
others over the next N weeks?". This cancels the market's direction (hard to forecast) and focuses on relative
characteristics (momentum, quality, value, low volatility — `../../17-quant/factor-investing-india.md`). It is the most
promising ML framing for Retcom's **long-term and swing candidate lists** **[Opinion — supported by
`paper-gu-kelly-xiu-2020` on US data; Indian evidence must come from our own tests]**.

## Core concepts
- **Factor (characteristic):** a stock-level variable at date t (12-1 momentum `paper-jegadeesh-titman-1993`, ROE,
  earnings yield, size, beta). **Factor return:** return of a long-short portfolio sorted on it (Fama–French style,
  `paper-fama-french-1993`).
- **Information coefficient (IC):** Spearman correlation between the score at t and forward returns over (t, t+h],
  computed per date. Report mean IC, std, **IC-IR** = mean/std, t-stat, % dates positive.
- **Quantile portfolios:** sort into quintiles/deciles each rebalance; look for monotonic returns and top–bottom spread.
- **Neutralisation:** remove sector and size/beta exposure from scores (regress scores on sector dummies + log mcap,
  take residuals) so the ranker picks stocks, not sectors.
- **Factor risk model:** `r_i = Σ_k b_ik f_k + u_i`; covariance `Σ = B F Bᵀ + D` — stable risk estimates for portfolios
  (see `portfolio-optimization-and-risk-models.md`).

## Pipeline (point-in-time)
1. **Universe per date:** liquid stocks (e.g. top 500 by 3-month median traded value), excluding surveillance-stage
   stocks (ASM/GSM — `../../02-official-sources/circuit-limits-and-surveillance.md`); **membership as of date t**
   (survivorship gap noted in `docs/agents/ARCHITECTURE.md` §7).
2. **Features at t** (rank-normalised per date): momentum family, volatility, liquidity, quality/growth/valuation from
   filings with `filed_on ≤ t`, flows, analyst-free data only.
3. **Target:** forward h-day return (h = 20–60 for swing/long-term), vol-scaled, converted to per-date rank or grade
   (0–4) for learning-to-rank.
4. **Model ladder:** (a) single factors and an equal-weight composite of z-scores (the classic, strong baseline);
   (b) ridge on characteristics; (c) GBDT ranker (`lambdarank`) — `../machine-learning/tree-ensembles-and-boosting.md`.
5. **Validation:** purged walk-forward by date blocks; embargo ≥ h.
6. **Portfolio translation:** top-k with sector caps and liquidity limits; include costs and turnover.

## Python: per-date rank IC with polars
```python
import polars as pl


def rank_ic_by_date(df: pl.DataFrame, score: str = "score", fwd: str = "fwd_ret") -> pl.DataFrame:
    """df: session_date, symbol, score, fwd_ret (forward return over the evaluation horizon). One IC per date."""
    return (
        df.drop_nulls([score, fwd])
        .with_columns(
            pl.col(score).rank().over("session_date").alias("_rs"),
            pl.col(fwd).rank().over("session_date").alias("_rf"),
        )
        .group_by("session_date")
        .agg(pl.corr("_rs", "_rf").alias("ic"), pl.len().alias("n"))
        .filter(pl.col("n") >= 30)
        .sort("session_date")
    )
```
Summary: `ic.mean()`, `ic.std()`, IC-IR, t-stat with HAC if horizons overlap (h-day forward returns sampled daily overlap).

## Evaluation (beyond IC)
Top-k vs universe excess return after costs, turnover per rebalance, hit rate of top-k, max drawdown of the long-only
top-k vs Nifty 500, performance by size bucket and by year/regime, capacity (position size vs median traded value),
factor exposures of the model portfolio (is it just momentum?), and stability of top-k membership.

## Failure modes
Survivorship-biased universe (inflates results); fundamentals before filing; target leakage via overlapping horizons;
small-cap illiquidity (returns not achievable); ignoring sector concentration (model loads on one sector's rally);
multiple-testing across hundreds of factor variants (`paper-harvey-liu-zhu-2016` — require t > 3); costs and impact
ignored; factor crowding/decay over time.

## Integration in Retcom
- Output = ranked candidates with score, percentile and top SHAP reasons → `fundamental-trader` / `fundtech-trader`
  shortlist (they still apply their scorecards and the scanner sets entry/stop levels).
- Store per-date scores with model version for later attribution by the `performance-reviewer`.
- Runs as a weekly/EOD batch job, never intraday.

## References
`paper-fama-french-1993`, `paper-jegadeesh-titman-1993`, `paper-gu-kelly-xiu-2020`, `paper-harvey-liu-zhu-2016`, `book-afml`, LightGBM ranking docs.

## Related
[Tree ensembles](../machine-learning/tree-ensembles-and-boosting.md) · [Features](../machine-learning/feature-engineering-and-selection.md) · [Portfolio & risk](portfolio-optimization-and-risk-models.md) ·
[Factor investing India](../../17-quant/factor-investing-india.md) · [Long-term playbook](../../20-recommendation-playbooks/long-term-investing-playbook.md) · [Screening](../../03-fundamental-analysis/screening-checklist.md)
