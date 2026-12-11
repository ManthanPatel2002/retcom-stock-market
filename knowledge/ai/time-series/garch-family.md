---
id: ai.time-series.garch-family
title: GARCH, EGARCH and TGARCH/GJR-GARCH Volatility Models
domain: quantitative-finance
subdomain: time-series
topics: [arch, garch, egarch, tgarch, gjr-garch, volatility-clustering, leverage-effect, conditional-variance, student-t]
markets: [IN, global]
asset_classes: [index, equity, options, currency, commodity]
tech_stack: [arch, numpy]
doc_type: how-to
sources: [paper-engle-1982, paper-bollerslev-1986, paper-nelson-1991, paper-gjr-1993, book-tsay, lib-arch]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, option-trader, risk-manager]
related: [../quant-finance/volatility-forecasting.md, arima-family.md, ../options-analytics/pricing-greeks-and-volatility-surface.md, ../../14-derivatives/implied-volatility.md, ../../17-quant/statistics-for-markets.md]
tags: [conditional-volatility, persistence, half-life, news-impact-curve, var-forecast, qlike, arch-package]
---

# GARCH, EGARCH, TGARCH/GJR-GARCH

## Summary
Volatility clusters: big moves follow big moves. **ARCH/GARCH** models make today's variance depend on yesterday's
squared shock and yesterday's variance. **EGARCH** and **GJR/TGARCH** add the **leverage effect** (falls raise
volatility more than rises), which is strong in equity indices. GARCH-family forecasts feed **position sizing, stop
widths, VaR/ES and options decisions** (realised-vs-implied comparisons). They are the baseline any ML volatility model
must beat (see `../quant-finance/volatility-forecasting.md`).

## Equations (returns `r_t = μ + ε_t`, `ε_t = σ_t z_t`, z i.i.d. Normal or Student-t)
- **ARCH(q)** (`paper-engle-1982`): `σ²_t = ω + Σ α_i ε²_{t−i}`
- **GARCH(1,1)** (`paper-bollerslev-1986`): `σ²_t = ω + α ε²_{t−1} + β σ²_{t−1}`; ω > 0, α, β ≥ 0, α + β < 1.
  Long-run variance `ω / (1 − α − β)`; persistence α + β; shock half-life `ln 0.5 / ln(α + β)`.
- **GJR-GARCH / TGARCH** (`paper-gjr-1993`): `σ²_t = ω + (α + γ·1[ε_{t−1}<0]) ε²_{t−1} + β σ²_{t−1}`; γ > 0 = leverage.
  (Zakoian's TGARCH models σ rather than σ²; the `arch` package implements both via the `power` and `o` options.)
- **EGARCH** (`paper-nelson-1991`): `ln σ²_t = ω + α(|z_{t−1}| − E|z|) + γ z_{t−1} + β ln σ²_{t−1}` — no positivity
  constraints; asymmetric via γ.
- **h-step forecast (GARCH(1,1)):** `E[σ²_{t+h}] = σ̄² + (α+β)^{h−1} (σ²_{t+1} − σ̄²)` — mean reversion to the long-run level.

## Assumptions and caveats
Parameters constant over the estimation window; standardised residuals i.i.d.; correct return mean model. Use
**Student-t** (or skew-t) innovations for fat tails. Overnight gaps and event days (results, budget, RBI policy,
election results) create jumps GARCH handles poorly → event dummies or exclude/flag.

## Financial use cases
| Use | Detail |
|---|---|
| Position sizing | Risk per trade ÷ (k × forecast σ × price) → quantity; cap with ATR-based stop (see `../../05-technical-analysis/risk-management-position-sizing.md`). |
| VaR/ES | 1-day 99% VaR = −(μ + σ_{t+1} q_{0.01}(z)); backtest with Kupiec/Christoffersen tests. |
| Options | Compare forecast realised vol to ATM IV (variance risk premium); expensive IV + falling GARCH forecast supports defined-risk premium selling **[Strategy]** (`../../14-derivatives/implied-volatility.md`). |
| Regime input | High persistence + high level → "high-vol" regime flag. |
| Stop width | Volatility-scaled stops for swing setups. |

## Python implementation (`arch` package, 9.0.0 checked 2026-12-12 — optional dependency)
```python
import numpy as np
import numpy.typing as npt
from arch import arch_model


def gjr_garch_forecast(returns_pct: npt.NDArray[np.float64], horizon: int = 5) -> dict[str, float]:
    """returns_pct: daily returns in PERCENT (arch is better conditioned on % scale), training data only."""
    if returns_pct.size < 500:
        raise ValueError("need >= 500 daily observations for a stable GARCH fit")
    am = arch_model(returns_pct, mean="Constant", vol="GARCH", p=1, o=1, q=1, dist="t")
    res = am.fit(disp="off")
    if res.convergence_flag != 0:
        raise RuntimeError("GARCH did not converge")
    f = res.forecast(horizon=horizon, reindex=False)
    var_path = f.variance.values[-1]  # % squared, steps 1..h
    p = res.params
    return {
        "sigma_1d_pct": float(np.sqrt(var_path[0])),
        "sigma_h_pct": float(np.sqrt(var_path.sum())),  # h-day vol (sum of daily variances)
        "persistence": float(p["alpha[1]"] + p["beta[1]"] + 0.5 * p["gamma[1]"]),
    }
```
Annualise with √248 (NSE sessions; keep the constant in config). Refit on a rolling/expanding window; never fit on the
evaluation period.

## Evaluation
- Loss functions robust to noisy proxies: **QLIKE** `σ̂²_real/σ̂²_f − ln(σ̂²_real/σ̂²_f) − 1` and MSE on variance, using
  realised variance from intraday data (or Parkinson/Garman–Klass range estimators) as the proxy.
- VaR backtests (hit rate vs α; independence of hits).
- Compare: EWMA (λ = 0.94, RiskMetrics), HAR-RV, GARCH, GJR, EGARCH — Diebold–Mariano on QLIKE.

## Failure modes
Fitting on prices instead of returns; tiny decimal returns causing optimiser trouble (use %); Normal innovations
(understated tails); α + β ≈ 1 (IGARCH-like, near non-stationary) treated as normal; ignoring jumps around events;
reusing a model fitted pre-2020 through the Covid shock without refit.

## Alternatives
EWMA (simple, robust), HAR-RV on realised volatility (often better at 1–22 day horizons, `paper-corsi-2009`), stochastic
volatility (state space), implied volatility itself (forward-looking), ML on realised-vol features.

## References
`paper-engle-1982`, `paper-bollerslev-1986`, `paper-nelson-1991`, `paper-gjr-1993`, `book-tsay`, `arch` docs (`lib-arch`).

## Related
[Volatility forecasting](../quant-finance/volatility-forecasting.md) · [ARIMA](arima-family.md) · [Vol surface](../options-analytics/pricing-greeks-and-volatility-surface.md) ·
[Implied volatility](../../14-derivatives/implied-volatility.md) · [Statistics for markets](../../17-quant/statistics-for-markets.md)
