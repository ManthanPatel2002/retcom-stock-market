# Option Pricing Models — Black–Scholes–Merton, Binomial, Put–Call Parity

## Summary
An option's fair value depends on six inputs: **spot S, strike K, time to expiry T,
volatility σ, interest rate r and dividend yield q**. Five are observable. Only σ is not,
so the market price of an option is really a **price of volatility**. **Black–Scholes–Merton
(BSM)** prices European options in closed form; Indian equity options are European, so BSM
(with q) is the standard model. The **binomial (CRR) tree** handles American options and
teaches the logic: risk-neutral pricing. **Put–call parity** links calls, puts and the
forward with no model at all. The formulas themselves are in
[options](../01-history-and-basics/options.md) and
[option strategies](../01-history-and-basics/option-strategies.md). This file covers
assumptions, inputs, worked numbers, the binomial algorithm and how to use models in practice.

## Detailed explanation

### 1. What drives an option price (direction of effect)
| Input ↑ | Call | Put | Greek |
|---|---|---|---|
| Spot S | ↑ | ↓ | delta |
| Strike K | ↓ | ↑ | — |
| Time T | ↑ (usually) | ↑ (usually; deep ITM European put can fall) | theta (−) |
| Volatility σ | ↑ | ↑ | vega |
| Rate r | ↑ | ↓ | rho |
| Dividend q | ↓ | ↑ | — |

### 2. BSM assumptions and where India breaks them
| Assumption | Reality | Practical fix |
|---|---|---|
| Log-normal prices, constant σ | Fat tails, jumps, **volatility smile/skew** | Use the market IV **per strike** (IV surface), not one σ |
| Continuous trading, no costs | STT, spreads, gaps at open | Add costs; widen no-arbitrage bands |
| Constant r, borrow/lend freely | Retail borrows dearer | Use 91-day T-bill or MIBOR-type rate for r |
| European exercise | **[Fact]** NSE/BSE equity options are European | BSM fits; commodity options on MCX: check spec |
| Known dividends | Stock dividends announced late | Use expected ex-date dividends; index: q ≈ index dividend yield |

### 3. Choosing inputs (code-ready)
```
T  = (expiry_datetime_15:30_IST − now) in years   # use calendar time; some desks use trading-day time
r  = continuous rate = ln(1 + T-bill yield)       # ≈ 91-day T-bill
q  = index dividend yield (e.g., Nifty ≈ 1.1–1.4% [Uncertain, check NSE factsheet]) ; for stocks use PV(D)
σ  = implied vol of that strike (from market) — for pricing a NEW strike, interpolate the smile
```
**[Fact]** Using the futures price F instead of S with the **Black-76** formula removes the need
to estimate r and q: `C = e^{−rT}[F N(d1) − K N(d2)]`, `d1 = [ln(F/K) + σ²T/2]/(σ√T)`. Many Indian
option-chain tools compute IV against the future (or synthetic future) for this reason.

### 4. Binomial (Cox–Ross–Rubinstein) tree — algorithm
```
dt = T / n ;  u = e^{σ√dt} ;  d = 1/u ;  p = (e^{(r−q)dt} − d) / (u − d)   # risk-neutral prob
terminal: V_j = payoff(S·u^j·d^{n−j}),  j = 0..n
backward: V = e^{−r dt} [p·V_up + (1−p)·V_down]
American: V = max(V, immediate_exercise_value) at each node
n ≥ 200 gives prices within ~0.1% of BSM for European options
```
**One-step example (INR)**: stock ₹1,000, K = ₹1,000, 3 months, u = 1.10, d = 0.90, r = 6%.
`p = (e^{0.015} − 0.90)/0.20 = 0.5756`; call payoffs 100 / 0 → `C = e^{−0.015} × 0.5756 × 100 = ₹56.70`.
Note that p is **not** the real-world probability. It is the probability that makes the
expected return equal r (risk-neutral). The real-world view enters only through σ.

