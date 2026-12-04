# Key Financial Ratios (with code-ready formulas)

## Summary
Ratios turn raw statements into comparable numbers. Five groups: **valuation** (P/E, P/B,
EV/EBITDA, PEG, dividend yield), **profitability** (margins, ROE, ROCE, ROA),
**leverage/solvency** (D/E, interest coverage), **liquidity** (current, quick), and
**efficiency** (asset turnover, working-capital days). Compare ratios **within the same
sector** and **over time** — no ratio is good or bad in isolation.

## Detailed explanation and formulas

Conventions: amounts in ₹ crore; "avg" = (opening + closing)/2; TTM = trailing twelve months;
shares = weighted average diluted shares unless stated. Handle zero/negative denominators
explicitly (return `None` / "N.M.").

### A. Per-share
```
EPS  = (PAT_attributable_to_owners − preference_dividends) / weighted_avg_shares
DPS  = total_dividend / shares
BVPS = equity_attributable_to_owners / shares_outstanding
CFPS = CFO / shares
```

### B. Valuation
| Ratio | Formula | Notes |
|---|---|---|
| **P/E** | `price / EPS_TTM`  (= mcap / PAT_TTM) | Undefined if EPS ≤ 0. Forward P/E uses estimated EPS |
| **Earnings yield** | `EPS / price * 100` | Inverse of P/E; works with negatives |
| **P/B** | `price / BVPS` | Key for banks/financials |
| **P/S** | `mcap / revenue_TTM` | Loss-making/early companies |
| **EV** | `mcap + total_debt + minority_interest + preference_capital − cash − liquid_investments` | |
| **EV/EBITDA** | `EV / EBITDA_TTM` | Capital-structure neutral |
| **EV/Sales** | `EV / revenue_TTM` | |
| **PEG** | `P/E / (EPS growth % per year)` | Growth as a number (20% → 20). Use 3–5 yr forward or historical CAGR. Undefined if growth ≤ 0 |
| **Dividend yield** | `DPS_TTM / price * 100` | |
| **Payout ratio** | `dividends / PAT * 100` | |
| **P/FCF** | `mcap / FCF` | Undefined if FCF ≤ 0 |
| **FCF yield** | `FCF_TTM / mcap * 100` (or `FCFF / EV * 100`) | Works with negative FCF; compare with 10-yr G-sec yield |
| **Price-to-cash-flow (P/CF)** | `mcap / CFO_TTM` | Uses operating cash flow (before capex); less easy to manipulate than P/E |
| **Market cap** | `price * shares_outstanding` | |

### C. Profitability
| Ratio | Formula |
|---|---|
| Gross margin | `(revenue − COGS) / revenue * 100` |
| EBITDA (operating) margin | `EBITDA / revenue * 100` |
| EBIT margin | `EBIT / revenue * 100` |
| Net profit margin (NPM) | `PAT / revenue * 100` |
| **ROE** | `PAT / avg_shareholders_equity * 100` |
| **ROCE** | `EBIT / avg_capital_employed * 100`, where `capital_employed = total_assets − current_liabilities` (= equity + non-current liabilities) or `equity + total_debt − cash` (variant — state which) |
| ROA | `PAT / avg_total_assets * 100` |
| ROIC | `NOPAT / avg_invested_capital * 100`; `NOPAT = EBIT * (1 − tax_rate)`; `invested_capital = equity + debt − cash − non-operating assets` |

**DuPont (3-step)**
```
ROE = (PAT/Revenue) × (Revenue/Avg Assets) × (Avg Assets/Avg Equity)
    = net margin × asset turnover × equity multiplier
```
5-step: `ROE = (PAT/PBT) × (PBT/EBIT) × (EBIT/Revenue) × (Revenue/Assets) × (Assets/Equity)`
(tax burden × interest burden × EBIT margin × asset turnover × leverage).

### D. Leverage / solvency
| Ratio | Formula | Typical comfort **[Opinion]** |
|---|---|---|
| **Debt/Equity** | `total_borrowings / equity` (include lease liabilities optionally) | < 1 for non-financials; < 0.5 conservative |
| Net debt/EBITDA | `(debt − cash) / EBITDA` | < 2–3 |
| **Interest coverage** | `EBIT / interest_expense` | > 3–5 |
| Debt service coverage | `(PAT + depreciation + interest) / (interest + principal_repayment)` | > 1.5 |
| Promoter pledge % | `pledged_promoter_shares / promoter_shares * 100` | low/zero |

### E. Liquidity
| Ratio | Formula |
|---|---|
| Current ratio | `current_assets / current_liabilities` |
| Quick ratio | `(current_assets − inventories − prepaid) / current_liabilities` |
| Cash ratio | `(cash + liquid_investments) / current_liabilities` |

### F. Efficiency (working capital)
```
asset_turnover     = revenue / avg_total_assets
fixed_asset_turnover = revenue / avg_net_PPE
inventory_days     = avg_inventory / COGS * 365
receivable_days (DSO) = avg_trade_receivables / revenue * 365
payable_days (DPO)    = avg_trade_payables / COGS * 365       (some use purchases)
cash_conversion_cycle = inventory_days + receivable_days − payable_days
inventory_turnover   = COGS / avg_inventory          # = 365 / inventory_days
receivables_turnover = revenue / avg_trade_receivables
payables_turnover    = COGS / avg_trade_payables     # = 365 / payable_days
# edge cases: average balance = 0 → turnover undefined (service companies with no inventory: skip);
# negative CCC (e.g., retailers, FMCG) means suppliers fund the business — a strength, not an error
working_capital_turnover = revenue / avg_net_working_capital
```

### G. Growth
```
CAGR = (end_value / start_value) ** (1 / years) − 1        # undefined if start ≤ 0 or end < 0
```

