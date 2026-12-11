# Fundamental Analysis in the US — Filings (10-K, 10-Q, 8-K, Proxy), US GAAP vs Ind AS, Earnings Season, Buybacks, Form 4, 13F, IPOs

## Summary
US companies publish everything on **SEC EDGAR**, free and machine-readable (XBRL). The core
documents are the annual **10-K** (audited), quarterly **10-Q** (reviewed), event-driven **8-K**
(within 4 business days; Item 2.02 = earnings release), and the **proxy statement (DEF 14A)** for pay
and governance. Insiders report trades on **Form 4** within 2 business days; large managers report
long holdings on **13F** 45 days after each quarter; holders above 5% file **13D** (activist) or
**13G** (passive). Statements follow **US GAAP**, which differs from India's **Ind AS** (≈ IFRS) in
leases, development costs, inventory (LIFO), impairment reversals and revaluation. Earnings season
runs ~6 weeks after each quarter; stocks react to **results vs consensus** and especially to
**guidance**. US companies return cash mainly by **buybacks** (1% excise tax since 2023) as well
as dividends. The company analysis method stays the same: [analysis-method](../12-company-analysis/analysis-method.md).

## Detailed explanation

### 1. Filing map **[Fact]**
| Form | What | Deadline | Read for | India analogue |
|---|---|---|---|---|
| **10-K** | Annual report: Item 1 Business, 1A Risk factors, 7 MD&A, 7A Market risk, 8 Audited statements and notes, 9A Internal controls | 60 days after FY end (large accelerated), 75 (accelerated), 90 (others) | Segment data, risks, accounting policies, debt maturities, SBC, leases | Annual report + audited results |
| **10-Q** | Quarterly report, reviewed (not audited), full statements | 40 days (large/accelerated), 45 (others) | Quarter trends, cash flow, share count | Quarterly results (LODR Reg 33), limited review |
| **8-K** | Material events within **4 business days** | Event-driven | 2.02 results; 1.01 material agreement; 2.01 acquisition; **4.01 auditor change; 4.02 non-reliance (restatement)**; 5.02 executive/director change; 7.01 Reg FD | Stock-exchange disclosures (LODR Reg 30) |
| **DEF 14A** (proxy) | Annual meeting: directors, executive pay (CD&A), say-on-pay, related-party transactions, shareholder proposals | Before annual meeting | Pay vs performance, dual-class control, related parties | Notice of AGM + annual report sections |
| **Form 3/4/5** | Insider holdings / trades / annual | Form 4 within **2 business days** | Cluster buying by several insiders | SEBI PIT disclosures |
| **13F-HR** | Long US equity positions of managers with ≥ $100 m | **45 days** after quarter end | What big funds hold (Berkshire etc.) — stale, longs only | No direct analogue (MF portfolios monthly) |
| **13D / 13G** | Ownership > 5%: 13D (activist intent) within **5 business days** (since 2024), 13G (passive) | — | Activist entry | SEBI SAST disclosures |
| Form 144 | Notice of proposed sale of restricted/control stock | At sale | Insider supply | — |
| **S-1 / F-1, 424B** | IPO registration and final prospectus | — | Use of proceeds, lock-ups, dual-class | DRHP/RHP |
| **20-F / 6-K** | Annual / current reports of foreign private issuers (e.g., Infosys, HDFC Bank ADRs) | 20-F: 4 months | Indian ADR companies' US filings | — |
| NT 10-K / NT 10-Q | Notice of late filing | — | **Red flag** | — |

### 2. US GAAP vs Ind AS (key differences for analysts)
| Area | US GAAP | Ind AS (≈ IFRS) | Effect on comparisons |
|---|---|---|---|
| Leases | Two models: operating lease cost is a single straight-line expense; finance lease = depreciation + interest | Single model (Ind AS 116): almost all leases → depreciation + interest | **EBITDA higher under Ind AS** for lease-heavy firms (retail, airlines); adjust before comparing EV/EBITDA |
| Development costs | Expensed (except some software) | Capitalised when criteria met | Ind AS profits can look higher; capitalised R&D → check cash flow |
| Inventory | **LIFO allowed** | LIFO not allowed | US LIFO users show lower profit in inflation; use the LIFO reserve note |
| Impairment reversal | Not allowed | Allowed (except goodwill) | — |
| PPE revaluation | Not allowed (cost model) | Allowed | Ind AS book values can be higher |
| Cash-flow class of interest paid | Operating | Ind AS 7: usually financing for non-financial companies | US CFO lower by interest → adjust FCF |
| "Exceptional items" | No special line; unusual items disclosed | Commonly shown separately in Indian results | — |
| Standalone vs consolidated | Consolidated only | Both published | Use consolidated in India too |
| Non-GAAP metrics | Very common ("adjusted EPS"); Reg G requires reconciliation to GAAP | Less common | Always reconcile; check what is excluded |
| Fiscal year | Any (Apple Sep, Microsoft Jun, Walmart Jan, Nvidia Jan) | Mostly April–March | Align periods by calendar quarter before comparing |
| Stock-based compensation | Expensed but often excluded in "adjusted" numbers | Expensed | **US tech SBC can be 5–25% of revenue** |

