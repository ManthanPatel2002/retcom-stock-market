# Company Analysis Method — End to End

## Summary
A repeatable **10-step method** to analyse any listed company, from "how does it make money"
to "what is it worth and what could go wrong". It ties together the detailed files in
[03-fundamental-analysis](../03-fundamental-analysis/) and adds scoring rules (Piotroski F-score,
Altman Z-score, red-flag checklist) so the output can be coded: each step produces **numbers,
yes/no checks and a short written thesis**. Steps: (1) business model, (2) revenue drivers and
dependencies, (3) industry and moat, (4) P&L, (5) balance sheet, (6) cash flow, (7) quarterly
trends, (8) ratios and scores, (9) management and governance, (10) valuation and decision —
with **red flags** checked throughout. Data needed: 10 years of annual statements, 12 quarters
of results, shareholding pattern, annual reports, concall transcripts (Indian companies:
BSE/NSE filings; global companies: 10-K/20-F/annual reports).

## Detailed explanation

### Step 1 — Business model: how does it earn money?
- What does it sell, to whom, how is it paid (one-time, recurring, subscription, commission, interest spread)?
- Segment split of revenue and EBIT (from segment reporting note).
- Unit economics: price × volume, take rate, spread (banks: NIM), utilisation (manufacturers).
- Output: one-paragraph "2-minute story" (Lynch) + revenue tree.

### Step 2 — Revenue drivers and dependencies
| Check | Examples |
|---|---|
| Volume vs price drivers | Cement: volume × realisation/t; IT: headcount × utilisation × billing rate |
| Customer concentration | Top client % of revenue (> 20% = risk) |
| Supplier/input dependency | Crude for paints, coal for power, chips for autos |
| Geography & currency | Export share; USD revenue (IT/pharma) |
| Regulation/government | Tariffs, PLI subsidies, price controls (pharma NLEM), licences |
| Cyclicality | GDP, rates, commodity cycle; see [sector analysis](../03-fundamental-analysis/sector-analysis.md) |
| Macro/commodity links | See [commodity linkages](../11-commodities/commodity-market-linkages.md), [global factors](../10-global-markets/global-factors-india.md) |

### Step 3 — Industry and moat
- Porter's five forces, market share trend, industry growth.
- Moat type (brand, network, switching cost, cost advantage, regulatory licence) and evidence:
  ROCE > cost of capital for 10 years, stable/increasing share ([moat](../03-fundamental-analysis/moat.md)).

### Step 4 — Profit & loss (10 years)
- Revenue CAGR (3/5/10 years), gross and EBITDA margin trend, operating leverage, other income share,
  exceptional items, effective tax rate, EPS growth vs PAT growth (dilution).

### Step 5 — Balance sheet
- Net debt/EBITDA, debt/equity, interest coverage, working capital (debtor, inventory, payable days),
  contingent liabilities, goodwill/intangibles, capital work in progress, related-party loans.

### Step 6 — Cash flow
- **CFO/EBITDA** (≥ 70–80% healthy), **CFO/PAT** (cumulative 5–10 years ≈ 1), FCF = CFO − capex,
  capex vs depreciation, dividends + buybacks vs FCF, equity raised.

### Step 7 — Quarterly trends (12 quarters)
- YoY revenue, EBITDA margin and PAT growth; management guidance vs delivery; seasonality
  ([quarterly results](../03-fundamental-analysis/quarterly-results.md)).

### Step 8 — Ratios and scores
- Ratios from [key-ratios](../03-fundamental-analysis/key-ratios.md) (ROE, ROCE, margins, turnover, leverage).
- **Piotroski F-score (0–9)**, **Altman Z''** (non-financials), **Beneish M-score**
  (manipulation; see [Satyam](../06-crises-and-cycles/satyam-2009.md)). Banks/NBFCs: GNPA/NNPA,
  PCR, CASA, NIM, CRAR, credit cost.

### Step 9 — Management and governance
- Promoter holding trend and **pledge %**, related-party transactions, auditor changes/qualifications,
  board independence, capital allocation history, guidance credibility, remuneration vs profit
  ([management quality](../03-fundamental-analysis/management-quality.md)).

### Step 10 — Valuation and decision
- Relative (P/E, EV/EBITDA, P/B vs history and peers), DCF / reverse DCF
  ([valuation methods](../03-fundamental-analysis/valuation-methods.md)), margin of safety,
  scenario table (bear/base/bull), catalysts, and what would prove the thesis wrong.

