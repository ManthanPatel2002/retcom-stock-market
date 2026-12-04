# Financial Statements: Balance Sheet, P&L, Cash Flow

## Summary
Three statements describe a company: the **Profit & Loss statement** (performance over a
period), the **Balance Sheet** (what it owns and owes at a date) and the **Cash Flow
Statement** (actual cash in/out). Indian listed companies report under **Ind AS**
(converged with IFRS) in **₹ crore/lakh**, both **standalone** and **consolidated**
(including subsidiaries). Always analyse consolidated numbers unless the business is only
in the parent. Profit is an opinion; cash is a fact.

## Detailed explanation

### 1. Profit & Loss statement (Statement of Profit and Loss)
```
Revenue from operations
+ Other income                                  (interest, dividends, one-off gains)
= Total income
− Cost of materials / purchases / change in inventory
− Employee benefit expense
− Other expenses (power, freight, rent, ads…)
= EBITDA (operating profit before depreciation)  ← not a line item in Ind AS; compute it
− Depreciation & amortisation
= EBIT
− Finance costs (interest)
= Profit before exceptional items & tax
± Exceptional items
= PBT
− Tax (current + deferred)
= PAT (net profit)  → attributable to owners vs non-controlling interest (consolidated)
+ Other comprehensive income (OCI)
EPS (basic, diluted)
```

### 2. Balance sheet
```
ASSETS
 Non-current: Property, plant & equipment (PPE), Capital work-in-progress (CWIP),
              Right-of-use assets, Goodwill, Intangibles, Investments, Deferred tax asset, Other
 Current:     Inventories, Trade receivables, Cash & equivalents, Bank balances,
              Current investments, Loans, Other current assets
EQUITY & LIABILITIES
 Equity:      Share capital (face value × shares) + Other equity (reserves & surplus)
              Non-controlling interest (consolidated)
 Non-current liabilities: Long-term borrowings, Lease liabilities, Deferred tax liability, Provisions
 Current liabilities:     Short-term borrowings, Trade payables, Other current liabilities, Provisions
Identity:  Total Assets = Equity + Liabilities
```
**[Fact]** Listed companies publish the balance sheet half-yearly (with Q2 and Q4 results)
and in the annual report.

### 3. Cash flow statement
```
CFO (operating):  PBT + non-cash items (depreciation, provisions) − interest income + finance cost
                  ± changes in working capital (Δ receivables, Δ inventory, Δ payables) − taxes paid
CFI (investing):  − capex (purchase of PPE) + asset sales ± investments ± acquisitions + interest/dividend received
CFF (financing):  + borrowings − repayments − interest paid − dividends paid + equity raised − buyback
Net change in cash = CFO + CFI + CFF
```

### Connections between statements
- PAT flows into **retained earnings** (other equity).
- Depreciation reduces PPE and is added back in CFO.
- Working-capital changes link balance sheet movements to CFO.
- Capex appears in CFI and increases PPE/CWIP.

### Notes and annual report sections that matter
- Contingent liabilities, related-party transactions, auditor's report (qualifications,
  key audit matters, emphasis of matter), segment reporting, pledged promoter shares,
  borrowings maturity, Management Discussion & Analysis (MD&A).

### Line-by-line reading guide (what each line means, what to look for)
Accounting rules behind these lines: [accounting basics](accounting-basics.md). Forensic
checks: [earnings quality](earnings-quality-red-flags.md).

**P&L**
| Line | Meaning | Good sign | Warning sign |
|---|---|---|---|
| Revenue from operations | Sales net of GST and discounts (Ind AS 115) | Growth from volume + price, spread across segments | Growth only from acquisitions or one customer; unbilled revenue rising faster |
| Other income | Interest, dividends, treasury gains, one-off gains | Small, stable | > 25% of PBT; spikes that "rescue" a quarter |
| Cost of materials / change in inventories | Raw materials consumed (purchases ± inventory change) | Gross margin stable or rising with pricing power | Inventory gains inflating margin (commodity users) |
| Employee benefit expense | Salaries, ESOP cost, gratuity | Revenue per employee rising | Capitalised salaries (look at CWIP/intangibles) |
| Other expenses | Power, freight, ads, royalty, CSR, repairs | Operating leverage (falls as % of sales) | Royalty to promoter/parent rising; big "miscellaneous" |
| Depreciation & amortisation | Allocation of capex over useful life | In line with gross block × typical rate | Falling rate (life extended) while gross block rises |
| Finance costs | Interest + lease interest (Ind AS 116) | Interest cover > 5× | Interest capitalised in CWIP; rising rate on borrowings |
| Exceptional items | Rare, non-operating | Truly rare | Every year → treat as operating |
| Tax expense | Current + deferred tax | Effective ≈ 25.17% (new regime) or explained | Very low rate without reason; large deferred-tax credits |
| Share of profit of associates/JVs | Equity-method profit (no cash) | Small | Large part of PAT with no dividends received |
| Non-controlling interest | Profit belonging to minority owners of subsidiaries | — | Fast-growing subsidiary owned only 51% |
| EPS (basic/diluted) | PAT to owners / shares | Diluted ≈ basic | Big gap (ESOPs, warrants, convertibles) |

