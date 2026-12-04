# Futures in Depth — Pricing, Basis, Rollover, Spreads, Arbitrage, Hedging

## Summary
A future's price is tied to spot by **cost of carry**: `F ≈ S × e^{(r − q)t}`. The gap
`F − S` is the **basis**. It shrinks to zero at expiry (**convergence**). Basis, rollover %,
roll cost and open interest together show how traders are positioned. Futures let you
trade direction with leverage, hedge a portfolio with beta, run calendar spreads and earn
the arbitrage spread. Basics (contract terms, MTM, OI table, beta hedge) are in
[futures](../01-history-and-basics/futures.md). This file goes deeper. Rules (lot size,
margins, MWPL, ban) are in [F&O rules](../02-official-sources/fo-rules.md) **[Changes often]**.

## Detailed explanation

### 1. Fair value with dividends and the no-arbitrage band
**[Fact]** Continuous form: `F* = (S − PV(D)) × e^{r t}`, where `PV(D) = Σ D_i e^{−r t_i}`
counts dividends with ex-date before expiry. For an index, use the dividend yield q:
`F* = S × e^{(r − q) t}`.
**No-arbitrage band**: arbitrage only works when the mispricing beats all costs.
```
upper = F* + cost_cash_buy + cost_fut_sell + funding_spread
lower = F* − cost_cash_sell − cost_fut_buy − borrow_cost(SLB)
if F_market > upper → cash-and-carry: buy spot, sell future, hold to expiry
if F_market < lower → reverse cash-and-carry: sell spot (needs shares/SLB), buy future
```
**[Fact]** In India, retail reverse arbitrage is hard: short-selling delivery requires SLB
borrowing. Arbitrage mutual funds run the cash-and-carry trade (so near-month premiums
roughly track short-term money-market rates).

### 2. Basis and what it signals
```
basis        = F − S                       (₹)
basis_pct    = (F − S) / S × 100
carry_annual = basis_pct × 365 / days_to_expiry      # "implied cost of carry"
excess_carry = carry_annual − r_money_market
```
| Basis behaviour | Common reading **[Opinion]** |
|---|---|
| Premium well above fair (excess carry > +2–3% a year) | Strong long demand / leveraged bullishness |
| Premium near fair | Neutral |
| Discount (F < S) not explained by a dividend | Heavy shorting/hedging, bearish; or dividend not yet ex |
| Discount just before ex-dividend | Normal: future already prices the dividend |

Example (as of illustration): Nifty spot 25,000, near future 25,150, 20 days left,
money-market 6.0%. `basis_pct = 0.60%`, `carry_annual = 0.60 × 365/20 = 10.95%`,
`excess_carry ≈ +4.95%` → longs paying a rich premium.

### 3. Convergence and expiry
- **[Fact]** Index futures are cash-settled at the final settlement price (FSP). For NSE equity
  derivatives the FSP is the VWAP of the underlying in the last 30 minutes of continuous trading
  (15:00–15:30) on expiry day (re-confirmed in the Dec 2026 CAS revision, see
  [auctions](../18-market-microstructure/auctions-sessions-closing-price.md)); stock futures are
  physically settled (delivery of shares) **[Changes often — check the contract specs]**.
- Basis decays roughly linearly with time, plus jumps on dividends and sentiment changes.

### 4. Rollover analysis
```
rollover_pct     = (OI_next + OI_far) / (OI_near + OI_next + OI_far) × 100   # on expiry eve
roll_cost_pct    = (F_next − F_near) / F_near × 100                           # calendar spread
roll_cost_annual = roll_cost_pct × 365 / days_between_expiries
rollover_vs_avg  = rollover_pct − mean(rollover_pct, last 3 expiries)
```
| Rollover vs 3-expiry average | Roll cost vs normal | Reading **[Opinion]** |
|---|---|---|
| Higher | Higher | Longs rolling — bullish carry-forward |
| Higher | Lower / negative | Shorts rolling — bearish carry-forward |
| Lower | any | Positions closed — conviction fading |
Combine with price change over the series (up/down) and OI change, as in the build-up table
in [futures](../01-history-and-basics/futures.md).

