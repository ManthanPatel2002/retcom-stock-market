# Growth & Momentum Stock Traders: O'Neil (CAN SLIM), Minervini (SEPA), Weinstein (Stage Analysis)

## Summary
These three traders built **rule-based systems for buying leading growth stocks as they break
out**, and cutting losses quickly. **William O'Neil** (1933–2023) studied the biggest US stock
winners since the 1880s and distilled **CAN SLIM**; he founded *Investor's Business Daily*.
**Mark Minervini** (b. 1965) refined this into **SEPA** with the **Trend Template** and
**Volatility Contraction Pattern (VCP)**; he won the US Investing Championship in 1997 (155%)
and 2021 (334.8%). **Stan Weinstein** taught **Stage Analysis** with the **30-week moving
average** (*Secrets for Profiting in Bull and Bear Markets*, 1988). All three are close to
code-ready, which makes them good candidates for Retcom's swing/positional screens — after
testing on Indian data.

## Detailed explanation

### William J. O'Neil — CAN SLIM
**Biography**
- **[Fact]** Stockbroker at Hayden, Stone (1958); bought an NYSE seat at 30 (1964) and founded
  William O'Neil + Co.; launched *Investor's Business Daily* (1984); book *How to Make Money in
  Stocks* (1988). Died 2023.
**CAN SLIM rules (code-ready, from the book; thresholds are his guidance)**
| Letter | Rule |
|---|---|
| **C** Current quarterly EPS | Latest quarter EPS up **≥ 25%** YoY (bigger better; accelerating); sales up ≥ 25% or accelerating |
| **A** Annual EPS | Annual EPS growth **≥ 25%** in each of last 3 years; **ROE ≥ 17%** |
| **N** New | New product, management, industry condition, or **new price high** out of a proper base |
| **S** Supply & demand | Breakout volume **≥ 40–50% above** 50-day average; reasonable share count; buybacks a plus |
| **L** Leader | **Relative Strength rating ≥ 80** (top 20% of all stocks over 12 months); in a top industry group |
| **I** Institutional sponsorship | Rising number of quality funds owning it |
| **M** Market direction | Buy only in a **confirmed uptrend** (follow-through day); go to cash on many distribution days |
**Buy/sell rules**
- Buy at the **pivot** of a proper base (cup-with-handle, double bottom, flat base); do not buy
  more than **5% above the pivot**.
- **Stop loss 7–8%** below purchase price, no exceptions.
- Take most profits at **20–25%**; exception: if a stock gains 20% within 3 weeks of breakout,
  hold at least **8 weeks**.
- **Distribution day**: index falls ≥ 0.2% on higher volume than prior day; **4–6 in ~25
  sessions** signals a correction.
- **Follow-through day**: on day 4 or later of a rally attempt, a major index rises strongly
  (originally ≥ 1%, later ~1.25–1.7%) on higher volume than the prior day.
**Track record**: **[Uncertain]** his own account reportedly gained ~2,000% in ~26 months (1962–64);
IBD's "CAN SLIM portfolio" results vary.

### Mark Minervini — SEPA, Trend Template, VCP
**Biography**
- **[Fact]** Self-taught trader (no college degree); **US Investing Championship** winner 1997
  (**155%**) and 2021 (**334.8%**, a record). Books: *Trade Like a Stock Market Wizard* (2013),
  *Think & Trade Like a Champion* (2017). Featured in *Stock Market Wizards* (Schwager, 2001).
- **[Uncertain]** Claimed ~220% annualised return 1994–2000 (self-reported, said audited).
**Trend Template (all must be true for a Stage 2 candidate)**
```
1. close > SMA150 and close > SMA200
2. SMA150 > SMA200
3. SMA200 rising for ≥ 1 month (preferably 4–5 months)        # SMA200_t > SMA200_{t−21}
4. SMA50 > SMA150 and SMA50 > SMA200
5. close > SMA50
6. close ≥ 1.30 × 52-week low   (at least 30% above)
7. close ≥ 0.75 × 52-week high  (within 25% of high)
8. Relative Strength rank ≥ 70 (preferably 80–90s)
```
**VCP (Volatility Contraction Pattern)**: a base with 2–6 pullbacks, each **smaller** than the
previous (e.g., 25% → 15% → 8% → 4%), with **volume drying up** on the last contraction; buy
when price breaks the pivot (top of last contraction) on rising volume.
**Risk rules**
- Maximum stop **10%**, aim for average loss **~5–6%**; average gain should be **≥ 2–3×** average loss.
- Risk **1.25–2.5%** of equity per trade; concentrate in 4–6 positions at most ~20–25% each
  when trading well, scale down after losses.
