# Sector Guide — Consumer Internet (E-commerce, Quick Commerce, Fintech Platforms), Hotels, QSR, Media & Entertainment

## Summary
These consumer-facing sectors are judged on **unit economics** more than on reported profit.
**Internet platforms** (food delivery, quick commerce, e-commerce, online travel, insurance and
payment platforms) grow fast, often with losses at first. The questions are **take rate**,
**contribution margin per order**, **customer acquisition cost vs lifetime value**, and **cash burn
vs cash on hand**. **Hotels** run on occupancy and room rates (RevPAR) with high operating leverage.
**QSR** (quick-service restaurants) runs on same-store sales growth and store expansion. **Media**
depends on advertising cycles and subscriptions; **multiplexes** on footfalls, ticket prices and
food spend. Many platform stocks listed in 2021–2024 at high valuations, so **valuation and dilution
(ESOPs)** are central risks. Basic quick reference rows for hotels and media also sit in
[power, telecom and services](power-telecom-and-services.md); software and IT platforms in
[IT services](it-services.md).

## Detailed explanation

### 1. Platform unit economics (code-ready definitions)
| Metric | Formula / meaning |
|---|---|
| GOV / GMV | Gross order value — total value of orders through the platform (before discounts/returns, definitions vary by company) |
| Take rate | `platform_revenue / GOV` |
| AOV | Average order value = `GOV / orders` |
| Contribution margin | `(revenue − delivery cost − discounts − payment gateway − variable marketing) / GOV` |
| Adjusted EBITDA | EBITDA excluding ESOP cost (and sometimes lease rent) — **always also check reported EBITDA** |
| CAC | `marketing_spend_for_new_users / new_users` |
| LTV | `avg_contribution_per_user_per_year × expected_years_retained` |
| LTV/CAC | > 3 is a common health rule **[Opinion]** |
| Monthly transacting users (MTU) and frequency | Engagement |
| Dark-store count, throughput per store (quick commerce) | Capacity and utilisation |
| Cash runway | `cash_and_liquid_investments / quarterly_cash_burn` (quarters) |

**[Fact]** Companies report "adjusted" metrics with their own definitions; compare peers only after
converting to the same base. ESOP cost is a real cost — shares are issued to employees, diluting holders.

### 2. Hotels
| KPI | Formula |
|---|---|
| Occupancy | `rooms_sold / rooms_available` |
| ARR (average room rate) | `room_revenue / rooms_sold` |
| RevPAR | `room_revenue / rooms_available = occupancy × ARR` |
| Mix | Owned vs managed/franchised (asset-light fees) |
Drivers: business travel, weddings/MICE, foreign tourist arrivals, supply growth of new rooms (slow
in India), events. Seasonality: Q3–Q4 (Oct–Mar) strongest **[Fact]**.

### 3. QSR and restaurants
KPIs: **SSSG** (same-store sales growth), **ADS** (average daily sales per store), store additions,
gross margin (food inflation: milk, chicken, cheese, oil), delivery mix and aggregator commission.
Franchisee companies (operating global brands) pay royalties.

### 4. Media, entertainment, multiplexes
- TV broadcasting: ad revenue (follows FMCG ad spends and big events), subscription revenue,
  digital/OTT shift, sports rights costs.
- Multiplexes: footfalls, ATP (average ticket price), SPH (spend per head on food & beverage),
  occupancy, content pipeline (release calendar); OTT windows change risk.
- Music/content libraries: licensing income, streaming growth.

### 5. Valuation
- **[Strategy]** Loss-making platforms: EV/revenue or EV/GOV vs growth; path to positive
  contribution, then adjusted EBITDA, then FCF. Use a DCF only with explicit margin ramps and
  scenario ranges ([valuation](../03-fundamental-analysis/valuation-methods.md) §11).
- Hotels: EV/EBITDA on cycle-average RevPAR; asset-light fee models deserve higher multiples.
- QSR: EV/EBITDA (pre-Ind AS 116 and post — state which), store-level payback.

### 6. Red flags
- Growth bought with discounts (contribution margin falling as GOV rises).
- Repeated redefinition of KPIs; "adjusted" profits while cash burn continues.
- Large ESOP grants and pre-IPO investor lock-in expiries (supply overhang — see [IPO](../07-other-instruments/ipo-analysis.md)).
- Regulatory risk: FDI rules for e-commerce inventory models, RBI rules for payment/lending platforms,
  IRDAI for insurance platforms, competition-law cases.

## Formulas / examples (INR)
```
revpar = occupancy × ARR
dilution_from_esop_pct = new_esop_shares / shares_outstanding × 100
runway_quarters = liquid_cash / max(quarterly_burn, 1)      # if burn ≤ 0 → "self-funding"
```
Example (illustrative): quick-commerce GOV ₹8,000 cr in a quarter, take rate 19 % → revenue ₹1,520 cr;
contribution margin −1 % of GOV → −₹80 cr. Cash ₹6,000 cr, quarterly burn ₹900 cr → **runway ≈ 6.7 quarters**.
Hotel: occupancy 72 %, ARR ₹12,000 → **RevPAR ₹8,640**.

## How to use it in trading/investing
- **[Strategy]** Track the quarterly KPI sheet (GOV growth, take rate, contribution margin, adjusted
  EBITDA, cash). Upgrade the thesis only when contribution and cash flows improve together.
- Results reactions are large (IV crush and gap risk) — see [results playbook](../19-events/results-season-playbook.md).
- Watch lock-in expiry dates after IPOs.

## Common mistakes
- Comparing GOV of one company with GMV of another without checking definitions.
- Valuing on adjusted EBITDA that excludes recurring costs.
- Ignoring competitive intensity (new entrants with large funding can reset discounts).

## Sources
- Company shareholder letters and investor presentations (Eternal/Zomato, Swiggy, Nykaa, Indian Hotels, Jubilant FoodWorks, PVR INOX) on NSE/BSE.
- Ministry of Tourism — India Tourism Statistics: https://tourism.gov.in/
- DPIIT — FDI policy for e-commerce: https://dpiit.gov.in/
- Ind AS 116 (leases) — effect on EBITDA: https://www.mca.gov.in/
- Damodaran, A. *The Dark Side of Valuation* (2018) — valuing young and loss-making companies.