**Balance sheet**
| Line | Meaning | Good sign | Warning sign |
|---|---|---|---|
| PPE (net block) / gross block | Productive fixed assets | Asset turnover stable/rising | Revaluation gains used to lift equity |
| CWIP | Projects under construction | Completed on schedule; moves into PPE | Same CWIP for 3+ years |
| Goodwill / intangibles | Acquisition premium, software, brands | Small vs equity | Large, never impaired, acquisitions from related parties |
| Right-of-use assets | Leased assets (Ind AS 116) | — | Large in retail/airlines: treat lease liability as debt |
| Investments (non-current) | Stakes in subsidiaries/others, bonds | Strategic, disclosed | Investments in promoter-group entities |
| Inventories | Raw material, WIP, finished goods | Days stable | Days rising + margins rising |
| Trade receivables | Money owed by customers | DSO stable; ageing < 6 months | Rising DSO; large > 6-month ageing; government dues (EPC) |
| Cash & bank / current investments | Liquidity | Earns market interest | Cash + debt both high; "restricted" cash; FDs under lien |
| Loans and other financial assets | Loans given, deposits | Small | Loans to related parties |
| Share capital / other equity | Owners' funds | Grows through retained profit | Grows only through issuance |
| Borrowings (long/short) | Debt | Net debt/EBITDA < 2 (non-financials) | Short-term debt funding long-term assets |
| Lease liabilities | Present value of lease payments | — | Ignored in debt ratios |
| Trade payables | Owed to suppliers | Stable DPO | Stretching DPO (MSMEs must be paid within 45 days under the MSMED Act; Sec 43B(h) tax rule from FY24) |
| Provisions / contingent liabilities (notes) | Expected obligations / possible ones | Small | Contingent liabilities > 50% of net worth |
| Deferred tax liability/asset | Timing differences | — | DTA from losses with no profit history |

**Cash flow**
| Line | Meaning | Good sign | Warning sign |
|---|---|---|---|
| CFO before working capital | Cash profit | ≈ EBITDA − tax | — |
| Working-capital changes | Cash tied up/released | Small vs CFO | Persistent large outflows (receivables/inventory) |
| Income tax paid | Cash tax | Close to P&L current tax | Far lower than book tax for years |
| Capex (purchase of PPE) | Investment | Funded by CFO | Capex ≫ CFO every year with debt funding |
| Acquisitions / investments | Buying businesses/financial assets | Disclosed, at fair prices | Related-party acquisitions |
| Interest/dividend received | Treasury income | Consistent with cash balance | Tiny vs reported cash (cash-yield red flag) |
| Proceeds/repayment of borrowings | Debt flows | Net repayment in good years | Rolling over rising debt |
| Dividends / buyback | Returns to owners | Covered by FCF | Paid from borrowing |

**Standalone vs consolidated**: consolidated = parent + subsidiaries (line by line) +
associates/JVs (equity method). Large differences mean value or losses sit in subsidiaries.
Analyse consolidated, and read the subsidiary list (Form AOC-1 in the annual report).

## Formulas / examples (INR)
```
EBITDA          = PBT + finance_cost + depreciation − other_income (operating EBITDA)
EBIT            = EBITDA − depreciation
free_cash_flow  = CFO − capex                        (FCFF variants: see valuation file)
net_debt        = total_borrowings (incl. lease liabilities, optional) − cash − liquid_investments
working_capital = current_assets − current_liabilities
cash_conversion = CFO / EBITDA        (or CFO / PAT)
accrual_ratio   = (PAT − CFO) / average_total_assets
book_value      = total_equity_attributable_to_owners
BVPS            = book_value / shares_outstanding
```
**Example (₹ crore)** — ABC Ltd FY26: Revenue 1,000; COGS 550; Employee 120; Other exp 130
→ EBITDA 200 (20% margin). Depreciation 40 → EBIT 160. Finance cost 20, Other income 10 →
PBT 150. Tax 25% → PAT 112.5. CFO 140 → CFO/PAT 1.24 (good). Capex 90 → FCF 50.
Borrowings 150, cash 30 → net debt 120. Equity 750 → D/E 0.2.

## How to use it in trading/investing
- **[Strategy]** Quality checks (code-ready): CFO/PAT ≥ 0.8 over 5 years combined;
  receivable days not rising faster than revenue; no frequent exceptional items; contingent
  liabilities < 20% of net worth; no audit qualifications.
- **[Fact]** Red flags commonly cited in fraud cases (Satyam, etc.): large cash balances with
  low interest income, rising receivables, CFO far below PAT, frequent auditor changes,
  high promoter pledge, complex related-party dealings.

## Common mistakes
- Using standalone numbers for a group whose business is in subsidiaries.
- Treating "other income" or one-off gains as core profit.
- Ignoring lease liabilities (Ind AS 116) in debt.
- Comparing companies with different fiscal years without aligning periods.

## Sources
- MCA — Schedule III, Companies Act 2013 (format of statements): https://www.mca.gov.in/
- Income Tax Act Sec 43B(h) — MSME payments within MSMED Act timelines (from FY 2023-24): https://incometaxindia.gov.in/
- ICAI / Ind AS — Ministry of Corporate Affairs, Indian Accounting Standards: https://www.mca.gov.in/content/mca/global/en/acts-rules/ebooks/accounting-standards.html
- SEBI LODR Reg. 33 (financial results format): https://www.sebi.gov.in/legal/regulations/
- NSE — Financial results (corporate filings): https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- Zerodha Varsity — Fundamental Analysis module: https://zerodha.com/varsity/module/fundamental-analysis/
- CFA Institute — Financial reporting and analysis (curriculum overview): https://www.cfainstitute.org/
- Investopedia — Cash flow statement: https://www.investopedia.com/investing/what-is-a-cash-flow-statement/
