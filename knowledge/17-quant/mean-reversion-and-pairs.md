# Mean Reversion and Pairs Trading (Statistical Arbitrage)

## Summary
**Mean reversion** bets that a price (or a spread between related prices) that moved far from
its normal level will come back. It works in different places than trend following: **short
horizons** (1–5 day reversal in liquid stocks and indices, e.g. RSI(2)-type pullbacks within
an uptrend) and **relative value** (pairs of economically linked stocks, such as two private
banks, two cement makers or two share classes of one group). **Pairs trading** buys the
cheap leg and shorts the rich leg when their spread is stretched. It is market-neutral in
theory. In India, shorting overnight needs **futures** (or SLB), so pairs are limited to
**F&O stocks**. **[Opinion]** Mean-reversion strategies have high win rates but fat left tails:
spreads can widen permanently when fundamentals change (mergers, regulation, fraud).

## Detailed explanation

### 1. Single-asset short-term reversal (pullback in trend)
```
filter : close > SMA200 (trend up) ; liquid (ADV ≥ ₹50 cr)
signal : RSI(2) < 10  or  close < lower Bollinger(5, 2)  or  3 consecutive lower closes
entry  : next open (or limit 0.5×ATR below close)
exit   : close > SMA5, or RSI(2) > 70, or after 5 days (time stop)
stop   : wide (2–3 × ATR) or none with small size — test both; never average down beyond plan
```
Evidence: short-term reversal is documented in many markets (Jegadeesh 1990; Lehmann 1990). Practitioner
results (Connors-type RSI(2) on US indices) **[Opinion]** need Indian validation after costs.

### 2. Pairs: selection
```
candidates: same sector/business model, both in F&O (for shorting), correlation of daily returns ≥ 0.7 (2 years)
cointegration test (Engle–Granger): regress ln(P_A) = α + β ln(P_B) + ε on formation window (e.g. 1 year);
    ADF test on residuals ε: p < 0.05 → cointegrated
half-life of mean reversion: fit Δε_t = λ ε_{t−1} + u → half_life = −ln(2) / λ   (prefer 5–30 days)
distance method (Gatev et al.): normalise both prices to 1 at start; pick pairs with min Σ (spread)²
```

### 3. Pairs: trading rules
```
spread_t = ln(P_A) − β ln(P_B) − α
z_t = (spread_t − mean(spread, n)) / stdev(spread, n)       n = formation window or rolling 60 days
enter : z ≥ +2 → short A, long B (β-weighted, in ₹ value) ; z ≤ −2 → long A, short B
exit  : z crosses 0 (or ±0.5)
stop  : |z| ≥ 3.5–4, or time stop = 3 × half-life, or cointegration p-value > 0.2 on re-test
sizing: ₹ value of leg B = β × ₹ value of leg A ; risk = loss at stop z on combined position ≤ 0.5–1% of capital
```
Re-estimate β monthly. Lot sizes rarely allow exact ratios: pick the lot combination closest to
β and measure the residual exposure.

### 4. Risks
- **Structural break**: merger, regulatory change, fraud or a big results divergence → the spread
  never returns (for example, a bank-pair spread after one bank's asset-quality shock).
- **Margin**: both legs need F&O margin (only partial hedge benefit across different stocks).
- **Corporate actions and expiry rolls**: adjust both legs.
- **Crowding**: when many stat-arb funds unwind at once (US Aug 2007 "quant quake"), pairs lose together.

## Formulas / examples (INR)
Two private banks, β = 1.10 (log-price regression), spread mean 0, sd 0.035, half-life 12 days.
Today spread = +0.077 → z = **+2.2** → short Bank A, long Bank B. Bank A futures: lot value
₹8,50,000; Bank B leg: ₹8,50,000 × 1.10 = ₹9,35,000 → closest lots give ₹9,10,000 (residual noted).
Stop at z = 3.5 (spread +0.1225): loss ≈ (0.1225 − 0.077) × ₹8,50,000 ≈ **₹38,700**. Capital ₹50,00,000 at
1% → ₹50,000 budget ✔. Target z = 0 → gain ≈ 0.077 × ₹8,50,000 ≈ ₹65,500 (reward:risk ~1.7). Time stop
36 trading days.

## How to use it in trading/investing
- Gate mean-reversion ideas to range regimes or to pullbacks within up-trends ([indicator failure cases](../05-technical-analysis/indicator-failure-cases.md)).
- Run pairs as a small, diversified book (5–10 pairs, different sectors), not a single bet.
- Robustness: test on rolling formation/trading windows ([robustness](robustness-testing.md)).

## Common mistakes
- Using correlation alone (correlated prices can drift apart forever; cointegration is the test).
- Ignoring that one stock's news can permanently break the pair.
- Averaging into a widening spread without a stop.

## Sources
- Gatev, E., Goetzmann, W., Rouwenhorst, K. G. (2006), "Pairs Trading: Performance of a Relative-Value Arbitrage Rule", *Review of Financial Studies* 19(3).
- Engle, R. & Granger, C. (1987), "Co-integration and Error Correction", *Econometrica* 55(2).
- Jegadeesh, N. (1990), *Journal of Finance* 45(3); Lehmann, B. (1990), *Quarterly Journal of Economics* 105(1) — short-term reversal.
- Khandani, A. & Lo, A. (2007), "What Happened to the Quants in August 2007?", *J. Investment Management*.
- Chan, E. *Algorithmic Trading* (2013) — half-life, z-score rules.
- Connors, L. & Alvarez, C. *Short Term Trading Strategies That Work* (2008) — RSI(2) **[practitioner]**.
