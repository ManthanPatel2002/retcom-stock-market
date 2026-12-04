# Earnings Quality and Red Flags — Forensic Checks (code-ready)

## Summary
**Earnings quality** asks whether reported profit is backed by cash, is repeatable, and
comes from the core business. Low-quality earnings come from accruals, capitalised costs,
one-offs, aggressive revenue recognition or related-party flows. They predict lower future
returns (the **accrual anomaly**, Sloan 1996) and sometimes fraud (Satyam 2009, see
[Satyam](../06-crises-and-cycles/satyam-2009.md)). Three academic scores make this
code-ready: **Beneish M-score** (manipulation likelihood), **Altman Z-score** (distress) and
**Piotroski F-score** (financial strength). Add the India-specific red flags (pledges,
auditor exits, related parties, cash-plus-debt) and you have a hard filter that runs before
any long-term recommendation. Basics: [accounting](accounting-basics.md),
[statements](financial-statements.md), [management quality](management-quality.md).

## Detailed explanation

### 1. Cash backing and accruals
```
CFO_to_PAT (3-yr sum)      = Σ CFO / Σ PAT                 ; red if < 0.7, good if ≥ 0.9
CFO_to_EBITDA (3-yr)       = Σ CFO / Σ EBITDA              ; red if < 0.5 (non-financials)
accruals_ratio (balance)   = (ΔNOA) / avg NOA ; NOA = (total assets − cash) − (total liabilities − debt)
Sloan accruals             = (PAT − CFO) / avg_total_assets ; red if > 0.10 (top decile tends to underperform)
FCF_conversion (5-yr)      = Σ (CFO − capex) / Σ PAT
```

### 2. Beneish M-score (8-variable model, 1999)
All indices compare year t with t−1:
```
DSRI = (Rec_t/Sales_t) / (Rec_{t−1}/Sales_{t−1})                      receivables vs sales
GMI  = GM_{t−1} / GM_t        (GM = (Sales − COGS)/Sales)              margin deterioration
AQI  = [1 − (CA_t + PPE_t + Securities_t)/TA_t] / [same for t−1]       asset quality (soft assets)
SGI  = Sales_t / Sales_{t−1}                                           sales growth
DEPI = Deprate_{t−1} / Deprate_t ; Deprate = Dep / (Dep + PPE)          slowing depreciation
SGAI = (SGA_t/Sales_t) / (SGA_{t−1}/Sales_{t−1})
LVGI = [(CL_t + LTD_t)/TA_t] / [(CL_{t−1} + LTD_{t−1})/TA_{t−1}]
TATA = (Income from continuing ops_t − CFO_t) / TA_t                    total accruals
M = −4.84 + 0.920·DSRI + 0.528·GMI + 0.404·AQI + 0.892·SGI + 0.115·DEPI − 0.172·SGAI + 4.679·TATA − 0.327·LVGI
flag if M > −1.78   (Beneish 1999 cut-off; some practitioners use −2.22 for a stricter screen)
```
**[Fact]** Estimated on US manipulators (1982–1992). It does not apply to banks/NBFCs, and
it has high false-positive rates for fast-growing firms (high SGI). **[Uncertain]** Indian
calibration: treat it as a trigger for manual review, not a verdict.

### 3. Altman Z-score
```
Original (public manufacturing, 1968):
 Z = 1.2·X1 + 1.4·X2 + 3.3·X3 + 0.6·X4 + 1.0·X5
 X1 = working capital / TA ; X2 = retained earnings / TA ; X3 = EBIT / TA
 X4 = market cap / total liabilities ; X5 = sales / TA
 zones: Z > 2.99 safe ; 1.81–2.99 grey ; < 1.81 distress
Emerging-market / non-manufacturing (Z'', Altman 1995/2005):
 Z'' = 3.25 + 6.56·X1 + 3.26·X2 + 6.72·X3 + 1.05·X4' ; X4' = book equity / total liabilities
 zones: > 5.85 safe ; 4.15–5.85 grey ; < 4.15 distress   (without the 3.25 constant: > 2.6 / < 1.1)
```
Not for banks, NBFCs or insurers (use capital adequacy and asset quality instead; see
[banks sector](../15-sectors/banks-nbfc-insurance.md)).