### 3. Earnings season, guidance and consensus
- **Timing**: big banks first (~14 days after quarter end), mega-cap tech in the last week of the month,
  retailers (Jan fiscal year) and Nvidia later. Most results come **before the open (~07:00 ET)** or
  **after the close (~16:05 ET)**, followed by a conference call.
- **Consensus**: average of analyst estimates for revenue and EPS (providers: LSEG I/B/E/S, FactSet,
  S&P Capital IQ, Zacks; free summaries on Nasdaq.com and Yahoo Finance). Historically about
  **three-quarters** of S&P 500 companies beat EPS consensus because guidance is set conservatively
  (FactSet 5- and 10-year averages ~75–78%) **[Changes often]** — a "beat" alone is not news.
- **Guidance** (next quarter/year outlook) usually moves the stock more than the reported quarter.
  Some companies give none (Berkshire, Alphabet give little).
- **Reaction**: gap at the next session (pre-market or after-hours first); **post-earnings
  announcement drift (PEAD)** — prices keep drifting in the surprise direction for weeks (documented
  since Ball & Brown 1968 / Bernard & Thomas 1989, weaker recently **[Uncertain]**).
- Options price in an "expected move" (ATM straddle) — see [options-us](options-us.md).
- India comparison: [results-season playbook](../19-events/results-season-playbook.md).

### 4. Buybacks and dividends
- **[Fact]** US companies buy back shares mainly on the open market under **Rule 10b-18** safe harbour
  (daily volume ≤ 25% of average daily volume, not at the opening trade or in the last 10 minutes,
  one broker per day). Buybacks pause during **blackout windows** (~2–4 weeks before earnings).
- **[Fact]** A **1% excise tax** on net buybacks applies since 1 Jan 2023 (Inflation Reduction Act).
- S&P 500 buybacks were roughly **$0.9–1.0 trillion a year** in 2024–2025, larger than dividends
  **[Approx — S&P DJI quarterly buyback reports]**.
- Dividends: declared quarterly (India: usually annual + interim). Dates: declaration → ex-date =
  record date (T+1) → payment. For Indian holders: **25% US withholding** (DTAA, with W-8BEN), credit
  in India — see [investing-from-india](investing-from-india.md).
- Net share count change, not the announced authorisation, tells you the real buyback (SBC dilution
  offsets much of tech buybacks).

### 5. Insider and institutional data
- **Form 4**: open-market **purchases** by several insiders (code "P") within weeks = the most
  informative insider signal; sales (code "S") are noisy (diversification, taxes, 10b5-1 plans).
  10b5-1 plans now require a cooling-off period (90 days+ for officers/directors since 2023).
- **13F**: useful for tracking long-term investors (Berkshire, big value funds) but 45 days stale,
  longs only, no shorts, options shown only as underlying exposure.
- **Short interest** (FINRA, twice monthly) and **days to cover** = short interest / average daily volume.

### 6. IPOs, SPACs, direct listings
- Process: confidential S-1 → public S-1 → roadshow → pricing (book-building by underwriters) → first
  trade; analysts of underwriting banks wait out the quiet period (~25 days). **Lock-up** usually
  **180 days** → supply overhang near expiry. **SPACs**: blank-check shells (2020–21 boom; poor
  returns). **Direct listings**: no new shares, no underwriter price.
- Index eligibility: S&P 500 needs 12 months of trading and GAAP profitability — see [indices-and-etfs](indices-and-etfs.md).

### 7. US-specific red flags (add to [earnings-quality checks](../03-fundamental-analysis/earnings-quality-red-flags.md))
- Item 9A **material weakness** in internal controls; 8-K Item **4.01** (auditor change) or **4.02**
  (restatement); NT 10-K late filing; "going concern" paragraph.
- Big and growing gap between adjusted (non-GAAP) and GAAP EPS; SBC > 10% of revenue with
  shrinking GAAP margins.
- Revenue recognition changes, rising DSO, channel stuffing, large "other" assets.
- Related-party dealings in the proxy; dual-class shares with founder control.
- Credible short-seller reports (Hindenburg-style) — check the response 8-K.

