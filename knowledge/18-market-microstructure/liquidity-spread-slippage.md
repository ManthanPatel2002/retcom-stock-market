# Liquidity, Bid-Ask Spread, Impact Cost and Slippage

## Summary
**Liquidity** is the ability to trade size quickly at a price close to the last price. It has
three dimensions: **tightness** (bid-ask spread), **depth** (quantity available near the best
prices) and **resilience** (how fast the book refills). The cost of trading beyond
brokerage and taxes is the **spread + market impact + delay**, together called **slippage**.
NSE measures liquidity with **impact cost**, and uses it for index eligibility (Nifty 50:
impact cost ≤ 0.50% for 90% of observations on a ₹10 crore basket **[Changes often — check the
methodology document]**). For any strategy, slippage must be modelled realistically in
backtests and checked before each recommendation. Many intraday edges disappear once
slippage is included. Order types: [order types](../01-history-and-basics/order-types.md).
Order book reading: [order flow](../05-technical-analysis/order-flow.md).

## Detailed explanation

### 1. Spread measures (code-ready)
```
mid           = (best_bid + best_ask) / 2
quoted_spread = (best_ask − best_bid) / mid × 10,000           # in basis points
effective_spread = 2 × |trade_price − mid_at_trade_time| / mid × 10,000
realised_spread  = 2 × side × (trade_price − mid_{t+5min}) / mid × 10,000   # side +1 buy, −1 sell (market maker's view)
Roll estimator (no quote data): spread ≈ 2 × sqrt(−cov(Δp_t, Δp_{t−1}))   if cov < 0
Corwin–Schultz (from daily high/low) — useful for historical illiquid stocks
```

### 2. NSE impact cost **[Fact]**
```
ideal_price  = mid of best bid and best ask
impact_cost_buy  = (avg execution price for buying Q value through the book − ideal_price) / ideal_price × 100
impact_cost_sell = (ideal_price − avg execution price for selling Q) / ideal_price × 100
impact_cost = average of buy and sell
```
NSE computes it from order-book snapshots for a set order value and publishes it in index
methodology data. Example: ideal ₹500.00. Buying ₹10 lakh walks the book: 1,200 @ ₹500.10,
800 @ ₹500.25 (2,000 shares) → average ₹500.16 → impact ≈ **0.032%**.

### 3. Depth and size limits
```
depth_5 = Σ quantity on best 5 bid levels and 5 ask levels × price    (₹)
participation_rate = order_qty / expected volume during execution window
rule of thumb [Strategy]: keep order ≤ 1% of average daily volume (ADV) for one-shot entries;
                          ≤ 5–10% of ADV if worked over the day (VWAP/TWAP slicing)
```

### 4. Market-impact model (square-root law)
**[Fact — empirical regularity across many markets]** Impact grows roughly with the square
root of size relative to volume:
```
impact_bps ≈ Y × σ_daily_bps × sqrt(Q / ADV)          Y ≈ 0.5–1.0 (calibrate)
```
Example: stock σ_daily = 2% (200 bps), order = 2% of ADV, Y = 0.7 → 0.7 × 200 × √0.02 ≈ **20 bps**
on top of half the spread.

### 5. Slippage model for backtests (code-ready defaults) **[Strategy — calibrate to own fills]**
```
fill_price_buy  = reference_price × (1 + (half_spread_bps + impact_bps + delay_bps) / 10,000)
half_spread_bps : Nifty 50 stocks 1–3 ; Nifty Next 50/Midcap 3–8 ; small caps 10–40 ; index futures 0.5–1
delay_bps       : market orders on signal bar close → 0 ; next-bar open → use actual open (gap included)
stop orders     : fill at max(stop_price, open) for gaps; add 1–2 × half_spread in fast markets
options         : half_spread = (ask − bid)/2 of that strike (often 0.5–3% of premium for OTM weeklies)
limit orders    : assume fill only if price trades THROUGH the limit (not just touches)
```

### 6. Liquidity filters for the universe **[Strategy]**
| Style | Minimum |
|---|---|
| Intraday | ADV (₹) ≥ ₹50 crore; quoted spread ≤ 5 bps (median); F&O stocks preferred |
| Swing | ADV ≥ ₹10 crore; spread ≤ 15 bps; not in T2T/surveillance stage ≥ 2 |
| Positional / long-term | ADV ≥ ₹2 crore (or position ≤ 2 days of 10% ADV); free float ≥ 10% |
| Options | Strike spread ≤ 2% (index)/5% (stock) of mid; OI ≥ 50 lots ([OI file](../14-derivatives/oi-and-option-chain-analysis.md)) |

### 7. Intraday liquidity pattern
**[Fact — typical]** Volume is U-shaped: high after the open (09:15–10:00), low midday,
high into the close (15:00–15:30, and the closing auction for F&O stocks). Spreads are widest
in the first minutes after the open and around news. Market orders right at 09:15 often
suffer the worst slippage.

### 8. Tick size and freeze quantity
- **[Fact]** Tick size: ₹0.01 for stocks below ₹250 (from June 2024) and price-linked ticks for
  higher bands (revised Apr 2025); stock futures follow the cash tick. NSE reviews tick size
  monthly **[Changes often]**.
- **[Fact]** Freeze quantity: the maximum quantity per F&O order. Larger orders must be sliced.
  Values are set per underlying and revised with lot sizes **[Changes often — read NSE file]**.

## Formulas / examples (INR)
**Net edge check for an intraday strategy**: average gross win 0.45%, average loss 0.30%, win
rate 50% → gross expectancy 0.075% per trade. Costs (STT 0.025% sell, txn/GST/stamp ≈ 0.01%,
brokerage ₹40 on ₹2 lakh = 0.02%) ≈ 0.055%. Slippage 2 × 3 bps = 0.06% → **net = −0.04% per
trade**. A strategy that looks profitable gross loses money net. Either trade more liquid names
(slippage 1 bp per side → net +0.0%) or need larger moves per trade.

## How to use it in trading/investing
- Every recommendation stores the expected slippage in ₹ and includes it in `risk_inr` and the
  reward-to-risk ratio ([framework](../20-recommendation-playbooks/recommendation-framework.md)).
- Size cap: `qty ≤ 1% of 20-day ADV` (swing) unless the user's order will be worked.
- Track actual vs modelled slippage on paper/live trades, and recalibrate monthly.

## Common mistakes
- Backtesting with zero slippage or fills at the bar close for signals computed on that close.
- Assuming limit orders always fill at the limit when price touches it.
- Using daily volume to judge intraday liquidity in the first minutes.
- Ignoring that liquidity disappears exactly when it is needed (gaps, circuit days, crashes).

## Sources
- NSE Indices — Nifty 50 methodology (impact cost criterion): https://www.niftyindices.com/Methodology/Method_NIFTY_Equity_Indices.pdf
- NSE — Impact cost definition: https://www.nseindia.com/
- NSE circulars — tick size revisions (CMTR67133, Apr 2025 revision): https://nsearchives.nseindia.com/content/circulars/CMTR67133.pdf
- Roll, R. (1984), "A Simple Implicit Measure of the Effective Bid-Ask Spread", *Journal of Finance* 39(4).
- Corwin, S. & Schultz, P. (2012), *Journal of Finance* 67(2) — high-low spread estimator.
- Almgren, R. et al. (2005), "Direct Estimation of Equity Market Impact", *Risk*; Tóth, B. et al. (2011) — square-root impact law.
- Harris, L. *Trading and Exchanges: Market Microstructure for Practitioners* (2003).
