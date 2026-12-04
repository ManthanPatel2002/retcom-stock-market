# Long-Term Investing Playbook (1–10+ years)

## Summary
Long-term suggestions are about **owning good businesses at sensible prices, sized within a
diversified portfolio, and selling only for clear reasons**. Returns come from earnings growth,
dividends and (sometimes) re-rating. Taxes and costs are low (LTCG 12.5% above ₹1.25 lakh a
year). The engine's job is to (1) **filter out** bad companies (governance, accounting,
leverage), (2) **rank** the rest on quality, growth, valuation and momentum, (3) **decide price**
(a margin of safety against a valuation range), (4) **size and stage** entries within the
user's allocation, and (5) **monitor the thesis** and apply sell rules. Inputs:
[company analysis method](../12-company-analysis/analysis-method.md),
[screening checklist](../03-fundamental-analysis/screening-checklist.md),
[earnings quality](../03-fundamental-analysis/earnings-quality-red-flags.md),
[valuation](../03-fundamental-analysis/valuation-methods.md),
[factors](../17-quant/factor-investing-india.md),
[allocation](../16-risk-and-portfolio/portfolio-allocation.md). **[Fact]** Personalised
allocation advice falls under SEBI IA rules ([compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md)).

## Detailed explanation

### 1. Pipeline
```
Stage 0  red-flag screen (exclude High flags, ≥ 3 Medium, Beneish/Altman alerts → manual)
Stage 1  hard filters (screening checklist): mcap ≥ ₹2,000 cr, 5-yr data, positive CFO in ≥ 4 of 5 years,
         non-financials net debt/EBITDA ≤ 2.5, financials: sector rules (ROA, GNPA, CET1)
Stage 2  quality score (ROCE/ROE level and stability, CFO/PAT, margin stability, moat evidence, management)
Stage 3  growth (revenue/EPS 5-yr CAGR, reinvestment rate × ROIC, sector runway — sector guides)
Stage 4  valuation: fair-value range from 2+ methods (DCF/reverse DCF, multiples vs history & peers, sector method)
Stage 5  timing (optional): price > 200-DMA or within 25% of 52-week high; avoids "falling knives"
Stage 6  portfolio fit: sector limits, correlation, user's allocation and goal horizon
```

### 2. Buy decision **[Strategy]**
```
fair_value_low/mid/high from sensitivity table
margin_of_safety = (fair_value_mid − price) / fair_value_mid
buy zone       : price ≤ fair_value_mid × (1 − MoS_required)
MoS_required   : 15% (high-quality compounders, stable) ; 25–30% (cyclicals, mid/small caps) ; 40% (turnarounds)
if quality top-decile but MoS < required: "accumulate slowly" (SIP into the stock) or watchlist alert at buy-zone price
```

### 3. Position sizing and staging
| Conviction tier | Initial weight | Max weight (at cost) | Staging |
|---|---|---|---|
| A (top quality, MoS met) | 6–8% | 10% | 50% now, 25% on next results confirming thesis, 25% on a −10% dip or breakout |
| B | 3–5% | 7% | 2–3 tranches |
| C (cyclical/turnaround) | 2–3% | 4% | Only in buy zone |
Single stock ≤ 10%, sector ≤ 25%, small caps ≤ 30% of equity in total **[Strategy]**.

### 4. Thesis record and monitoring
Each holding stores a **thesis**: 3–5 measurable KPIs with expected ranges (e.g. "revenue growth
≥ 12%, EBITDA margin ≥ 18%, net debt/EBITDA ≤ 1, ROCE ≥ 20%"). After each quarterly result:
```
kpi_status = within / below range ; two consecutive "below" on core KPIs → thesis review
new red flag (auditor, pledge, RPT, SEBI action) → immediate review
```

### 5. Sell rules (any one triggers a sell/trim recommendation)
1. **Thesis break**: core KPIs below range for 2+ quarters with no credible explanation, or moat erosion.
2. **Governance/accounting red flag** (High severity): exit, without waiting for price.
3. **Extreme valuation**: price > fair_value_high × 1.3, or P/E above the 95th percentile of its own
   10-year history with decelerating growth → trim to the base weight.
4. **Better opportunity**: a candidate with clearly higher expected return (score gap > threshold)
   when the portfolio is full; consider tax (LTCG vs STCG timing).
5. **Position too large**: weight > max weight → trim (rebalancing).
**Not sell reasons by themselves**: a price fall without thesis change, market-wide crashes
(these are usually adding opportunities if liquidity and allocation allow).
Optional risk rule for cyclicals and small caps: exit on a monthly close below the 20-month SMA
**[Strategy — test]**.

### 6. Market valuation regime (tactical tilt)
```
Nifty PE percentile (10-yr, trailing) ; earnings-yield − 10Y G-sec spread ; market-cap/GDP
cheap (PE pct < 20, spread > 0)     → equity allocation +5–10 pts, lump-sum OK
normal                              → SIP/stagger
expensive (PE pct > 80, spread < −2) → equity −5–10 pts, stricter MoS, STP for new money
```

## Formulas / examples (INR)
Company: FY26 EPS ₹48, 5-year EPS CAGR 16%, ROCE 26%, CFO/PAT 1.05, net cash, no red flags. Fair value:
DCF mid ₹1,250 (range ₹1,050–₹1,500); P/E method 25× FY28E EPS ₹64 = ₹1,600 discounted 2 years at 13% →
₹1,253. Mid ≈ ₹1,250. Price ₹1,020 → MoS = 18.4% ≥ 15% (tier A) → **buy zone**. User's equity
portfolio ₹15,00,000 → 7% = ₹1,05,000 → first tranche 50% = ₹52,500 (51 shares). Thesis KPIs:
revenue growth ≥ 13%, EBITDA margin ≥ 21%, ROCE ≥ 22%, net cash.

## How to use it in trading/investing
- Present long-term ideas as a **watchlist with buy zones**, not "buy now" calls, unless the price is
  in the zone.
- Quarterly results → automatic thesis check → plain-language update to the user.
- Show expected holding period (years), dividend yield and tax treatment.

## Common mistakes
- Buying great companies at any price.
- Selling winners early because "it went up a lot" (check valuation and thesis instead).
- Holding losers because of the purchase price (anchoring) after the thesis broke.
- Over-diversifying into 50+ stocks, or concentrating in one sector.

## Sources
- Graham, B. *The Intelligent Investor* (margin of safety); Fisher, P. *Common Stocks and Uncommon Profits* (when to sell).
- Mauboussin, M. & Rappaport, A. *Expectations Investing* (2001/2021) — reverse DCF.
- NSE Indices — Nifty P/E, P/B, dividend yield history: https://www.niftyindices.com/reports/historical-data
- SEBI (Investment Advisers) Regulations, 2013: https://www.sebi.gov.in/legal/regulations/
- Knowledge-base files linked above.
