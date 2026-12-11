---
id: ai.time-series.arima-family
title: AR, MA, ARIMA, SARIMA and SARIMAX Models
domain: quantitative-finance
subdomain: time-series
topics: [ar, ma, arma, arima, sarima, sarimax, stationarity, acf, pacf, box-jenkins, exogenous-variables]
markets: [global, IN]
asset_classes: [index, equity, currency, commodity, multi]
tech_stack: [statsmodels, numpy, polars]
doc_type: how-to
sources: [book-fpp3, book-tsay, lib-statsmodels, doc-statsmodels-tsa]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [var-vecm-cointegration.md, garch-family.md, state-space-kalman-bsts.md, ../foundations/regression-and-econometrics.md, ../quant-finance/forecasting-targets-horizons-uncertainty.md]
tags: [box-jenkins, differencing, aic, bic, ljung-box, seasonal, exog, intraday-volume, forecast-interval]
---

# AR, MA, ARIMA, SARIMA, SARIMAX

## Summary
ARIMA-family models describe a series by its own past values (AR), past shocks (MA), and differencing (I) to remove
trends; SARIMA adds seasonality; SARIMAX adds exogenous regressors. For **stock returns** they usually find little
predictable structure (returns are close to white noise); they are useful for **macro series, volumes, spreads,
residuals of pairs, intraday seasonal patterns** and as **baselines** that every ML forecaster must beat.

## Equations
- **AR(p):** `y_t = c + φ₁ y_{t−1} + … + φ_p y_{t−p} + ε_t`
- **MA(q):** `y_t = μ + ε_t + θ₁ ε_{t−1} + … + θ_q ε_{t−q}`
- **ARMA(p,q):** both. Stationary if the AR polynomial's roots lie outside the unit circle.
- **ARIMA(p,d,q):** ARMA on the d-times differenced series `Δ^d y_t`.
- **SARIMA(p,d,q)(P,D,Q)_s:** adds seasonal AR/MA/differencing with period s (e.g. s = 25 for 15-minute bars in a
  25-bar NSE session; s = 5 for weekday effects on daily data).
- **SARIMAX:** `y_t = βᵀx_t + u_t`, u_t follows SARIMA. `x_t` must be **known at forecast time** (calendar, scheduled
  events) or forecast separately.

## Assumptions
Weak stationarity of the (differenced) series; linear dynamics; constant parameters; homoskedastic, uncorrelated
errors. Financial data violates homoskedasticity (→ combine with GARCH on residuals) and parameter constancy (→ rolling
re-estimation).

## Box–Jenkins workflow
1. Plot; transform (log for volume; returns instead of prices).
2. Test stationarity (ADF + KPSS); difference if needed (d = 1 is enough for prices; returns need d = 0).
3. Read ACF/PACF for candidate p, q (AR → PACF cuts off; MA → ACF cuts off).
4. Fit candidates; choose by AIC/BIC **on training data**; avoid large orders.
5. Diagnose residuals: Ljung–Box (no autocorrelation), ARCH-LM (heteroskedasticity → GARCH), normality.
6. Evaluate with rolling-origin out-of-sample forecasts against naive baselines.

## Financial use cases
| Use | Model | Why |
|---|---|---|
| Intraday volume profile forecast (for VWAP slices, liquidity checks) | SARIMA on log volume with session seasonality, or seasonal naive | Strong intraday seasonality |
| Macro nowcasts (CPI, IIP) as features | ARIMA/SARIMA | Monthly seasonality |
| Pair spread mean reversion | AR(1) on the cointegrated spread → half-life `−ln 2 / ln φ` | Sets holding period and z-score bands |
| Baseline for return forecasts | AR(1) / mean / zero | Usually the honest winner |
| Results-season effect on volume | SARIMAX with event dummies | Known-future exogenous variables |

## Python implementation
```python
import numpy as np
import numpy.typing as npt
from statsmodels.tsa.arima.model import ARIMA


def rolling_arima_forecasts(
    y: npt.NDArray[np.float64], order: tuple[int, int, int], start: int, refit_every: int = 20
) -> npt.NDArray[np.float64]:
    """One-step-ahead forecasts from `start`, refitting every `refit_every` steps on data up to t only."""
    if start < 100 or start >= y.size:
        raise ValueError("need >= 100 training points and start < len(y)")
    preds = np.full(y.size, np.nan)
    res = None
    for t in range(start, y.size):
        if res is None or (t - start) % refit_every == 0:
            res = ARIMA(y[:t], order=order).fit()
        else:
            res = res.append(
                y[t - 1 : t], refit=False
            )  # update state with the newest observation, no refit
        preds[t] = res.forecast(1)[0]
    return preds


def ar1_half_life(spread: npt.NDArray[np.float64]) -> float:
    """Half-life (in bars) of mean reversion from an AR(1) fit on the spread."""
    phi = ARIMA(spread, order=(1, 0, 0)).fit().params[1]  # params: const, ar.L1, sigma2
    if not 0 < phi < 1:
        raise ValueError(f"no mean reversion (phi={phi:.3f})")
    return float(-np.log(2) / np.log(phi))
```
Check the parameter order in `res.params` / `res.param_names` for your statsmodels version (0.15.0 checked 2026-12-12).

## Evaluation
Rolling-origin RMSE/MAE/MASE vs naive and seasonal naive; Diebold–Mariano test; prediction-interval coverage (do 80%
intervals contain 80% of outcomes?); residual diagnostics per refit.

## Strengths / limitations / failure modes
- **Strengths:** few parameters, fast, interpretable, prediction intervals, well-tested implementations.
- **Limitations:** linear, constant parameters, Gaussian intervals too narrow in volatile periods.
- **Failure modes:** fitting ARIMA to price levels and "forecasting" the price (≈ random walk; any apparent skill is
  noise); choosing order with the full sample; ignoring holidays/half-days in seasonal periods; using `freq="B"`
  calendars that are not the NSE calendar; auto-ARIMA overfitting large orders.

## Alternatives
ETS (exponential smoothing) for level/trend/seasonal series; state-space/Kalman for time-varying parameters; GBDT on
lag features; GARCH for variance; deep forecasters (experimental).

## References
`book-fpp3` (ch. 9 ARIMA), `book-tsay`, statsmodels `tsa` docs (`doc-statsmodels-tsa`).

## Related
[VAR/VECM/cointegration](var-vecm-cointegration.md) · [GARCH](garch-family.md) · [State space](state-space-kalman-bsts.md) ·
[Regression](../foundations/regression-and-econometrics.md) · [Forecasting targets](../quant-finance/forecasting-targets-horizons-uncertainty.md)