### 4. Piotroski F-score (2000) — 9 binary tests (1 = pass)
| # | Test | Rule |
|---|---|---|
| 1 | ROA positive | NI / TA_begin > 0 |
| 2 | CFO positive | CFO > 0 |
| 3 | ROA improving | ROA_t > ROA_{t−1} |
| 4 | Accruals | CFO / TA > ROA |
| 5 | Leverage falling | LTD/avg TA down vs last year |
| 6 | Liquidity improving | current ratio up |
| 7 | No dilution | shares outstanding not increased |
| 8 | Margin improving | gross margin up |
| 9 | Asset turnover improving | sales / TA_begin up |
Score 8–9 = strong; 0–2 = weak. **[Fact]** Piotroski found that the strategy worked best
among **high book-to-market (value)** stocks in the US. Indian studies report a similar
direction **[Uncertain — magnitude varies by study and period]**.

### 5. India-specific red flags (hard and soft)
| Flag | Rule (code-ready where possible) | Severity |
|---|---|---|
| Promoter pledge | pledged % of promoter holding > 25%, or rising 2 quarters in a row | High |
| Auditor resignation mid-term / qualified opinion / going-concern note | any (from exchange filings) | High → exclude |
| Cash + debt both large | cash > 20% TA and debt > 20% TA and interest income / avg cash < 4% | High (Satyam-type) |
| Receivables build-up | DSO up > 30% y/y while revenue growth < 15% | Medium |
| Inventory build-up | inventory days up > 30% y/y with margin expansion | Medium |
| CWIP stuck | CWIP > 30% of gross block for 3+ years | Medium |
| Related-party transactions | RPT sales/purchases > 10% of revenue, or loans to promoter entities | High |
| Other income share | other income > 25% of PBT (non-financials) | Medium |
| Contingent liabilities | > 50% of net worth | Medium |
| Tax rate anomaly | effective tax < 15% without SEZ/80-IA reasons, or cash taxes ≪ book taxes | Medium |
| Frequent equity raises / warrants to promoters at low prices | ≥ 2 dilutions in 3 years | Medium |
| Delayed results / frequent CFO or CS changes | ≥ 2 in 3 years | Medium |
| SEBI/exchange actions | ASM/GSM stage, SEBI orders, forensic audit announced | High |
| Subsidiary losses | consolidated PAT ≪ standalone PAT, persistent | Medium |
| Capitalised expenses rising | intangible/CWIP additions growing faster than revenue | Medium |

## Formulas / examples (INR)
**Cash-yield test** (₹ crore): reported cash and bank 1,200, average over the year 1,150,
interest income 18 → yield = 18 / 1,150 = **1.6%**, while FD rates are ~6–7% → **red flag**
(is the cash real, restricted or pledged?). Debt 900 at 10% at the same time → the company
borrows ₹900 crore at 10% while holding ₹1,200 crore cash: explain or exclude.

**Accrual check**: PAT 3 years 80 + 95 + 120 = 295; CFO 40 + 30 + 55 = 125 → CFO/PAT = **0.42**
(red). Receivable days 70 → 118 over the same period → revenue is likely booked ahead of cash.

## How to use it in trading/investing
- **Stage 0 filter** for long-term recommendations: exclude any High flag; ≥ 3 Medium flags
  → exclude; Beneish M > −1.78 or Altman distress → manual review only.
- For swing trading, flags do not block a technical trade, but they cut the maximum size and
  block holding through results.
- Store the flag history: a new flag on a held stock triggers a thesis review
  ([long-term playbook](../20-recommendation-playbooks/long-term-investing-playbook.md)).

## Common mistakes
- Applying M/Z/F-scores to banks, NBFCs and insurers.
- One-year snapshots: use 3-year sums for cash conversion (working capital is lumpy).
- Assuming a clean audit opinion means clean books (Satyam had one).
- Ignoring the consolidated statements where problems are often hidden.

## Sources
- Beneish, M. D. (1999), "The Detection of Earnings Manipulation", *Financial Analysts Journal* 55(5).
- Altman, E. I. (1968), *Journal of Finance* 23(4); Altman, E. I. (2005), "An emerging market credit scoring system for corporate bonds", *Emerging Markets Review* 6(4).
- Piotroski, J. D. (2000), "Value Investing: The Use of Historical Financial Statement Information to Separate Winners from Losers", *Journal of Accounting Research* 38.
- Sloan, R. G. (1996), "Do Stock Prices Fully Reflect Information in Accruals and Cash Flows about Future Earnings?", *The Accounting Review* 71(3).
- Mulford, C. & Comiskey, E. *The Financial Numbers Game* (2002); Schilit, H. *Financial Shenanigans* (4th ed., 2018).
- SEBI (LODR) Regulations — disclosure of auditor resignation, pledges (SAST Reg. 31): https://www.sebi.gov.in/
