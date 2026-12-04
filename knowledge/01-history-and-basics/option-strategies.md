# Option Strategies

## Summary
Option strategies combine calls, puts, futures and stock to shape a payoff: bet on direction
with limited risk, earn premium (time decay), or trade volatility. Every strategy has a
**maximum profit, maximum loss and break-even(s)** that can be computed exactly at expiry,
and **Greeks** (delta, gamma, theta, vega) that describe how its value changes before expiry.
In India, index options (Nifty lot **65**, Sensex lot 20 **[Changes often]**) are European and
cash-settled; stock options are physically settled. Spreads get **margin benefit** (hedged
positions need less margin), but SEBI removed the calendar-spread benefit on expiry day
(Feb 2025). SEBI's own study shows **~91% of individual F&O traders lost money in FY25**
(see [options](options.md), [F&O rules](../02-official-sources/fo-rules.md)).

## Detailed explanation

### Payoff building blocks (at expiry, per unit; S_T = underlying at expiry)
```
long call  = max(S_T − K, 0) − premium        short call = premium − max(S_T − K, 0)
long put   = max(K − S_T, 0) − premium        short put  = premium − max(K − S_T, 0)
long future = S_T − F                         long stock = S_T − S_0
strategy_payoff(S_T) = Σ_legs qty_i × leg_payoff_i(S_T)   # qty > 0 long, < 0 short
```
Max profit/loss and break-evens can be found by evaluating the payoff at every strike and at
S_T → 0 and S_T → ∞ (slopes), then solving payoff = 0 between strikes (piecewise linear).

### Strategy table
| Strategy | Legs | View | Max profit | Max loss | Break-even(s) |
|---|---|---|---|---|---|
| Long call | +C(K) | Up, volatile | Unlimited | Premium | K + premium |
| Long put | +P(K) | Down | K − premium | Premium | K − premium |
| Covered call | +stock, −C(K) | Flat to mildly up | K − S₀ + premium | S₀ − premium (stock to 0) | S₀ − premium |
| Protective put | +stock, +P(K) | Up, want insurance | Unlimited | S₀ − K + premium | S₀ + premium |
| Cash-secured short put | −P(K) + cash | Mildly up, happy to buy | Premium | K − premium | K − premium |
| Bull call spread | +C(K1), −C(K2), K1<K2 | Moderately up | (K2−K1) − debit | Debit | K1 + debit |
| Bear put spread | +P(K2), −P(K1), K1<K2 | Moderately down | (K2−K1) − debit | Debit | K2 − debit |
| Bull put spread (credit) | −P(K2), +P(K1) | Not down | Credit | (K2−K1) − credit | K2 − credit |
| Bear call spread (credit) | −C(K1), +C(K2) | Not up | Credit | (K2−K1) − credit | K1 + credit |
| Long straddle | +C(K), +P(K) | Big move either way | Unlimited | Total premium | K ± total premium |
| Short straddle | −C(K), −P(K) | Range, vol falls | Total premium | **Unlimited** | K ± total premium |
| Long strangle | +P(K1), +C(K2) | Big move | Unlimited | Premium | K1 − prem, K2 + prem |
| Short strangle | −P(K1), −C(K2) | Range | Premium | **Unlimited** | K1 − prem, K2 + prem |
| Iron condor | −P(K2),+P(K1),−C(K3),+C(K4) | Range, defined risk | Net credit | Wing width − credit | K2 − credit, K3 + credit |
| Iron butterfly | −C(K),−P(K),+P(K−w),+C(K+w) | Pin at K | Net credit | w − credit | K ± credit |
| Long call butterfly | +C(K1), −2C(K2), +C(K3) | Pin at K2 | (K2−K1) − debit | Debit | K1+debit, K3−debit |
| Calendar spread | −C(K, near), +C(K, far) | Flat near-term, vol up | Path-dependent | Debit (approx.) | Needs model |
| Ratio spread | +1C(K1), −2C(K2) | Mild up | At K2 | **Unlimited above** | Needs computing |
| Collar | +stock, +P(K1), −C(K2) | Protect gains cheaply | K2 − S₀ + net credit | S₀ − K1 + net debit | — |
| Call ratio backspread | −1C(K1), +2C(K2), K1<K2 (usually for a small credit) | Big up move, vol up | Unlimited | (K2−K1) − credit, at S_T = K2 | K1 + credit; K2 + (K2−K1) − credit |
| Put ratio backspread | −1P(K2), +2P(K1), K1<K2 (usually for a small credit) | Big down move | 2·K1 − K2 + credit (at S_T → 0) | (K2−K1) − credit, at S_T = K1 | K2 − credit; K1 − (K2−K1) + credit |
| Synthetic long | +C(K), −P(K), same expiry | Up (behaves like a future) | Unlimited | Large (to S_T = 0) | K + net debit (or − net credit) |
| Synthetic short | −C(K), +P(K) | Down | K − net debit (to 0) | **Unlimited** | K − net debit |
| Jade lizard | −P(K1), −C(K2), +C(K3), K1<K2<K3 | Neutral to up | Total credit | Downside: K1 − credit (to 0); upside 0 if credit ≥ K3−K2 | K1 − credit |
| Diagonal spread | −C(K2, near), +C(K1, far), K1<K2 | Slow up, vol up | Path-dependent | Debit (approx.) | Needs model |
| Box spread | Bull call spread (K1,K2) + bear put spread (K1,K2) | None (arbitrage / financing) | Fixed: (K2−K1) − debit | Fixed | — (payoff = K2−K1 at every S_T) |

