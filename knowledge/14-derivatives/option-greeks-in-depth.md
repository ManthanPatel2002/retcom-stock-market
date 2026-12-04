# Option Greeks in Depth — Behaviour, Portfolio Greeks, Hedging, P&L Attribution

## Summary
The **Greeks** measure how an option's price changes when one input moves:
**delta** (spot), **gamma** (change in delta), **theta** (time), **vega** (implied vol) and
**rho** (rates). The second-order Greeks **vanna** and **charm** explain why delta drifts
with IV and time. For risk, the most useful single equation is the **P&L attribution**:
`ΔV ≈ Δ·ΔS + ½Γ·ΔS² + Θ·Δt + ν·Δσ`. Long options are **long gamma / short theta**. Short
options are **short gamma / long theta**. Near expiry, ATM gamma and theta explode, which
is why expiry-day option selling carries gap risk. The formulas are in
[options](../01-history-and-basics/options.md). This file covers behaviour, numbers and
how to use them.

## Detailed explanation

### 1. Each Greek: meaning, range, behaviour
| Greek | Definition | Range (long) | Biggest when | Practical meaning |
|---|---|---|---|---|
| **Delta Δ** | ∂V/∂S | call 0→1, put −1→0 | Deep ITM (→ ±1) | Futures-equivalent exposure; rough proxy for probability ITM |
| **Gamma Γ** | ∂²V/∂S² | > 0 | ATM, near expiry | How fast delta changes; short gamma = losses accelerate on big moves |
| **Theta Θ** | ∂V/∂t (per day) | < 0 (mostly) | ATM, near expiry | Daily rent paid by buyers, earned by sellers |
| **Vega ν** | ∂V/∂σ (per 1 vol pt) | > 0 | ATM, long-dated | Exposure to IV changes (events, crashes) |
| **Rho ρ** | ∂V/∂r (per 1%) | call > 0, put < 0 | Long-dated, ITM | Small for weekly/monthly options |
| **Vanna** | ∂Δ/∂σ = ∂ν/∂S | ± | OTM wings | IV spike makes OTM puts' delta larger in size → dealers' hedging adds to sell-offs |
| **Charm** | ∂Δ/∂t | ± | Near expiry | OTM delta decays toward 0, ITM toward ±1 as time passes |
| **Vomma/Volga** | ∂ν/∂σ | > 0 OTM | Wings | Vega of OTM options grows when IV rises |
| **Speed** | ∂Γ/∂S (= ∂³V/∂S³) | ± | Near ATM, near expiry | How gamma changes as price moves; matters for large one-day gaps |
| **Zomma** | ∂Γ/∂σ | ± | ATM (negative), wings (positive) | How gamma changes when IV changes; a vol spike lowers ATM gamma, raises wing gamma |
| **Colour** | ∂Γ/∂t | ± | Near expiry | Gamma drift over time; ATM gamma explodes into expiry day |

**[Fact]** Higher-order Greeks (speed, zomma, colour, vomma, vanna, charm) are second-order
corrections. For retail-size positions, delta, gamma, theta and vega explain almost all daily
P&L; we compute the higher ones only for risk reports on short-option books near expiry.
**Gamma exposure (GEX)**, used in options commentary, is an *estimate* of dealers' net gamma
from public OI, assuming who is long and short — Indian OI data does not show that, so treat
GEX as **[Uncertain]**.

### 2. How Greeks change with moneyness and time (computed, BSM)
Nifty 25,000, IV 13%, r 6%, q 0, per unit (calls):

| Days | Strike | Price ₹ | Delta | Gamma | Vega ₹/pt | Theta ₹/day |
|---|---|---|---|---|---|---|
| 30 | 25,000 (ATM) | 435.5 | 0.56 | 0.000423 | 28.3 | −8.4 |
| 30 | 25,300 | 291.8 | 0.43 | 0.000422 | 28.2 | −7.8 |
| 30 | 25,600 | 184.9 | 0.31 | 0.000381 | 25.4 | −6.8 |
| 7 | 25,000 (ATM) | 194.2 | 0.53 | 0.000884 | 13.8 | −14.9 |
| 7 | 25,300 | 76.5 | 0.28 | 0.000745 | 11.6 | −11.9 |
| 7 | 25,600 | 22.9 | 0.11 | 0.000409 | 6.4 | −6.4 |
| 1 | 25,000 (ATM) | 69.9 | 0.51 | 0.002344 | 5.2 | −36.0 |
| 1 | 25,300 | 2.9 | 0.04 | 0.000529 | 1.2 | −7.8 |

Read-outs **[Fact — model behaviour]**:
- ATM gamma is **5.5× higher** with 1 day left than with 30 days. ATM theta is **4×** higher.
- Vega falls as expiry nears, so weekly options react to IV less than monthlies, and gamma
  matters more.
- A 1-day ATM option loses ~half its value in a day if spot does not move.