### 5. Calendar spreads
`spread = F_far − F_near`. Fair spread ≈ `S × [e^{(r−q)t_far} − e^{(r−q)t_near}]`. Trade when the
spread deviates from fair by more than costs (for example, near month cheap because of
expiry-week selling). Margin is lower (hedged), **but SEBI removed the calendar-spread margin
benefit on expiry day** (from Feb 2025) → margin jumps on expiry day.

### 6. Synthetic futures and put-call parity
`Long call(K) + short put(K) = long future at K` (same expiry). Deviation of synthetic price
`K + C − P` from the actual future = conversion/reversal arbitrage signal (used by arbitrage
desks; for retail it is mainly a **data-quality check** on option prices).

### 7. Leverage and MTM risk
```
leverage          = contract_value / initial_margin
loss_to_wipe_margin_pct = initial_margin / contract_value × 100
```
Example: Nifty future 25,000 × lot 65 = ₹16,25,000; margin (SPAN + exposure) ~₹1,95,000
(≈12%) **[Changes often]** → leverage ≈ 8.3×; an **8.3%** adverse move ≈ wipes the margin.

### 8. Hedging beyond the simple beta hedge
```
optimal_hedge_ratio h* = ρ(ΔS_portfolio, ΔF) × σ_portfolio / σ_F      # minimum-variance
lots = h* × portfolio_value / (F × lot_size)
to change beta from β_old to β_target: lots = (β_target − β_old) × portfolio_value / (F × lot_size)
```
Example: ₹40,00,000 portfolio, β 1.2, want β 0.5, Nifty fut 25,000, lot 65 →
(0.5 − 1.2) × 40,00,000 / 16,25,000 = −1.72 → **sell 2 lots** (round, then re-check β).

### 9. Commodity futures differences (MCX)
- **Contango** (far > near): normal when storage + financing costs are positive.
  **Backwardation** (near > far): shortage; holding the long earns positive **roll yield**.
- `F = S × e^{(r + storage − convenience_yield) t}`.
- Physical delivery or cash settlement depends on the contract; delivery-month margins rise.
  See [commodity derivatives](../07-other-instruments/commodity-derivatives.md).

## Formulas / examples (INR)
**Cash-and-carry with costs** — stock spot ₹2,000, 1-month future ₹2,020, lot 500, 30 days,
funding 7%:
```
gross   = (2020 − 2000) × 500 = ₹10,000
funding = 2000 × 500 × 0.07 × 30/365 = ₹5,753
costs   ≈ STT delivery buy 0.1% (₹1,000) + STT futures sell 0.05% (₹505) + stamp/txn/GST (~₹250)
          + delivery sell at expiry STT 0.1% (₹1,000)  [physical settlement → delivery STT]
net     ≈ 10,000 − 5,753 − 2,755 ≈ ₹1,492  (0.15% in a month) — thin; any slippage removes it
```

## How to use it in trading/investing
- **[Strategy]** Use basis/rollover as **context**, not entry triggers: confirm a trend
  signal with rising OI + positive excess carry + higher-than-average rollover.
- For directional futures trades, size by stop distance like cash
  ([position sizing](../05-technical-analysis/risk-management-position-sizing.md)) and also
  check that `margin + MTM buffer (≥ 2× daily ATR × qty)` fits the account.
- Roll positions 2–5 days before expiry, when the next month is liquid and before expiry-day
  margin rules apply.

## Common mistakes
- Reading a pre-dividend discount as bearishness.
- Holding stock futures into expiry by accident → physical delivery obligation.
- Comparing basis across months without annualising it.
- Using notional OI instead of delta-based futures-equivalent OI for MWPL/ban logic (since 2025).

## Sources
- Hull, J. *Options, Futures, and Other Derivatives* (cost of carry, hedging, convergence).
- NSE — Equity derivatives contract specifications: https://www.nseindia.com/products-services/equity-derivatives-contract-specifications
- NSE — Participant-wise OI and F&O reports: https://www.nseindia.com/all-reports-derivatives
- SEBI circular (29 May 2025) — delta-based OI, MWPL: https://www.sebi.gov.in/legal/circulars/may-2025/
- NISM Series VIII — Equity Derivatives workbook: https://www.nism.ac.in/
- Zerodha Varsity — Futures Trading module: https://zerodha.com/varsity/module/futures-trading/
