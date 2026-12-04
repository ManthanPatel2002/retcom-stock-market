# Futures

## Summary
A **futures contract** is an exchange-traded agreement to buy or sell an underlying at a
fixed price on a future date. Both sides are obligated. Positions are marked to market
daily. In India, equity futures exist on indices (cash-settled) and on selected stocks
(physically settled at expiry). Price ≈ spot + cost of carry.

## Detailed explanation
- **[Fact]** Contracts available: near, next and far month (3 serial monthly contracts) for
  stock and index futures. Monthly expiry on NSE = last **Tuesday** of the month (from Sept
  2025); if holiday, the previous trading day.
- **[Fact]** **Long futures** profits when price rises; **short futures** profits when it falls.
- **[Fact]** **Mark-to-market (MTM)**: each day, the position is revalued at the daily
  settlement price (DSP, usually the last-30-minute VWAP of the futures for NSE
  **[Changes often]**); gains are credited and losses debited in cash.
- **[Fact]** **Basis** = futures price − spot price. Positive = **contango/premium**;
  negative = **backwardation/discount** (often near dividend record dates or in bearish,
  hard-to-borrow conditions). Basis converges to zero at expiry.
- **[Fact]** **Rollover**: closing the near-month and opening next-month before expiry.
  **Rollover %** = next+far month OI ÷ total OI (measured in the last days of expiry week).
- **[Fact]** Physical settlement of stock futures: long holders must take delivery (pay
  full value), short holders must deliver shares. Brokers usually square off positions
  before expiry if funds/shares are missing.

## Formulas / examples (INR)

**Theoretical (fair) futures price — cost of carry model**
```
F = S * (1 + r * t) - D               # simple interest
F = S * exp(r * t) - D * exp(r*(t - t_d))   # continuous form (precise)
  S = spot, r = annual risk-free rate (e.g., 91-day T-bill), t = days_to_expiry / 365,
  D = expected dividend before expiry, t_d = years until dividend
```
Example: S = ₹1,000, r = 6.5%, 30 days, no dividend → F = 1000 × (1 + 0.065 × 30/365) = ₹1,005.34.

**Annualised basis (carry) %**
```
carry_pct_annual = (F - S) / S * 365 / days_to_expiry * 100
```

**P&L and MTM**
```
daily_mtm = (DSP_today - DSP_yesterday) * qty * direction     # first day: DSP_today - entry_price
total_pnl = (exit_price - entry_price) * qty * direction - costs
qty = lots * lot_size
```
Example: Long 1 lot (lot 250) of XYZ fut at ₹800, DSP day1 ₹810, exit day2 ₹795 →
day1 MTM = +₹2,500, day2 = (795 − 810) × 250 = −₹3,750 → total −₹1,250 before costs.

**Rollover %**
```
rollover_pct = (OI_next + OI_far) / (OI_near + OI_next + OI_far) * 100
```

**Hedge ratio for a stock portfolio with index futures**
```
lots_to_short = round( portfolio_value * portfolio_beta / (index_fut_price * lot_size) )
```
Example: ₹50,00,000 portfolio, beta 1.1, Nifty fut 25,000, lot 65 →
50,00,000 × 1.1 / 16,25,000 = 3.38 → 3 lots.

## How to use it in trading/investing
- **[Fact]** Price + OI interpretation (commonly used, not a law):

| Price | OI | Usual reading |
|---|---|---|
| Up | Up | Long build-up (bullish) |
| Down | Up | Short build-up (bearish) |
| Up | Down | Short covering (bullish, weaker) |
| Down | Down | Long unwinding (bearish, weaker) |

  **[Opinion]** These are heuristics; OI alone does not tell who initiated the trade.
- **[Strategy]** Futures suit trend-following swing trades with ATR-based stops; size the
  position on stop-loss distance × full contract quantity, not on margin.
- Cash-futures arbitrage: buy spot, sell futures when carry > risk-free rate (after costs).

## Common mistakes
- Sizing by margin available instead of rupee risk per lot.
- Forgetting physical settlement for stock futures.
- Comparing futures price with spot without adjusting for carry and dividends.
- Using continuous futures data for backtests without handling roll gaps.

## Sources
- NSE — Equity derivatives (contract specifications): https://www.nseindia.com/products-services/equity-derivatives-contract-specifications
- NSE Clearing — F&O settlement / daily settlement price: https://www.nseindia.com/static/products-services/clearing-settlement-equity-derivatives
- NISM — Equity Derivatives (Series VIII) workbook: https://www.nism.ac.in/certification/
- Zerodha Varsity — Futures Trading: https://zerodha.com/varsity/module/futures-trading/
- Investopedia — Cost of carry: https://www.investopedia.com/terms/c/costofcarry.asp
