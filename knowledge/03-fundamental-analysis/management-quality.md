# Management Quality and Corporate Governance

## Summary
In India, many listed companies are **promoter-controlled**, so promoter integrity and
capital allocation matter as much as the business. Judge management on **integrity**
(honest disclosure, no siphoning via related parties), **competence** (execution vs
guidance), and **capital allocation** (returns on new capex/acquisitions, dividends,
buybacks, debt discipline). Many measurable red flags exist: pledging, related-party
transactions, auditor resignations, frequent equity dilution.

## Detailed explanation

### What to check
| Area | Good signs | Red flags |
|---|---|---|
| Integrity | Clear disclosures, conservative accounting, consistent guidance | Auditor resignation/qualification, restatements, SEBI orders |
| Promoter holding | Stable/increasing, low/no pledge | Falling holding, high pledge (> 25%), creeping sales during rallies |
| Related-party transactions (RPT) | Small, at arm's length | Large loans/advances to promoter entities, royalty hikes to parent |
| Capital allocation | ROCE on new capex > cost of capital; disciplined M&A | Unrelated diversification, overpriced acquisitions, repeated dilution |
| Remuneration | Linked to performance, reasonable % of profit | Promoter pay rising while profits fall |
| Board | Independent directors with relevant experience | Frequent independent director resignations |
| Execution | Meets guidance, projects on time | Repeated misses, cost overruns |
| Communication | Earnings calls, investor presentations, candid about problems | No calls, vague answers |
| Minority shareholders | Fair dividend/buyback policy | Delisting offers at low prices, merger ratios favouring promoters |

### Official data points (all public)
- Shareholding pattern & pledge (quarterly, exchange filings; SAST disclosures for pledge events).
- RPT disclosures (half-yearly under LODR Reg. 23).
- Auditor's report; auditor resignation letters (must be disclosed with reasons).
- SEBI/exchange orders and penalties; credit rating actions (CRISIL, ICRA, CARE, India Ratings).
- Insider trading disclosures (PIT, Form C) — promoter buying/selling.
- Business Responsibility and Sustainability Report (BRSR) for top 1,000 listed companies.

## Formulas / examples (INR)
```
pledge_pct           = pledged_shares / promoter_shares × 100
rpt_intensity        = related_party_transactions_value / revenue × 100
remuneration_ratio   = promoter_KMP_pay / PAT × 100
dilution_5y          = (shares_now / shares_5y_ago − 1) × 100
incremental_ROCE     = ΔEBIT / Δcapital_employed × 100      (over 3–5 years)
guidance_accuracy    = actual_growth − guided_growth (track per year)
governance_score     = Σ weights × flags   (e.g., pledge>25%: −3, auditor resignation: −5,
                                             qualified opinion: −5, RPT>10%: −2, dilution>20%: −2)
```
Example: EBIT rose from ₹200 cr to ₹290 cr while capital employed rose from ₹1,000 cr to
₹1,600 cr → incremental ROCE = 90 / 600 = **15%** (vs historical 20% — new capex earns less).

## How to use it in trading/investing
- **[Strategy]** Hard filter in screens: exclude high pledge, auditor resignations in last
  2 years, SEBI/forensic issues, qualified audit opinions.
- **[Strategy]** Promoter buying in open market (insider filings) is often read as a
  positive signal **[Opinion]**; selling alone is less informative (tax, diversification).
- **[Opinion]** Many famous Indian investors (Kedia, Jhunjhunwala, R. Damani) say they
  "bet on the jockey, not just the horse" — management first.

## Common mistakes
- Trusting promoter "vision" statements without checking execution history.
- Ignoring governance because growth is high (Satyam, DHFL, Yes Bank, IL&FS examples).
- Missing pledge disclosed only by encumbrance (non-disposal undertakings).

## Sources
- SEBI (LODR) Regulations 2015 — Reg. 23 (RPT), Reg. 30 (disclosures): https://www.sebi.gov.in/legal/regulations/
- SEBI (SAST) Regulations — encumbrance disclosure: https://www.sebi.gov.in/legal/regulations/
- NSE — Shareholding patterns & pledged data: https://www.nseindia.com/companies-listing/corporate-filings-pledged-data
- NSE — Insider trading disclosures: https://www.nseindia.com/companies-listing/corporate-filings-insider-trading
- Uday Kotak Committee on Corporate Governance report (SEBI, 2017): https://www.sebi.gov.in/reports/reports/oct-2017/report-of-the-committee-on-corporate-governance_36177.html
- Mukherjea, S. *The Unusual Billionaires* (2016) — Indian capital-allocation case studies
