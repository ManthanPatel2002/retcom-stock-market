# Options

## Summary
An **option** gives the buyer the **right, not the obligation**, to buy (**call**, CE) or
sell (**put**, PE) the underlying at a **strike price** on expiry. The buyer pays a
**premium**; the seller (writer) receives it and takes the obligation. Indian equity options
are **European** (exercise only at expiry). Index options are cash settled; stock options
are physically settled. Premium = **intrinsic value + time value**, and is driven by
underlying price, time, volatility and interest rates (the **Greeks**).

## Detailed explanation
- **Moneyness** (call): ITM if S > K, ATM if S ≈ K, OTM if S < K. Puts: reverse.
- **[Fact]** NSE weekly index options exist only on **Nifty 50** (expiry Tuesday); BSE on
  **Sensex** (Thursday). Monthly options on Bank Nifty, Fin Nifty, Midcap Select, Nifty
  Next 50 and stocks. **[Changes often]**
- **[Fact]** Since Nov 2024, option buyers' premium must be collected **upfront** in full.
- **[Fact]** On expiry day, an additional **2% ELM** applies to short index options
  (from 20 Nov 2024) and calendar-spread margin benefit is removed on expiry day (from 1 Feb 2025).
- **[Fact]** Stock options ITM at expiry are exercised automatically → physical delivery.
  Exchanges apply a "do-not-exercise" facility only in limited cases **[Changes often]**.
- **Implied volatility (IV)**: the volatility that makes the model price equal to market
  price. **India VIX** is computed by NSE from Nifty option prices (30-day expected
  volatility, annualised).

## Formulas / examples (INR)

**Payoff at expiry (per unit)**
```
call_long  = max(S_T - K, 0) - premium
put_long   = max(K - S_T, 0) - premium
call_short = premium - max(S_T - K, 0)
put_short  = premium - max(K - S_T, 0)
total = per_unit * lot_size * lots
breakeven_call = K + premium ;  breakeven_put = K - premium
```
Example: Buy Nifty 25,000 CE at ₹120, lot 65. Nifty expires at 25,300 →
(300 − 120) × 65 = **+₹11,700**. Expires at 24,900 → −120 × 65 = **−₹7,800** (max loss).

**Intrinsic and time value**
```
intrinsic_call = max(S - K, 0) ; intrinsic_put = max(K - S, 0)
time_value = premium - intrinsic
```

**Black–Scholes (European, no dividends)**
```
d1 = [ln(S/K) + (r + σ²/2) t] / (σ √t)
d2 = d1 - σ √t
Call = S·N(d1) - K·e^(-r t)·N(d2)
Put  = K·e^(-r t)·N(-d2) - S·N(-d1)
  N = standard normal CDF, σ = annual volatility, t = years to expiry, r = continuous rate
```
**Put–call parity**: `C - P = S - K·e^(-r t)` (no dividends).

**Greeks (Black–Scholes)**
```
Delta_call = N(d1)              Delta_put = N(d1) - 1
Gamma      = n(d1) / (S σ √t)   (same for call and put; n = normal PDF)
Vega       = S · n(d1) · √t     (per 1.00 change in σ; divide by 100 for per 1% point)
Theta_call = -(S n(d1) σ)/(2√t) - r K e^(-r t) N(d2)      (per year; /365 for per day)
Theta_put  = -(S n(d1) σ)/(2√t) + r K e^(-r t) N(-d2)
Rho_call   = K t e^(-r t) N(d2) ; Rho_put = -K t e^(-r t) N(-d2)
```

**Expected move from IV (1 standard deviation)**
```
expected_move = S * IV * sqrt(days / 365)
```
Example: Nifty 25,000, IV 13%, 7 days → 25,000 × 0.13 × √(7/365) ≈ **±450 points**.
**[Fact]** ~68% probability under a normal-distribution assumption; real returns have fat
tails, so moves beyond this happen more often than the model says.

**Put-Call Ratio (PCR)**
```
PCR_OI = total_put_OI / total_call_OI     (for one expiry, all strikes)
```
**[Opinion]** PCR > 1.3 often read as oversold/bullish (contrarian), < 0.7 as overbought —
thresholds are heuristics, not rules.

**Max pain** (strike where total option-buyer payoff is minimum at expiry)
```
for each candidate strike X:
   pain(X) = Σ_K [ call_OI(K) * max(X - K, 0) + put_OI(K) * max(K - X, 0) ]
max_pain = argmin_X pain(X)
```
**[Opinion]** The idea that price gravitates to max pain is disputed.

## How to use it in trading/investing
- **[Strategy]** Common structures: protective put (hedge), covered call (income on held
  shares), bull call spread / bear put spread (defined risk direction), iron condor and
  short strangle (range view, high risk), long straddle (big move expected).
- **[Strategy]** Option buyers need direction **and** speed; sellers need range **and**
  strict stop losses. Always know maximum loss before entry.
- OI by strike: highest call OI often seen as resistance, highest put OI as support
  **[Opinion]**.

## Common mistakes
- Buying far OTM weekly options because they are "cheap" — most expire worthless.
- Selling naked options without a stop or hedge (unlimited loss, gap risk).
- Ignoring IV crush after results/events.
- Forgetting physical settlement of ITM stock options at expiry.

## Sources
- NSE — Equity derivatives / contract specs: https://www.nseindia.com/products-services/equity-derivatives-contract-specifications
- NSE — India VIX: https://www.nseindia.com/products-services/indices-indiavix
- SEBI circular — Measures to strengthen equity index derivatives (1 Oct 2024): https://www.sebi.gov.in/legal/circulars/oct-2024/measures-to-strengthen-equity-index-derivatives-framework-for-increased-investor-protection-and-market-stability_87208.html
- Zerodha Varsity — Options Theory: https://zerodha.com/varsity/module/option-theory/
- Hull, J. *Options, Futures, and Other Derivatives* (textbook reference for formulas)
- Investopedia — Black-Scholes model: https://www.investopedia.com/terms/b/blackscholes.asp
