# Sector and Industry Analysis

## Summary
A good company in a bad industry usually struggles. Sector analysis studies **demand
drivers, industry structure (competition), cycle stage, regulation and key metrics**
specific to each industry. Tools: **Porter's Five Forces**, value-chain analysis, sector
rotation over the economic cycle, and **relative strength** of sector indices.
Each Indian sector has its own KPIs (e.g., NIM for banks, realisation/tonne for cement).

## Detailed explanation

### Porter's Five Forces
1. Rivalry among existing competitors.
2. Threat of new entrants (capital needs, licences, brand).
3. Bargaining power of suppliers.
4. Bargaining power of buyers.
5. Threat of substitutes.
Fewer, weaker forces → higher sustainable returns.

### Industry structure measures
```
market_share_i = revenue_i / Σ revenue_industry
HHI (Herfindahl-Hirschman Index) = Σ (market_share_i × 100)²      # 0–10,000
CR4 = sum of top-4 market shares
```
**[Fact]** HHI > 2,500 is "highly concentrated" in US DoJ/FTC guidelines (thresholds
revised in 2023 to > 1,800). Example: shares 40%, 30%, 20%, 10% → HHI = 1,600+900+400+100 = **3,000**.

### Sector types and cycle behaviour
| Type | Sectors (India) | Behaviour |
|---|---|---|
| Defensive | FMCG, pharma, utilities (power), telecom | Stable earnings, lower beta |
| Cyclical | Metals, cement, autos, capital goods, real estate, chemicals | Earnings swing with economy, commodity prices |
| Rate-sensitive | Banks, NBFCs, real estate, autos | React to RBI policy |
| Export-oriented | IT services, pharma, specialty chemicals, textiles | USD-INR, global demand |
| Government/policy-driven | Defence, railways, PSU banks, infrastructure | Budgets, orders, policy |
| Commodity | Oil & gas, metals, sugar | Global prices, government pricing |

### Sector rotation (classic model) **[Opinion — tendencies]**
| Economic phase | Typically leading sectors |
|---|---|
| Early recovery | Banks/financials, autos, real estate, consumer discretionary |
| Mid expansion | Capital goods, industrials, IT, materials |
| Late expansion | Energy, metals, commodities |
| Slowdown/recession | FMCG, pharma, utilities |

### Key sector KPIs (India)
| Sector | KPIs |
|---|---|
| Banks | NIM, CASA, GNPA/NNPA, PCR, credit cost, loan growth, CRAR, ROA |
| NBFC | AUM growth, spread, cost of funds, GS3/NS3, ALM mismatch |
| IT services | Constant-currency growth, deal wins (TCV), attrition, utilisation, EBIT margin |
| Pharma | US FDA observations (Form 483, warning letters), ANDA pipeline, domestic formulation growth |
| FMCG | Volume growth, rural vs urban, gross margin, ad spend |
| Auto | Monthly volumes, EBITDA/vehicle, inventory days at dealers, EV mix |
| Cement | Capacity utilisation, realisation/tonne, cost/tonne, EBITDA/tonne |
| Metals | Spreads (steel price − coking coal − iron ore), EBITDA/tonne, net debt |
| Telecom | ARPU, subscribers, churn, capex intensity |
| Real estate | Pre-sales (bookings), collections, launches, unsold inventory |
| Retail | Same-store sales growth (SSSG), revenue/sq ft, store additions |
| Insurance | VNB margin, APE growth, persistency, combined ratio (general) |
| Capital goods / infra / defence | Order inflow, order book / revenue (book-to-bill), execution |
| Power/utilities | PLF, regulated ROE, capacity additions |

## Formulas / examples (INR)
```
relative_strength_sector = (sector_index / nifty50) normalised to 100 at start date
rs_momentum_n = sector_return_n − nifty_return_n            # n = 3m, 6m
book_to_bill = order_inflow / revenue ;  order_book_cover_years = order_book / annual_revenue
ebitda_per_tonne = EBITDA / volume_tonnes
```
Example: Capital goods company order book ₹12,000 cr, revenue ₹4,000 cr → **3 years** of
visibility.

## How to use it in trading/investing
- **[Strategy]** Top-down: macro → strongest 2–3 sectors by 3/6-month relative strength →
  strongest stocks inside them (leaders). Commonly used by momentum traders.
- **[Strategy]** Bottom-up investors still check sector cycle to avoid buying cyclicals at
  peak margins.
- Sector-specific feature sets will make AI models much better than generic ratios.

## Common mistakes
- Using the same ratios for banks and manufacturers.
- Extrapolating peak-cycle margins in cyclicals.
- Ignoring regulation (pricing controls in pharma — NPPA; fuel pricing for OMCs).

## Sources
- Porter, M. "The Five Competitive Forces That Shape Strategy", *Harvard Business Review* (2008): https://hbr.org/2008/01/the-five-competitive-forces-that-shape-strategy
- US DoJ/FTC Merger Guidelines 2023 (HHI thresholds): https://www.justice.gov/atr/2023-merger-guidelines
- NSE Indices — Sectoral indices: https://www.niftyindices.com/indices/equity/sectoral-indices
- IBEF (India Brand Equity Foundation) sector reports: https://www.ibef.org/industry
- RBI — Financial Stability Report (banking sector data): https://www.rbi.org.in/Scripts/FsReports.aspx
- Fidelity — Business cycle approach to sector investing: https://www.fidelity.com/learning-center/trading-investing/markets-sectors/business-cycle-sector-rotation