**Convergence check (computed)**: S = K = ₹1,000, T = 0.25, r = 6%, σ = 30%:
3 steps → ₹72.05; 200 steps → ₹67.01; BSM → **₹67.08** (put BSM ₹52.19; American put 200
steps ₹53.42, so the early-exercise premium is ≈ ₹1.2).

### 5. Put–call parity (European)
```
C − P = S·e^{−qT} − K·e^{−rT}          (or with futures:  C − P = e^{−rT}(F − K))
synthetic_forward = K + (C − P)·e^{rT}
parity_gap = (C − P) − (S·e^{−qT} − K·e^{−rT})
```
- **[Fact]** If |parity_gap| > round-trip costs, a **conversion** (long stock + long put + short
  call) or **reversal** locks a riskless profit. In practice gaps are small and fleeting.
- **Data use**: compute IV from the OTM side (OTM puts below forward, OTM calls above), because
  ITM options are illiquid. Parity lets you infer the ITM price.

### 6. Model price vs market price
`market price → solve for σ = implied volatility` (see [implied volatility](implied-volatility.md)).
A model never says "cheap" or "dear" by itself. Compare IV with: (a) realised/historical vol
forecast, (b) the same strike's IV history (IV rank), (c) neighbouring strikes (skew),
(d) other expiries (term structure).

## Formulas / examples (INR)
**Nifty monthly call (computed with BSM, q included)**: S = 25,000, K = 25,200, T = 30 days,
r = 6%, q = 1.2%, σ = 14%:
```
d1 = −0.0802, d2 = −0.1203, N(d1) = 0.468, N(d2) = 0.452
call = ₹352.4   put = ₹453.0
parity: C − P = −100.68 = S·e^{−qT} − K·e^{−rT} ✔
delta 0.468, gamma 0.000396, vega ₹28.5 per vol point, theta −₹8.1/day (per unit)
per lot (65): call value ₹22,904; theta ≈ −₹528/day; vega ≈ ₹1,851 per 1 IV point
```
If IV jumps from 14% to 16% the call gains ≈ 2 × 28.5 = ₹57 per unit (~16%) without any move
in Nifty — that is why IV matters as much as direction.

## How to use it in trading/investing
- Use BSM to compute **Greeks, expected move and fair value of a new strike**, not to find
  "mispriced" options. Liquid Nifty options are efficiently priced; edge comes from the
  vol forecast and risk control.
- **[Strategy]** Buy options when your forecast of realised volatility (plus a directional
  edge) is clearly above implied; sell options when implied is clearly above your forecast
  of realised (the **variance risk premium**), with defined risk.
- Sanity checks in code: price ≥ intrinsic (European call ≥ `S e^{−qT} − K e^{−rT}`), call price
  falls as K rises, butterfly prices ≥ 0 (no-arbitrage). Reject chain rows that break them.

## Common mistakes
- Using one σ for all strikes (ignores skew → wrong prices for OTM puts).
- Using trading days for T with calendar-day theta (be consistent).
- Treating the risk-neutral probability N(d2) as the real chance of finishing ITM. It is close,
  but biased by the volatility risk premium and drift.
- Forgetting dividends for stock options around ex-dates (calls too dear in the model).

## Sources
- Black, F. & Scholes, M. (1973), "The Pricing of Options and Corporate Liabilities", *J. Political Economy* 81(3).
- Merton, R. C. (1973), "Theory of Rational Option Pricing", *Bell J. of Economics* 4(1).
- Cox, J., Ross, S., Rubinstein, M. (1979), "Option Pricing: A Simplified Approach", *J. Financial Economics* 7(3).
- Black, F. (1976), "The Pricing of Commodity Contracts", *J. Financial Economics* 3.
- Hull, J. *Options, Futures, and Other Derivatives* (chapters on binomial trees, BSM, parity).
- NSE — Equity derivatives contract specifications (European style): https://www.nseindia.com/products-services/equity-derivatives-contract-specifications
- Numbers in examples computed with the formulas above (Python, 2026-12-04).
