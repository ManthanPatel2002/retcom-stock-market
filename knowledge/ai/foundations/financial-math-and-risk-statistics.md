---
id: ai.foundations.financial-math-and-risk-statistics
title: Financial Mathematics and Risk Statistics (engineering reference)
domain: quantitative-finance
subdomain: foundations
topics: [returns, compounding, annualisation, volatility, drawdown, var, expected-shortfall, sharpe, sortino, kelly, time-value-of-money]
markets: [IN, global]
asset_classes: [multi]
tech_stack: [numpy, polars, decimal]
doc_type: reference
sources: [book-tsay, paper-dsr-2014, lib-numpy, lib-polars]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2029-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [all]
related: [../../21-investing/return-calculations.md, ../../17-quant/statistics-for-markets.md, ../../17-quant/strategy-evaluation-metrics.md, ../../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md, ../quant-finance/portfolio-optimization-and-risk-models.md]
tags: [log-return, cagr, xirr, var, cvar, es, mdd, ulcer, kelly, decimal]
---

# Financial Mathematics and Risk Statistics (engineering reference)

## Summary
This file is the **implementation checklist** for return and risk maths used by models and backtests. The finance
definitions already live in the market knowledge base — return maths in `../../21-investing/return-calculations.md`,
distributions/VaR in `../../17-quant/statistics-for-markets.md`, strategy metrics in
`../../17-quant/strategy-evaluation-metrics.md`, drawdown and ruin in
`../../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md`. Read those for meaning; read this for the
pitfalls when coding them for ML pipelines.

## Core rules **[Fact]**
1. **Simple vs log returns.** Simple `R = P_t/P_{t−1} − 1` aggregates across assets (portfolio return = Σ w R).
   Log `r = ln(P_t/P_{t−1})` aggregates across time (Σ r). Models of a single series often use log returns; portfolio
   P&L uses simple returns. Never mix them in one sum.
2. **Adjusted prices.** Returns across splits, bonuses and dividends need adjusted prices (see
   `../../19-events/corporate-action-adjustments.md`); otherwise a 1:1 bonus looks like a −50% return and poisons
   every label and feature.
3. **Annualisation (India).** Use ~248 sessions/year for daily data (`../../17-quant/statistics-for-markets.md` §2 says
   245–250; pick one constant and keep it in config). Volatility scales with √T only for uncorrelated returns.
4. **Money is Decimal.** Research arrays may be float64; P&L, charges, position values persisted or shown are
   `decimal.Decimal` with explicit rounding (repo `CLAUDE.md`).
5. **Timestamps.** Use exchange-calendar sessions (holidays, special Muhurat sessions) in IST for alignment, store UTC.

## Risk statistics (definitions to code)
| Metric | Formula / method | Pitfall |
|---|---|---|
| Volatility | std of returns × √248 | Use the same return type and frequency as the model. |
| Max drawdown | `max_t (peak_t − V_t)/peak_t` on the equity curve | Compute on marked-to-market equity, not on closed-trade P&L only. |
| Historical VaR(α) | −quantile_{1−α} of P&L | Needs ≥ 250 obs; underestimates in regime shifts. |
| Expected shortfall (CVaR) | mean of losses beyond VaR | Preferred for tails; same data needs. |
| Parametric VaR | `z_α σ √h` (Normal) | Fat tails → understated; use Student-t or Cornish–Fisher. |
| Sharpe | mean excess / std (per period) × √248 | Non-normal returns and autocorrelation bias it; deflate for trials (`paper-dsr-2014`). |
| Sortino | mean excess / downside deviation | Define the target return explicitly. |
| Expectancy (R) | mean of R multiples per trade | Needs every trade incl. losers and costs. |
| Profit factor | gross profit / gross loss | Undefined with no losers; report n. |
| Kelly fraction | `f* = p − (1−p)/b` (b = win/loss ratio) | Estimation error → use a fraction (¼–½ Kelly) of a shrunk estimate **[Strategy]**. |

## Python implementation (vectorised, NaN-safe)
```python
import numpy as np
import numpy.typing as npt

SESSIONS_PER_YEAR = 248  # keep in config; see 17-quant/statistics-for-markets.md section 2


def max_drawdown(equity: npt.NDArray[np.float64]) -> float:
    if equity.size == 0 or np.any(equity <= 0):
        raise ValueError("equity must be non-empty and positive")
    peaks = np.maximum.accumulate(equity)
    return float(np.max((peaks - equity) / peaks))


def hist_var_es(pnl: npt.NDArray[np.float64], alpha: float = 0.99) -> tuple[float, float]:
    """Historical VaR and ES as positive loss numbers."""
    x = pnl[~np.isnan(pnl)]
    if x.size < 250:
        raise ValueError("need >= 250 observations for a 99% historical VaR")
    q = np.quantile(x, 1 - alpha)
    return float(-q), float(-x[x <= q].mean())
```

## Use in ML pipelines
- **Labels:** forward returns must be computed from adjusted prices with the **entry price you could actually get**
  (next open or VWAP after the signal), not the signal bar's close — otherwise the label leaks the close.
- **Risk-adjusted targets:** dividing the forward return by trailing volatility (`r_{t→t+h} / σ_t`) stabilises the
  target across regimes and stocks.
- **Evaluation:** always report risk metrics of the strategy that uses the model (drawdown, ES), not only model
  accuracy.

## Failure modes
Mixing simple and log returns; unadjusted prices; annualising with 252 (US) for NSE data while another module uses
248; computing drawdown on daily closes when intraday stops were hit; Sharpe computed on gross returns.

## References
`book-tsay`, `paper-dsr-2014`, plus the linked market files above.

## Related
[Return calculations](../../21-investing/return-calculations.md) · [Statistics for markets](../../17-quant/statistics-for-markets.md) ·
[Strategy metrics](../../17-quant/strategy-evaluation-metrics.md) · [Drawdown control](../../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md) ·
[Portfolio & risk models](../quant-finance/portfolio-optimization-and-risk-models.md)