**Notes on the added rows** **[Fact unless marked]**
- **Backspreads** sell fewer, closer options and buy more, farther ones. The worst result is
  a slow drift to the bought strike at expiry. They are long vega and long gamma.
- **Synthetics** follow put–call parity: `C − P = S − K·e^(−rT)` (European). A synthetic long
  needs the margin of the short put and loses on the whole fall, like a future.
- **Jade lizard**: if the call-spread width K3 − K2 is no more than the total credit, there is
  no loss on the upside — only the short put carries risk **[Strategy]**.
- **Box spread** = guaranteed payoff (K2 − K1) at expiry, so its price ≈ PV of (K2 − K1). In
  India, index options are European and cash-settled, so there is no early-assignment risk,
  but four legs of STT, brokerage and margin usually remove any arbitrage profit; it is
  mainly a pricing check.
- **Dispersion trading** (institutional): sell index volatility and buy volatility on the
  constituent stocks (or the reverse) — a bet on **implied correlation**. Needs liquid stock
  options and large capital; not suitable for retail suggestions **[Opinion]**.
```
implied_correlation ≈ (σ_index² − Σ w_i² σ_i²) / (Σ_i Σ_{j≠i} w_i w_j σ_i σ_j)
```
- **Every strategy record in our app should store**: market view, legs, strike and expiry
  selection rule, max profit, max loss, break-evens, margin (from broker/exchange SPAN), net
  Greeks, adjustment rule, exit rule, cost estimate, and the worst-case scenario
  (see [strategy selection and risk](../14-derivatives/option-strategy-selection-and-risk.md)).

### Greeks (Black–Scholes, European, per unit; used for risk not exact pricing)
```
d1 = [ln(S/K) + (r − q + σ²/2)T] / (σ√T);  d2 = d1 − σ√T
call = S e^{−qT} N(d1) − K e^{−rT} N(d2);  put = K e^{−rT} N(−d2) − S e^{−qT} N(−d1)
delta_call = e^{−qT} N(d1); delta_put = delta_call − e^{−qT}
gamma = e^{−qT} φ(d1) / (S σ √T)
vega  = S e^{−qT} φ(d1) √T / 100            (per 1 vol point)
theta_call (per day) = [−S e^{−qT} φ(d1) σ/(2√T) − r K e^{−rT} N(d2) + q S e^{−qT} N(d1)] / 365
position_greek = Σ qty_i × lot_size × greek_i
expected_move (1σ) ≈ S × IV × √(days/365)
```
**[Fact]** Black–Scholes assumes constant volatility and log-normal prices; real markets
show volatility **skew** (OTM puts dearer). Use exchange IV per strike.