## Formulas / examples (USD)
```
FCF                 = CFO − capex
SBC_adjusted_FCF    = CFO − capex − stock_based_compensation
net_buyback_yield   = (buybacks − shares_issued_value) / market_cap
shareholder_yield   = dividend_yield + net_buyback_yield (+ net debt paydown yield, optional)
EPS_from_buybacks   = (1 + NI_growth) / (1 + Δshares) − 1
earnings_surprise_% = (actual_EPS − consensus_EPS) / |consensus_EPS|
SUE                 = (actual_EPS − expected_EPS) / σ(past surprises)       # standardised unexpected earnings
cost_of_equity (US) = US10Y + β × ERP_US                                    # ERP from Damodaran or similar
days_to_cover       = short_interest / avg_daily_volume
```
Worked example (SBC-adjusted FCF): a software company reports CFO $5.0bn, capex $0.6bn, SBC $1.8bn,
market cap $120bn. FCF = $4.4bn (3.7% yield) but SBC-adjusted FCF = **$2.6bn (2.2% yield)**. If the
company also spends $2.0bn on buybacks while share count stays flat, the buybacks only offset dilution.

Worked example (surprise): consensus EPS $1.50, actual $1.62 → surprise **+8.0%**; but guidance for next
quarter $1.55 vs consensus $1.70 (−8.8%) → the stock can fall despite the beat.

Worked example (cost of equity): US 10Y 4.2%, β 1.1, ERP 4.5% → 4.2 + 1.1 × 4.5 = **9.15%** (in USD;
do not mix with an INR cost of capital, see [valuation methods](../03-fundamental-analysis/valuation-methods.md)).

## How to use it in trading/investing
- **[Strategy]** Pull fundamentals from **EDGAR XBRL companyfacts** (free) using standard us-gaap tags
  (Revenues / RevenueFromContractWithCustomerExcludingAssessedTax, NetIncomeLoss, NetCashProvidedByUsedInOperatingActivities,
  PaymentsToAcquirePropertyPlantAndEquipment, ShareBasedCompensation) — see [free-data-sources](free-data-sources.md).
- **[Strategy]** Long-term screen for US: same [screening checklist](../03-fundamental-analysis/screening-checklist.md),
  plus SBC-adjusted FCF, net share count change, non-GAAP gap, material weakness flag.
- **[Strategy]** Events: Form 4 cluster buys and 13D activist filings as candidate generators;
  earnings dates (from company IR / exchange calendars) as hard risk events for swing trades.
- **[Strategy]** For Indian IT and pharma read-through, watch US client and peer 10-Q commentary
  (Accenture, Cognizant, big banks' tech spend; US generic drug pricing).

## Limitations and common mistakes
- Comparing Ind AS EBITDA with US GAAP EBITDA without lease adjustment.
- Using "adjusted EPS" as if it were GAAP; ignoring SBC.
- Reading 13F as current holdings (up to 4.5 months old).
- Treating every insider sale as bearish.
- Mixing fiscal years (Walmart FY2025 ends Jan 2025).
- Assuming XBRL tags are identical across companies and years (tags change; check by concept).

## Sources
- SEC — Investor.gov: how to read a 10-K / 10-Q: https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins/how-read
- SEC — Form 8-K items: https://www.sec.gov/files/form8-k.pdf
- SEC — Filing deadlines for 10-K/10-Q: https://www.sec.gov/resources-small-businesses/exchange-act-reporting-registration/form-10-k-10-q
- SEC — Insider transactions and Forms 3, 4 and 5: https://www.sec.gov/files/forms-3-4-5.pdf
- SEC — Form 13F FAQ: https://www.sec.gov/rules-regulations/staff-guidance/division-investment-management-frequently-asked-questions/frequently-asked-questions-about-form-13f
- SEC — Beneficial ownership reporting amendments (13D/G, 2023): https://www.sec.gov/newsroom/press-releases/2023-219
- SEC — Rule 10b-18 and buyback guidance: https://www.sec.gov/rules-regulations/staff-guidance/trading-markets-frequently-asked-questions/purchases-certain-equity-securities-issuer-others
- SEC — Rule 10b5-1 amendments (2022): https://www.sec.gov/newsroom/press-releases/2022-222
- IRS — Excise tax on repurchase of corporate stock: https://www.irs.gov/newsroom/treasury-irs-issue-guidance-on-the-new-stock-repurchase-excise-tax
- SEC — Non-GAAP financial measures (Reg G) C&DIs: https://www.sec.gov/rules-regulations/staff-guidance/compliance-disclosure-interpretations/non-gaap-financial-measures
- PwC — IFRS and US GAAP: similarities and differences: https://viewpoint.pwc.com/dt/us/en/pwc/accounting_guides/ifrs_and_us_gaap_sim/ifrs_and_us_gaap_sim_US/
- FactSet — Earnings Insight (beat rates): https://www.factset.com/earningsinsight
- S&P Dow Jones Indices — Buyback and dividend reports: https://www.spglobal.com/spdji/en/research-insights/
- Damodaran Online — Implied equity risk premium: https://pages.stern.nyu.edu/~adamodar/
- Bernard & Thomas (1989), "Post-earnings-announcement drift": https://doi.org/10.2307/2491062