### Red-flag checklist (any 2+ → deep dive or reject)
1. CFO/PAT < 0.5 over 5 years (profits not turning into cash).
2. Debtor days rising > 20% while revenue growth slows.
3. Frequent "exceptional items" or changing accounting policies.
4. Auditor resignation / qualified opinion / change of auditor mid-term.
5. Promoter pledge > 25% of holding or rising.
6. Large related-party transactions or loans to promoter group.
7. Contingent liabilities > 25% of net worth.
8. Rising debt with falling interest coverage (< 2×).
9. Equity dilution > 5% per year without matching growth.
10. Capitalising expenses (CWIP never completing; intangible assets ballooning).
11. Cash rich + high debt at the same time (possible fake cash — Satyam pattern).
12. Big gap between reported growth and industry/peer growth without clear reason.
13. Beneish M > −1.78; Altman Z'' < 1.1.

## Formulas / examples (INR)
**Piotroski F-score** (1 point each; t = latest year)
```
F1 ROA_t > 0                       F2 CFO_t > 0
F3 ΔROA = ROA_t − ROA_{t−1} > 0     F4 CFO_t / assets > ROA_t  (accrual check)
F5 Δ(long-term debt/assets) < 0     F6 Δcurrent_ratio > 0
F7 no new shares issued in year t   F8 Δgross_margin > 0
F9 Δasset_turnover (sales/assets) > 0
F = Σ F1..F9   # 8–9 strong, 0–2 weak (Piotroski 2000)
```
**Altman Z'' (emerging-market / non-manufacturer version, 1995)**
```
X1 = working_capital / total_assets
X2 = retained_earnings / total_assets
X3 = EBIT / total_assets
X4 = book_equity / total_liabilities
Z'' = 3.25 + 6.56·X1 + 3.26·X2 + 6.72·X3 + 1.05·X4
zones: Z'' > 5.85 safe; 4.15–5.85 grey; < 4.15 distress     (with the 3.25 EM constant)
```
**Reverse DCF** (what growth is priced in): solve g such that
`EV = Σ_{t=1..10} FCF_0 (1+g)^t / (1+WACC)^t + TV / (1+WACC)^10`.

**Worked example** (₹ crore, illustrative company "XYZ Ltd", FY25 vs FY24):
| Item | FY24 | FY25 |
|---|---|---|
| Sales | 10,000 | 11,500 |
| Gross margin | 38% | 40% |
| PAT | 900 | 1,100 |
| CFO | 1,000 | 1,250 |
| Total assets | 9,000 | 9,800 |
| LT debt | 1,500 | 1,200 |
| Current ratio | 1.4 | 1.6 |
| Shares (cr) | 100 | 100 |
ROA 10.0% → 11.2% (F1 ✔, F3 ✔); CFO > 0 (F2 ✔); CFO/assets 12.8% > ROA 11.2% (F4 ✔); debt/assets
16.7% → 12.2% (F5 ✔); CR up (F6 ✔); no dilution (F7 ✔); GM up (F8 ✔); asset turnover 1.11 →
1.17 (F9 ✔) → **F = 9**.

## How to use it in trading/investing
- **[Strategy]** Retcom long-term engine: run Steps 4–8 automatically from data (scores,
  red flags), present Steps 1–3 and 9 as a checklist for the user (or for an LLM summariser
  using annual reports), and Step 10 as valuation bands.
- **[Strategy]** Combine with [screening checklist](../03-fundamental-analysis/screening-checklist.md)
  for universe filtering; case studies: [India](case-studies-india.md), [global](case-studies-global.md).

## Common mistakes
- Starting with valuation before understanding the business.
- Using one year of data; ignoring cycle position (peak margins look cheap on P/E).
- Treating scores as automatic buy signals — they are filters.
- Using the wrong framework for banks (no EBITDA/FCF; use book value, ROA, asset quality).

## Sources
- Piotroski, J. (2000), "Value Investing: The Use of Historical Financial Statement Information to Separate Winners from Losers", *Journal of Accounting Research* 38
- Altman, E. (1968), "Financial Ratios, Discriminant Analysis and the Prediction of Corporate Bankruptcy", *Journal of Finance* 23(4); Altman, Hartzell & Peck (1995) emerging-market Z'' model
- Beneish, M. (1999), "The Detection of Earnings Manipulation", *Financial Analysts Journal* 55(5)
- Damodaran, A. — Valuation resources and datasets: https://pages.stern.nyu.edu/~adamodar/
- SEBI (LODR) Regulations — disclosure requirements for listed companies: https://www.sebi.gov.in/legal/regulations/
- BSE — Corporate filings: https://www.bseindia.com/corporates/ann.html
- Mukherjea, S. *The Unusual Billionaires* (2016) — Indian consistent compounders framework
- Porter, M. *Competitive Strategy* (1980)
