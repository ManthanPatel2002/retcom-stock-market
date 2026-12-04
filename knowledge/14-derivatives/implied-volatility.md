# Implied Volatility — IV, Historical Vol, IV Rank, Skew, Term Structure, India VIX, Vol Crush

## Summary
**Implied volatility (IV)** is the σ that makes the model price equal to the market price
of an option. It is the market's forecast of future volatility plus a **risk premium**.
**Historical (realised) volatility (HV)** is what actually happened. Option traders make
decisions by comparing **IV vs expected HV**, **IV vs its own history** (IV rank,
percentile), **IV across strikes** (skew) and **IV across expiries** (term structure).
**India VIX** is NSE's 30-day implied vol of Nifty. Around results and events, IV rises
before and **collapses after** ("IV crush"), which often makes option buyers lose even
when they get the direction right.

## Detailed explanation

### 1. Solving for IV (code-ready)
```
target = market_mid_price
σ = 0.20 initial guess
repeat up to 50 times:
    price, vega = bsm(S, K, T, r, q, σ)          # vega per 1.00 (not per point)
    diff = price − target
    if |diff| < 0.0005: break
    σ = σ − diff / vega                           # Newton–Raphson
    if σ <= 0 or vega < 1e-8: fall back to bisection on [0.001, 5.0]
reject if target < intrinsic (no solution) or bid/ask spread > 20% of mid
```
Use **mid price** of a liquid quote, not last traded price (LTP can be minutes old).

### 2. Historical volatility estimators
```
r_t = ln(C_t / C_{t−1})
HV_close_to_close = stdev(r_t, n) × √252
Parkinson (uses high-low) = sqrt( Σ ln(H_t/L_t)² / (4 n ln 2) ) × √252
Garman–Klass = sqrt( mean( 0.5·ln(H/L)² − (2ln2 − 1)·ln(C/O)² ) ) × √252
```
Range-based estimators are more efficient (less noise), but they ignore overnight gaps.
Add the gap term (Yang–Zhang) if gaps matter, as they do for Indian stocks around results.

### 3. Variance risk premium (VRP)
`VRP = IV_now − HV_realised_over_next_T`. **[Fact]** Across many index-option markets, IV has
on average exceeded later realised vol. That is the long-run source of option-selling
returns, and it comes with rare large losses when realised vol spikes (Carr & Wu 2009;
other studies). **[Uncertain]** Size and stability of VRP for Nifty weeklies after the 2024–25
SEBI changes: measure it in our own data.

### 4. IV rank and IV percentile
```
IV_rank       = (IV_now − min(IV, 252d)) / (max(IV, 252d) − min(IV, 252d)) × 100
IV_percentile = % of the last 252 daily IVs that were below IV_now
```
Example: ATM IV now 16%, 1-year range 10–30%, 70% of days below 16 →
IV rank = (16 − 10)/20 = **30**, IV percentile = **70**. Rank is distorted by one spike, so
prefer the **percentile** for rules.

### 5. Skew (smile)
- **[Fact]** Equity index options show a **put skew**: OTM puts trade at higher IV than ATM
  (crash insurance demand). OTM calls are usually below ATM IV.
```
skew_25d   = IV(25-delta put) − IV(25-delta call)     # risk reversal (sign convention: put minus call)
skew_slope = (IV(0.9·S strike) − IV(ATM)) / 10        # vol points per 1% OTM
```
- Rising put skew → demand for protection (fear). Flattening → complacency, or calls in demand
  (common in single stocks during squeezes or takeover talk).

### 6. Term structure
`slope = IV(far expiry) − IV(near expiry)`. **Contango** (far > near) is normal in calm
markets. **Backwardation** (near > far) means stress now, or a **known event in the near
expiry** (results, budget, election, policy).
**Implied event move** (separate event vol from normal vol):
```
σ_total²·T1 = σ_normal²·(T1 − τ) + event_var        # τ = 1 day (event day)
event_move ≈ sqrt(event_var)                         # 1σ one-day move priced for the event
shortcut: expected_event_move ≈ ATM straddle price (expiry just after event) × 0.8 / S   (≈ √(2/π))
```
Example: stock ₹2,000, straddle (expiry right after results) ₹130 → expected move ≈
130 × 0.8 / 2,000 ≈ **±5.2%**. Buy straddles only if you expect a bigger move than this.

### 7. India VIX **[Fact]**
- Computed by NSE from near- and next-month Nifty option order-book prices, CBOE VIX method,
  interpolated to 30 days, annualised in %.
- `expected 30-day 1σ move ≈ VIX/100 × √(30/365)`: VIX 14 → ±4.0% over 30 days; daily
  `≈ VIX/√252` → 14 → ±0.88%.
- Typical regimes **[Opinion — historical ranges, as of 2026]**: < 12 calm; 12–18 normal;
  18–25 elevated; > 25 stress. Record high close ≈ **83.6 (24 Mar 2020, COVID)**
  **[Uncertain — verify on NSE historical VIX data]**.
- VIX is **negatively correlated** with Nifty returns: it spikes in sell-offs.

### 8. IV crush around events
Before results or a known event, near-expiry IV rises. After the event, it drops back to
the normal level within minutes.
```
post_event_value ≈ bsm(S_after, K, T − 1day, σ_normal)
buyer_PnL = post_event_value − premium_paid
```
Example (computed, BSM, r 6%): stock ₹2,000, ATM call bought at **₹51** (IV 45%, 7 days).
Results: stock +3% to ₹2,060 and IV falls to 25% → call ≈ **₹68** (+33%, far less than the stock's
leverage would suggest). If the stock rises only +1% (₹2,020) → call ≈ **₹38**, a **−25% loss on a
correct directional call**.

## Formulas / examples (INR)
**Volatility-based strategy selector (code-ready rule) [Strategy]**
```
if IV_percentile > 70 and no event in window:         prefer selling premium (defined risk)
elif IV_percentile < 30 and expected catalyst:        prefer buying options / debit spreads
elif event in window and term structure backwardated: either skip, or sell event vol with defined risk
else:                                                  use spreads (neutral vega)
```

## How to use it in trading/investing
- Never judge an option "cheap" by its ₹ price. Judge by IV percentile, by IV vs forecast HV,
  and by skew.
- Use India VIX percentile in the [regime classifier](../20-recommendation-playbooks/recommendation-framework.md).
- For results trades, compare the straddle-implied move with the stock's own history of
  results-day moves (median absolute move over the last 8 quarters).

## Common mistakes
- Using LTP to compute IV for illiquid strikes, which gives meaningless spikes.
- Comparing IV of a weekly with IV of a monthly as if they were the same.
- Selling "high IV" right before an event that justifies it.
- Reading India VIX as directional. It measures expected size of move, not direction.

## Sources
- NSE — India VIX white paper and methodology: https://www.nseindia.com/products-services/indices-indiavix
- CBOE — VIX white paper: https://cdn.cboe.com/api/global/us_indices/governance/VIX_Methodology.pdf
- Carr, P. & Wu, L. (2009), "Variance Risk Premiums", *Review of Financial Studies* 22(3).
- Parkinson, M. (1980), *J. of Business* 53(1); Garman, M. & Klass, M. (1980), *J. of Business* 53(1); Yang, D. & Zhang, Q. (2000), *J. of Business* 73(3).
- Natenberg, S. *Option Volatility and Pricing* — skew, term structure, event volatility.
- Sinclair, E. *Volatility Trading* (2nd ed., 2013) — VRP, estimators.