### H. Banking / NBFC-specific
```
NIM = net_interest_income / avg_interest_earning_assets * 100
GNPA% = gross_NPA / gross_advances * 100 ; NNPA% = net_NPA / net_advances * 100
PCR (provision coverage) = provisions_held / gross_NPA * 100
CASA ratio = (current + savings deposits) / total_deposits * 100
cost_to_income = operating_expenses / (NII + other_income) * 100
credit_cost = provisions_for_loans / avg_advances * 100
CAR / CRAR = capital / risk_weighted_assets * 100   (regulatory minimums set by RBI)
P/ABV = price / adjusted_book_value_per_share  (book minus net NPAs)
```

### I. Extended quality and capital-efficiency ratios
| Ratio | Formula (code-ready) | Use / threshold **[Strategy]** |
|---|---|---|
| **DuPont 5-step** | `ROE = (PAT/PBT) × (PBT/EBIT) × (EBIT/Sales) × (Sales/Assets) × (Assets/Equity)` = tax burden × interest burden × EBIT margin × asset turnover × leverage | Find what drives ROE; leverage-driven ROE is lower quality |
| **Incremental ROIC** | `ΔNOPAT(3y) / ΔInvested capital(3y)` | > cost of capital = growth creates value |
| **Reinvestment rate** | `(capex − depreciation + ΔNWC) / NOPAT` | With ROIC gives growth: `g ≈ reinvestment_rate × ROIC` |
| **Sustainable growth** | `g = ROE × (1 − payout)` | Max growth without new equity or more leverage |
| **Capex intensity** | `capex / revenue` | Asset-light < 5%; heavy industry 10–20% |
| **Fixed-asset turnover** | `revenue / avg net PPE` | Higher = asset-light; falling = idle capacity |
| **FCF margin** | `(CFO − capex) / revenue` | Consistently > 8–10% is strong |
| **FCF conversion** | `FCF / PAT` (3–5-yr sums) | > 0.8 good |
| **Net debt / EBITDA** | `(debt + lease liab − cash) / EBITDA` | < 1 comfortable, > 3 risky (non-financials) |
| **Debt service coverage (DSCR)** | `(PAT + dep + interest) / (interest + principal due)` | > 1.5 |
| **Working-capital turnover** | `revenue / avg (CA − cash − CL excluding short-term debt)` | Track the trend |
| **Gross margin stability** | `stdev(gross margin, 5–10y)` | Low = pricing power |
| **Operating leverage (DOL)** | `%ΔEBIT / %ΔRevenue` | See [break-even](break-even-analysis.md) |
| **Earnings quality** | CFO/PAT, accruals, scores | See [earnings quality](earnings-quality-red-flags.md) |

**5-step DuPont example (₹ crore)**: Sales 1,000, EBIT 160, PBT 150, PAT 112.5, avg assets 1,050,
avg equity 750 → 0.75 × 0.9375 × 0.16 × 0.952 × 1.40 = **15.0% ROE**. If ROE rises next year only
because leverage goes from 1.40 to 1.80 (with the other terms flat), ROE = 19.3%, but the
quality of that ROE is lower.

## Worked example (INR)
XYZ Ltd: price ₹500, shares 10 crore → mcap ₹5,000 cr. PAT ₹250 cr → EPS ₹25 → **P/E 20**.
Equity: opening 1,100, closing 1,300 → avg 1,200 → **ROE 20.8%**. EBIT 360, capital employed
avg 1,600 → **ROCE 22.5%**. Debt 400 → **D/E 0.31**. Interest 40 → **coverage 9×**.
EPS growth 5-yr CAGR 18% → **PEG 1.11**. DPS ₹6 → **yield 1.2%**. Cash 150 →
EV = 5,000 + 400 − 150 = 5,250; EBITDA 450 → **EV/EBITDA 11.7**.

## How to use it in trading/investing
- **[Strategy]** Quality screen often used in India: ROCE > 15% for 5 years, D/E < 0.5,
  CFO/PAT > 0.8, sales and profit CAGR > 10–15%, promoter pledge ≈ 0. See
  [screening checklist](screening-checklist.md).
- **[Strategy]** Valuation relative to the company's own 5–10-year median P/E and to peers.
- **[Opinion]** PEG < 1 is Peter Lynch's rule of thumb for "growth at a reasonable price".
- Banks: use P/B, ROA (> 1% good), GNPA trends; not P/E alone.

## Common mistakes
- Comparing P/E across sectors (IT vs PSU banks vs cyclicals).
- Low P/E in cyclicals at **peak** earnings = often expensive (buy cyclicals at high P/E, at trough earnings).
- High ROE from high leverage (check DuPont).
- Using period-end instead of average balances (distorts fast-growing companies).
- PEG with negative or one-year-spike growth.

## Sources
- Koller, T., Goedhart, M., Wessels, D. *Valuation* (McKinsey, 7th ed., 2020) — ROIC, reinvestment and growth.
- CFA Institute — Financial ratio analysis (curriculum): https://www.cfainstitute.org/
- Zerodha Varsity — Financial ratios (Fundamental Analysis): https://zerodha.com/varsity/chapter/the-financial-ratio-analysis/
- Investopedia — ROCE: https://www.investopedia.com/terms/r/roce.asp
- Investopedia — DuPont analysis: https://www.investopedia.com/terms/d/dupontanalysis.asp
- Investopedia — PEG ratio: https://www.investopedia.com/terms/p/pegratio.asp
- RBI — Financial Stability Report (bank ratios definitions): https://www.rbi.org.in/Scripts/FsReports.aspx
- Screener.in — ratio definitions (popular Indian screener): https://www.screener.in/