### 3. Break-even move for a long-gamma position
```
daily_breakeven_move = sqrt( 2 × |Θ_per_day| / Γ )
```
7-day ATM: √(2 × 14.93 / 0.000884) ≈ **184 points** per day. If Nifty moves less than ~184
points a day on average, the long straddle loses to theta. 1-day ATM: ≈ **175 points**.
Compare with the IV-implied daily move: `S × σ / √365 = 25,000 × 0.13 / 19.1 ≈ 170` → the market
prices roughly a fair break-even. The edge depends on realised vs implied vol.

### 4. Portfolio Greeks (code-ready)
```
for each leg i: qty_i (signed lots), lot_size_i, greeks_i (per unit)
Δ_pos = Σ qty_i × lot_i × Δ_i           # in units of underlying
Δ_rupee = Δ_pos × S                     # ₹ exposure; ₹ P&L per 1% move ≈ Δ_rupee × 0.01
Γ_pos = Σ qty_i × lot_i × Γ_i           # ₹ P&L from gamma for a 1% move ≈ ½ Γ_pos (0.01 S)²
Θ_pos = Σ qty_i × lot_i × Θ_i           # ₹ per day
ν_pos = Σ qty_i × lot_i × ν_i           # ₹ per 1 IV point
futures leg: Δ = 1, other Greeks = 0
```

### 5. P&L attribution (Taylor expansion)
```
ΔV ≈ Δ·ΔS + ½·Γ·ΔS² + Θ·Δt_days + ν·Δσ_points  (+ residual from vanna/charm/higher order)
```
**Example — short ATM straddle, 1 lot (65), 7 days, S = 25,000** (values from the table; call
+ put ATM Greeks ≈ Δ ≈ 0.06, Γ = 2 × 0.000884, Θ = 2 × (−14.9), ν = 2 × 13.8 per unit; short → flip signs):
- Day passes, Nifty flat, IV flat: P&L ≈ +29.8 × 65 = **+₹1,937**.
- Nifty jumps 400 points and IV +3 points: Δ term ≈ −0.06×400 ≈ −24; gamma ≈ −½ × 0.001768 × 400²
  = −141; vega = −27.6 × 3 = −83; theta +30 → ≈ −218 per unit = **−₹14,170** per lot.
  One bad day wipes out ~7 quiet days. This is what "short gamma" means.

### 6. Hedging with Greeks
- **Delta hedge**: trade `−Δ_pos` units of futures (in lots: `round(−Δ_pos / lot_size)`).
  Re-hedge when |Δ_pos| exceeds a band, e.g. 0.2 lot-equivalents, or at fixed times.
- **Gamma scalping** (long options + delta hedging): buy futures after falls and sell after
  rises; profitable if realised vol > implied vol paid.
- **Vega hedge**: offset with options of a different expiry (calendar), since same-expiry
  hedges also kill gamma.
- **Dealer positioning [Opinion]**: when market makers are net short gamma (customers long
  options), their hedging amplifies moves. When they are long gamma, it dampens moves
  ("pinning"). In India, client vs FII vs prop option positions from NSE participant-wise
  OI data are used as a rough proxy.

## Formulas / examples (INR)
**Delta-neutral check** — position: short 2 lots 25,300 CE (Δ 0.43, 30 d) + long 1 lot Nifty future.
`Δ_pos = −2 × 65 × 0.43 + 1 × 65 × 1 = −55.9 + 65 = +9.1` units → ₹ exposure ≈ 9.1 × 25,000 =
₹2,27,500 long (≈ 0.14 lot) → within a 0.2-lot band, no hedge needed.

## How to use it in trading/investing
- **[Strategy]** Option buyers: prefer **delta 0.40–0.60** strikes with ≥ 2–3× the expected
  move left to expiry; avoid buying OTM weeklies in the last 2 days unless it is a planned
  event trade (theta and charm kill OTM delta).
- **[Strategy]** Option sellers: limit **short gamma** in the final 1–2 days (hedge wings or
  cut size), cap **vega** exposure before known events, and set a portfolio limit such as
  "loss for a 2σ daily move ≤ 2% of capital" using the attribution formula.
- Show users Δ_rupee, Θ/day and the ₹ loss for ±1σ and ±2σ moves for every option idea.

## Common mistakes
- Treating delta as exact probability ITM (it is N(d1), not N(d2), and it is risk-neutral).
- Summing deltas across different underlyings without converting to ₹ (or beta-adjusting).
- Thinking theta income is "free": it is payment for short gamma risk.
- Ignoring that IV changes move deltas (vanna), so hedges drift during sell-offs.

## Sources
- Hull, J. *Options, Futures, and Other Derivatives* — chapter on the Greek letters.
- Natenberg, S. *Option Volatility and Pricing* (2nd ed., 2015) — Greeks behaviour, volatility trading.
- Taleb, N. N. *Dynamic Hedging* (1997) — gamma/vega risk, second-order Greeks.
- NSE — Participant-wise open interest reports: https://www.nseindia.com/all-reports-derivatives
- Table values computed with BSM (Python, 2026-12-04), illustrative inputs.
