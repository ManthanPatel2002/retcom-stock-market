# Statistics for Markets — Returns, Volatility, Distributions, Correlation, Beta, Significance

## Summary
Every number the engine shows (expected return, volatility, beta, "this setup wins 58% of
the time") is a **statistical estimate** with error. This file defines the basic quantities
exactly, as code-ready formulas: simple vs log returns, annualisation, volatility,
distributions with **fat tails**, autocorrelation and **volatility clustering**, correlation,
beta, regression, and the tests that say whether a result is real (t-test, bootstrap,
confidence intervals, minimum sample size). Performance metrics are in
[strategy evaluation metrics](strategy-evaluation-metrics.md), multiple-testing corrections in
[evidence and backtesting](../05-technical-analysis/evidence-and-backtesting.md).

## Detailed explanation

### 1. Returns
```
simple return     r_t = P_t / P_{t−1} − 1           (adds across assets: portfolio r = Σ w_i r_i)
log return        ℓ_t = ln(P_t / P_{t−1})           (adds across time: ℓ_{0→T} = Σ ℓ_t)
conversion        r = e^ℓ − 1 ; ℓ = ln(1 + r)
total return      use adjusted prices (dividends + corporate actions)
CAGR              = (P_T / P_0)^(1/years) − 1
arithmetic vs geometric: geometric_mean ≈ arithmetic_mean − σ²/2  ("volatility drag")
```
Example: +10% then −10% → simple product 1.1 × 0.9 = 0.99 (**−1.0%**); log sum = −1.005%.
A volatile asset with the same average return compounds to less.

### 2. Annualisation (Indian trading calendar ≈ 245–250 sessions; use 252 as a convention, or the actual count)
```
mean_annual  ≈ mean_daily × 252        (log returns)
σ_annual     = σ_daily × √252          (assumes no autocorrelation)
σ_weekly→annual × √52 ; monthly × √12
```

### 3. Distributions and tails **[Fact]**
- Daily stock and index returns have **fat tails** (excess kurtosis > 0) and often **negative
  skew** for indices: large down days happen far more often than a normal distribution predicts.
  Nifty fell ~13% on 23 Mar 2020; under a normal distribution with σ ≈ 1% such a day is
  essentially impossible.
```
skewness γ₃ = E[(r − μ)³] / σ³ ;  excess kurtosis γ₄ − 3 = E[(r − μ)⁴]/σ⁴ − 3
z-score of a move = (r − μ) / σ
tail check: count of |z| > 4 days vs normal expectation (≈ 0.006% of days)
```
- Use **historical or bootstrap** distributions (not normal) for VaR, stop-gap risk and option
  stress tests. Student-t with 3–5 degrees of freedom fits daily returns better than normal.

### 4. Autocorrelation and volatility clustering
```
ACF(k) = corr(r_t, r_{t−k})                    # returns: near 0 for liquid indices at daily lag
ACF of |r_t| or r_t² : strongly positive for many lags → volatility clusters (GARCH effect)
EWMA volatility (RiskMetrics): σ²_t = λ σ²_{t−1} + (1 − λ) r²_{t−1},  λ = 0.94 daily
GARCH(1,1): σ²_t = ω + α r²_{t−1} + β σ²_{t−1}
```
Use: position sizing from **current** volatility (EWMA/ATR), not long-run averages. Small-cap
stocks show positive short-lag autocorrelation (stale prices); intraday returns show short-term
reversal at very short horizons **[Opinion — measure per instrument]**.

### 5. Correlation, covariance, beta
```
cov(x, y) = E[(x − μx)(y − μy)] ; ρ = cov / (σx σy)
β_stock = cov(r_stock, r_index) / var(r_index)  (weekly returns over 2–3 years; adjust: 0.67β + 0.33)
α (Jensen) = mean(r_stock − r_f) − β × mean(r_index − r_f)
rolling ρ: 60-day / 252-day windows ; correlations RISE in crashes (diversification fails when needed)
```
Example: cov = 0.00018, var(index) = 0.00012 (weekly) → **β = 1.5**.

### 6. Linear regression (factor exposure, hedge ratios)
```
r_stock = α + β₁ r_mkt + β₂ SMB + β₃ HML + β₄ WML + ε        # Fama–French–Carhart style
OLS: β̂ = (XᵀX)⁻¹ Xᵀy ; R² = 1 − SS_res / SS_tot
use Newey–West standard errors for overlapping/autocorrelated returns
```

### 7. Is the result real? (significance)
```
mean R-multiple test: t = mean(R) / (sd(R) / √N)        # |t| > 2 ≈ 95% (one strategy, one test)
95% CI = mean ± 1.96 × sd/√N
trades needed for t = 2:  N ≈ (2 × sd / mean)²
Sharpe standard error (iid): SE(SR) ≈ sqrt((1 + SR²/2) / T_years)     (Lo 2002)
bootstrap: resample trades (or blocks of days) 10,000×, compute metric, take 2.5–97.5 percentiles
```
Example: 120 trades, mean +0.25R, sd 1.3R → t = **2.11**, 95% CI **[+0.02R, +0.48R]**: positive but
barely, and only if this was the **only** rule tested. About 108 trades are needed for t = 2 at this
edge. A Sharpe of 1.0 measured over 3 years has SE ≈ 0.71 → the true Sharpe could be ~0 to ~2.4.

### 8. Base rates and win-rate claims
```
Wilson interval for a win rate p̂ with N trades:
center = (p̂ + z²/2N) / (1 + z²/N) ; half = z × sqrt(p̂(1−p̂)/N + z²/4N²) / (1 + z²/N)   (z = 1.96)
```
Example: 18 wins of 30 (60%) → 95% Wilson interval ≈ **42%–75%**. Never show "60% win rate" from
30 trades without the interval.

### 9. More tools: VaR methods, stress tests, Monte Carlo, stationarity, ARIMA, PCA, Bayes
**Value at Risk (VaR) and CVaR** — "loss not exceeded with probability c over horizon h".
```
historical VaR_c   = −percentile(returns, 1 − c) × value
parametric VaR_c   = (z_c × σ_h − μ_h) × value          # z_0.95 = 1.645, z_0.99 = 2.326; σ_h = σ_daily × sqrt(h)
CVaR / expected shortfall = −mean(returns ≤ percentile(1 − c)) × value
Monte Carlo VaR    = simulate N paths (bootstrap or Student-t), take the percentile of simulated P&L
# edge cases: < 250 observations → flag low confidence; options positions → full revaluation, not delta-normal
```
**[Fact]** VaR says nothing about how bad the tail is; CVaR does. Parametric (normal) VaR
understates Indian equity tail risk (fat tails, see §3).

**Stress and scenario tests.** Historical scenarios (replay 2008, 2016 demonetisation, Mar 2020,
2022 rate shock) and hypothetical shocks (Nifty −10 % gap, INR −5 %, Brent +30 %). See the
scenario list in [drawdown control](../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md).

**Monte Carlo simulation** — resample trades or returns many times to get a distribution of
outcomes (drawdown, CAGR, ruin). Bootstrap in blocks to keep volatility clustering.

**Stationarity.** Prices are non-stationary (random-walk-like); returns are roughly
stationary. Test with ADF (null: unit root) / KPSS (null: stationary). Never regress price on
price (spurious regression) — except for **cointegration** tests in
[pairs trading](mean-reversion-and-pairs.md).

**ARIMA(p,d,q)** models a series from its own lags (AR p), differencing (d) and lagged errors
(MA q). Daily stock returns have little linear autocorrelation, so ARIMA forecasts of returns are
weak; it is more useful for macro series (CPI, IIP) and volatility via GARCH (§4).

**PCA (principal component analysis)** turns many correlated return series into uncorrelated
components ranked by variance explained. In Indian equities the first component is usually
the "market" and explains a large share of daily variance; later components often map to
sectors or size. Use: risk models, detecting crowding, building statistical factors.
```
X = standardised returns matrix (T × N) ; eigen-decompose cov(X) → eigenvalues λ_k, eigenvectors v_k
variance_explained_k = λ_k / Σ λ
```
**Bayesian updating** — combine a prior belief with new evidence. Useful for win rates with few
trades (Beta-Binomial):
```
prior Beta(a, b) ; after W wins and L losses → posterior Beta(a + W, b + L) ; mean = (a+W)/(a+b+W+L)
```
Example: prior Beta(5,5) (50 % with weak confidence), 18 wins / 12 losses → posterior mean
23/40 = **57.5 %**, pulled toward 50 % compared with the raw 60 % — safer for small samples.

## Formulas / examples (INR)
VaR (historical, 1-day, 95%) for a ₹10,00,000 portfolio: the 5th percentile of the last 500 daily
returns = −2.1% → **VaR ≈ ₹21,000**. Expected shortfall (CVaR) = average of the worst 5% days, e.g.
−3.4% → **₹34,000**. Report both, because tails are fat.

## How to use it in trading/investing
- Every statistic shown to users carries its sample size and interval.
- Sizing uses EWMA/ATR volatility. Stress tests use historical worst days (2008, 2020, 2016
  demonetisation, 4 Jun 2024).
- Strategy approval requires t ≥ 3 (or the deflated-Sharpe test) when many variants were tried.

## Common mistakes
- Annualising with √252 when returns are autocorrelated (understates risk for smoothed or illiquid assets).
- Assuming normal tails for stop-gap and option-selling risk.
- Reporting a win rate without N and confidence interval.
- Mixing log and simple returns in portfolio maths.

## Sources
- Campbell, J., Lo, A., MacKinlay, C. *The Econometrics of Financial Markets* (1997).
- Lo, A. W. (2002), "The Statistics of Sharpe Ratios", *Financial Analysts Journal* 58(4).
- Cont, R. (2001), "Empirical properties of asset returns: stylized facts and statistical issues", *Quantitative Finance* 1(2).
- J.P. Morgan/Reuters (1996), *RiskMetrics Technical Document* (EWMA λ = 0.94).
- Bollerslev, T. (1986), "Generalized autoregressive conditional heteroskedasticity", *J. Econometrics* 31(3).
- Wilson, E. B. (1927), "Probable inference…", *JASA* 22 (Wilson score interval).
- Efron, B. & Tibshirani, R. *An Introduction to the Bootstrap* (1993).
- Jorion, P. *Value at Risk* (3rd ed., 2006) — VaR methods.
- Dickey, D. & Fuller, W. (1979), *JASA* 74 — unit-root test; Box, G. & Jenkins, G. *Time Series Analysis* — ARIMA.
- Jolliffe, I. *Principal Component Analysis* (2nd ed., 2002).