## Formulas / examples (INR)
All examples Nifty, lot 65, illustrative premiums.

1. **Bull call spread**: buy 24,000 CE @ ₹200, sell 24,200 CE @ ₹110 → debit ₹90 →
   per lot cost **₹5,850**; max profit (200 − 90) × 65 = **₹7,150** at ≥ 24,200; break-even **24,090**.
2. **Iron condor**: sell 23,700 PE @ 60, buy 23,500 PE @ 30, sell 24,300 CE @ 55, buy 24,500 CE @ 25
   → credit ₹60 → **₹3,900** per lot; max loss (200 − 60) × 65 = **₹9,100**; break-evens
   **23,640 / 24,360**. Reward:risk ≈ 0.43 — high win rate does not mean positive expectancy.
3. **Long straddle**: buy 24,000 CE @ 200 + PE @ 190 = ₹390 → **₹25,350** per lot; needs
   Nifty below 23,610 or above 24,390 at expiry.
4. **Black–Scholes check**: S = K = 24,000, σ = 13%, r = 6%, T = 7 days, q = 0 → call ≈ **₹186**,
   put ≈ **₹159**, delta ≈ 0.53, vega ≈ ₹13.2 per vol point, theta ≈ −₹14.3/day. 1σ weekly
   move ≈ 24,000 × 0.13 × √(7/365) ≈ **432 points**.
5. **Expectancy of a credit strategy**: `E = p_win × avg_win − p_loss × avg_loss − costs`.
   Iron condor winning 75% of the time for ₹3,900 but losing ₹9,100 the other 25%:
   0.75 × 3,900 − 0.25 × 9,100 = **₹650** before costs; after ~₹400 costs/slippage only ~₹250 —
   one bad gap wipes out many wins.

## How to use it in trading/investing
- **[Strategy]** Match strategy to view on **direction + volatility + time**: expected IV fall →
  credit spreads; expected IV rise/event → long straddle/strangle (but IV crush after events).
- **[Strategy]** Prefer **defined-risk** structures for retail (spreads, condors) over naked shorts.
- Size by max loss (see [risk management](../05-technical-analysis/risk-management-position-sizing.md)).
- Check costs: STT on option sell premium (0.15% from 1 Apr 2026) and on exercised ITM
  options; see [taxes and costs](taxes-and-costs.md) **[Changes often]**.
- For Retcom suggestions: show max loss, break-evens and payoff chart for every option idea; any
  F&O suggestion triggers the SEBI risk disclosure (see [compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md)).

## Common mistakes
- Selling naked options for "regular income" — unlimited loss on gaps (e.g., election-result day June 2024).
- Ignoring liquidity: wide bid-ask on far strikes and stock options.
- Holding ITM stock options into expiry without cash/stock for physical settlement.
- Treating high win-rate as profitable; ignoring tail loss.
- Forgetting margin rises near expiry (ELM on expiry day, removed calendar benefit).

## Sources
- NSE — Options strategies (NCFM/education): https://www.nseindia.com/learn
- Zerodha Varsity — Option Strategies module: https://zerodha.com/varsity/module/option-strategies/
- Hull, J. *Options, Futures, and Other Derivatives* (Black–Scholes and Greeks)
- Natenberg, S. *Option Volatility and Pricing* (backspreads, ratio spreads, synthetics, box)
- Sinclair, E. *Volatility Trading* (2nd ed., 2013) — dispersion and implied correlation
- SEBI — Measures to strengthen equity index derivatives framework (Oct 2024): https://www.sebi.gov.in/legal/circulars/oct-2024/measures-to-strengthen-equity-index-derivatives-framework-for-increased-investor-protection-and-market-stability_87208.html
- SEBI — Study on F&O traders' profit and loss: https://www.sebi.gov.in/reports-and-statistics/research/
- Black, F. & Scholes, M. (1973), "The Pricing of Options and Corporate Liabilities", *Journal of Political Economy* 81(3)