- Never let a good gain (e.g., > 2–3× risk) turn into a loss — raise stop to break-even.
- Sell into strength when the stock is extended (e.g., > 70% above 200-DMA, climax run) or on
  violation of the 50-day line with heavy volume.
**Planning/journaling**: post-analysis of every trade (avg gain/loss, batting average,
holding times); "pre-plan your trade: entry, stop, size, targets".

### Stan Weinstein — Stage Analysis
**Biography**
- **[Fact]** Technical analyst; publisher of *The Professional Tape Reader* newsletter (from 1970s);
  book *Secrets for Profiting in Bull and Bear Markets* (1988).
**Four stages (weekly chart, 30-week SMA)**
| Stage | Description | Action |
|---|---|---|
| 1 Basing | Price moves sideways around a flattening 30-wk MA after a decline | Watch, don't buy |
| 2 Advancing | Price breaks above base resistance and 30-wk MA turns up | **Buy** (best: on breakout) |
| 3 Top | Price whipsaws around a flattening MA after an advance | Take profits / tighten stops |
| 4 Declining | Price breaks below support and MA turns down | **Sell / short**, never buy |
**Buy rules (code-ready)**
```
weekly_close > base_resistance (highest close of base, base ≥ 8–10 weeks)
and weekly_close > SMA30w and SMA30w slope ≥ 0
and breakout_week_volume ≥ 2 × avg_volume_prior_4w
and Mansfield RS (stock/index vs its 52-wk MA) crossing above 0
and market/sector also in Stage 2
stop: below the base low / last significant low; trail: below SMA30w (weekly close) or rising lows
```
**Psychology**: "Don't buy a stock in Stage 4 because it looks cheap."

## Formulas / examples (INR)
```
RS_rank (IBD-style, 0–99) = percentile of weighted return: 0.4×r_3m + 0.2×r_6m + 0.2×r_9m + 0.2×r_12m
Mansfield RS = ((stock/index) / SMA52w(stock/index) − 1) × 100
position_size_shares = floor(risk_pct × equity / (entry − stop))
```
Example (Minervini on an NSE stock): equity ₹10,00,000, risk 1.25% = ₹12,500; pivot entry
₹1,200, stop ₹1,128 (6%) → size = 12,500 / 72 = **173 shares** (₹2,07,600 ≈ 21% of equity).
Example (O'Neil): buy ₹500 breakout; stop ₹462.50 (−7.5%); target zone ₹600–625 (+20–25%).

## How to use it in trading/investing
- **[Strategy]** Use the Trend Template as a **filter** on Nifty 500 and a VCP/base detector
  for timing; O'Neil's market-direction rules as a regime switch.
- **[Opinion]** These systems need liquid leaders; in India apply to stocks with ≥ ₹10 cr daily
  turnover to limit slippage, and check circuit limits.
- Validate thresholds on Indian data — see [strategy comparison](../05-technical-analysis/strategy-comparison.md).

## Common mistakes
- Buying extended stocks (> 5–10% past pivot).
- Ignoring market direction (most breakouts fail in corrections).
- Widening the 7–8% stop "just this once".

## Sources
- O'Neil, W. *How to Make Money in Stocks* (4th ed., 2009)
- Investor's Business Daily — CAN SLIM overview: https://www.investors.com/ibd-university/can-slim/
- Minervini, M. *Trade Like a Stock Market Wizard* (2013); *Think & Trade Like a Champion* (2017)
- Business Wire — 2021 US Investing Championship winners, Minervini record: https://www.businesswire.com/news/home/20220124005241/en/2021-United-States-Investing-Championship-Winners-%E2%80%94-Minervini-Smashes-Record
- Complete Trader's Edge — US Investing Championship records: https://completetradersedge.com/us-investing-championship/
- Weinstein, S. *Secrets for Profiting in Bull and Bear Markets* (1988)
- Schwager, J. *Stock Market Wizards* (2001)
