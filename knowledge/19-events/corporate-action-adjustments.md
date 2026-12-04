# Corporate-Action Adjustments — Clean Price Data, F&O Adjustments, Price Reactions

## Summary
Corporate actions change the share count or pay out value, so raw price history shows
**fake jumps** on ex-dates: a 1:1 bonus looks like a 50% crash. Indicators, backtests,
52-week highs and stops break unless history is **back-adjusted** with a cumulative factor.
Exchanges also adjust **F&O contracts** (strike, lot size) for splits, bonuses, rights and
**extraordinary dividends**. In India's T+1 settlement, the **ex-date equals the record
date**. Basic formulas (split/bonus factor, dividend ratio, TERP) are in
[corporate actions](../01-history-and-basics/corporate-actions.md). This file gives the full
adjustment algorithm, demerger handling, F&O rules and what is known about price reactions.

## Detailed explanation

### 1. Price-adjustment factors (multiply prices BEFORE the ex-date by F; divide volumes by F)
| Action | Factor F (price multiplier) | Notes |
|---|---|---|
| Split old FV → new FV | `new_FV / old_FV` (e.g. 10 → 2: 0.2) | |
| Bonus a:b (a new per b held) | `b / (a + b)` (1:1 → 0.5) | |
| Rights (N_new per N_old at P_issue) | `TERP / P_cum`, TERP = (N_old·P_cum + N_new·P_issue)/(N_old + N_new) | P_cum = close before ex-date |
| Dividend D (all, for total-return series) | `(P_cum − D) / P_cum` | Price-only series often adjust only "special" dividends |
| Demerger | `(P_cum − value_of_demerged_entity_per_share) / P_cum`; value from the special pre-open price discovery on ex-date | NSE runs a special pre-open for the parent on the ex-date |
| Consolidation (reverse split) | `new_FV / old_FV` (> 1) | |
| Merger (target delisted) | Series ends; map holders to acquirer shares × swap ratio | Keep the delisted series (survivorship) |
```
cum_factor(date d) = Π F_k over all actions with ex_date > d
adj_price(d) = raw_price(d) × cum_factor(d) ; adj_volume(d) = raw_volume(d) / cum_factor(d)
store raw + factors (never overwrite raw); recompute adjusted series when a new action arrives
```

### 2. F&O contract adjustment (exchange method) **[Fact; thresholds Changes often]**
- For splits, bonuses, rights, mergers/demergers: `new_strike = old_strike × F`,
  `new_lot = old_lot / F` (rounded per the exchange method), so position value stays the same.
- Dividends: only **extraordinary dividends** are adjusted (strike reduced by the dividend).
  Threshold: dividends at or above **2% of the stock's market value** (closing price on the day
  before the ex-date announcement) are "extraordinary" and the strike is reduced by the full
  dividend **[Fact — NSE corporate-action adjustment page; SEBI lowered the threshold from 5% to 2%
  effective 29 Jun 2022 (as reported by brokers; checked Dec 2026)]**. Lot size is unchanged. Ordinary dividends are not adjusted, so call holders lose
  and put holders gain on the ex-date.
- Adjusted contracts can have odd strikes and lots. Option chain data must carry both.

### 3. Ex-date mechanics in T+1
**[Fact]** With T+1 settlement (fully from 27 Jan 2023), buying on the day before the
ex-date/record date gives entitlement. The ex-date is the record date. On the ex-date the
exchange adjusts the base price for the price band (for example, previous close minus the
dividend, or divided by the bonus factor).

### 4. Price reactions (evidence) **[Opinion/Evidence — magnitudes vary]**
| Action | Announcement effect | Ex-date / after |
|---|---|---|
| Dividend increase | Positive (signalling) | Price drops by ≈ dividend × drop-ratio; drop ratio often < 1 due to taxes |
| Split / bonus | Positive announcement returns in many studies (US: Ikenberry et al.; India: several event studies) | Liquidity/retail effect; some post-split drift reported in US data |
| Buyback (tender) | Positive; tender price premium | Price tends to drift toward the tender price; arbitrage limited by acceptance ratio |
| Buyback (open market) | Weaker signal (completion not guaranteed) | — |
| Rights issue | Often negative (dilution, need for capital) | Ex-rights adjustment |
| Demerger | Often positive (sum-of-parts unlocking) | Spun-off entity often volatile after listing |
| QIP / preferential | Mixed (use of funds matters) | See [block/bulk](../18-market-microstructure/block-bulk-and-special-windows.md) |

### 5. Dividend-capture warning
`expected_gain = D − (P_cum − P_ex) − costs − tax(D at slab)`. With drop ratio ≈ 1 and dividends
taxed at the slab rate (plus TDS above ₹10,000), dividend capture is usually negative after tax.
**[Fact]** Under the old Sec 94(7), losses from buying within 3 months before and selling within
3 months after a record date were disallowed to the extent of the dividend (check the 2025 Act
equivalent).

## Formulas / examples (INR)
**Bonus + split history**: stock had a 1:1 bonus (F = 0.5) on 10 Mar 2024 and a 10 → 2 split
(F = 0.2) on 5 Aug 2025. A raw close of ₹2,400 on 1 Jan 2024 → cum_factor = 0.5 × 0.2 = 0.1 →
adjusted ₹240. A raw close of ₹1,300 on 1 Jun 2025 → factor 0.2 → ₹260 (an uptrend, not a crash).

**F&O adjustment for the 1:1 bonus**: 1,500 CE, lot 500 → new strike 750, new lot 1,000.

**Rights**: P_cum ₹200, 1 right for 4 at ₹150 → TERP ₹190 → F = 0.95 → all earlier prices × 0.95.

## How to use it in trading/investing
- Data pipeline step 1: corporate-action table (NSE/BSE corporate actions + exchange F&O
  adjustment circulars) → factors → adjusted series. Indicators always use the adjusted series.
  Order prices use raw live prices.
- Stops and targets of open positions must be adjusted on ex-dates (multiply by F, quantity ÷ F).
- Event filter: an extraordinary dividend or demerger inside an option position's life →
  check the strike adjustment before suggesting.

## Common mistakes
- Using unadjusted data, so bonus/split days look like crashes and fire sell signals.
- Adjusting for ordinary dividends in one series and not another (mixing price and total-return).
- Overwriting raw prices: later corrections become impossible.
- Assuming option strikes are untouched by large special dividends.

## Sources
- NSE — Equity derivatives corporate-action adjustments: https://www.nseindia.com/static/products-services/equity-derivatives-corporate-actions-adjustments
- Zerodha support — Impact of corporate actions on F&O (2% rule): https://support.zerodha.com/category/trading-and-markets/trading-faqs/f-otrading/articles/adjustment-f-o-contracts
- NSE — Corporate actions data and F&O adjustment circulars: https://www.nseindia.com/companies-listing/corporate-filings-actions
- SEBI circular — Adjustment of F&O contracts for corporate actions (CIR/DNPD, and later revisions): https://www.sebi.gov.in/legal/circulars/
- SEBI — T+1 settlement (full implementation 27 Jan 2023): https://www.sebi.gov.in/
- Ikenberry, D., Rankine, G., Stice, E. (1996), "What Do Stock Splits Really Signal?", *JFQA* 31(3).
- Elton, E. & Gruber, M. (1970), "Marginal Stockholder Tax Rates and the Clientele Effect", *REStat* 52(1) — ex-dividend drop ratio.
- CRSP — methodology for cumulative price adjustment factors: https://www.crsp.org/
