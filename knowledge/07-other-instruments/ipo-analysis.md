# IPO Analysis

## Summary
An **IPO** (initial public offering) is a company's first sale of shares to the public,
governed by **SEBI (ICDR) Regulations, 2018**. Shares can be **fresh issue** (money goes to the
company) or **offer for sale (OFS)** (existing holders sell; company gets nothing). Mainboard
IPOs reserve **35% for retail, 15% for non-institutional (NII/HNI) and 50% for qualified
institutional buyers (QIB)** in the standard book-built route; listing happens on **T+3**
(mandatory since 1 Dec 2023). Analysis focuses on the **DRHP/RHP**: business, financials,
use of proceeds, valuation vs listed peers, promoter and risk factors. **SME IPOs** have
separate, tighter rules since 2025. Listing gains are **not** guaranteed; "grey market
premium" (GMP) is unofficial and unregulated.

## Detailed explanation

### Process and documents
1. **DRHP** (draft red herring prospectus) filed with SEBI → observations.
2. **RHP** filed with RoC → price band announced (cap ≤ 120% of floor; at least 105% of floor).
3. **Anchor investors** bid one working day before opening (up to 60% of QIB portion; 1/3 reserved for domestic MFs; lock-in: 50% for 30 days, 50% for 90 days).
4. Bidding for **3 working days** (ASBA / UPI; UPI limit ₹5 lakh).
5. **T+3** timeline: T = issue close; allotment T+1; refunds/credit T+2; **listing T+3**.
6. Listing-day **special pre-open session** (09:00–10:00) sets the opening price; normal trading from 10:00.

### Investor categories (book-built, Reg 6(1) issuers)
| Category | Share of issue | Notes |
|---|---|---|
| Retail Individual Investors (RII) | ≥ 35% | Bid ≤ ₹2 lakh; allotment by **lottery of minimum lots** if oversubscribed |
| Non-Institutional (NII/HNI) | ≥ 15% | Bid > ₹2 lakh; 1/3 for ₹2–10 lakh (sNII), 2/3 for > ₹10 lakh (bNII); sNII/bNII minimum-application allotment by draw |
| QIB | ≤ 50% | MFs, FPIs, insurers, banks; proportionate |
| Employee / shareholder quotas | optional | |
- **[Fact]** Issuers not meeting profitability track record (Reg 6(2)) must allot **≥ 75% to QIBs**, ≤10% retail.
- **[Fact]** Eligibility Reg 6(1): net tangible assets ≥ ₹3 cr, average operating profit ≥ ₹15 cr
  over 3 preceding years (each year profitable), net worth ≥ ₹1 cr in each of 3 years.
- **[Fact]** Promoters' minimum contribution **20%** of post-issue capital, locked in (18 months
  generally; 3 years if proceeds fund capex) **[Changes often]**.

### SME IPOs (NSE Emerge, BSE SME) — tightened 2025
- **[Fact]** Issuer needs **EBITDA ≥ ₹1 crore in 2 of the last 3 years**; **OFS capped at 20%** of issue size.
- **[Fact]** Minimum application for individuals = **2 lots, above ₹2 lakh** (exchange rule for SME IPOs opening on/after 1 Jul 2025).
- **[Fact]** SEBI proposed (Oct 2026 consultation) further changes: mcap-based eligibility, minimum application ₹1 lakh, operating profit average ₹3 cr — **proposal only**.

### What to read in the DRHP/RHP
| Section | What to check |
|---|---|
| Objects of the issue | Fresh issue vs OFS share; debt repayment vs growth capex; general corporate purposes ≤ 25% |
| Business & industry | Market size, share, competitive position, customer concentration |
| Financial information (restated, 3 yrs + stub) | Revenue/EBITDA/PAT growth, margins, CFO vs PAT, working capital, ROCE/ROE |
| Risk factors | Litigation, regulatory, customer/supplier dependence, related-party transactions |
| Promoters & group | Track record, pledges, other ventures, past regulatory actions |
| Basis for issue price | Company-chosen peers and KPIs — check yourself |
| Pre-IPO transactions | Price at which PE/insiders bought in the last 1–3 years (vs IPO price) |
| Capital structure | Post-issue promoter holding, OFS sellers, lock-ins |

### Other primary-market routes (listed companies) **[Changes often — check SEBI ICDR]**
| Route | Who buys | Pricing rule (summary) | What it signals |
|---|---|---|---|
| **FPO** (follow-on public offer) | Public, like an IPO | Book-built or fixed | Big fresh capital; check use of funds and dilution |
| **Rights issue** | Existing shareholders, pro-rata; rights entitlements (REs) trade separately | At a discount set by the company | See [corporate actions](../01-history-and-basics/corporate-actions.md) (TERP) |
| **QIP** (qualified institutions placement) | QIBs only | Floor = average of weekly high/low closing prices over the **2 weeks** before the relevant date (board decision to open the QIP); discount up to **5 %** of the floor (ICDR Chapter VI) | Quick growth capital or balance-sheet repair; dilution 5–15% typical |
| **Preferential allotment** | Named investors / promoters (incl. warrants) | Floor for frequently traded shares = higher of the **90-trading-day** and **10-trading-day VWAP** before the relevant date (ICDR amendment, Jan 2022; replaced the older 26-week/2-week rule) | Promoter buying via warrants = confidence; outsiders at a discount = check why |
| **OFS through stock exchange** | Promoters sell existing shares in a separate exchange window (non-retail day, then retail day) | Floor price announced; retail portion with bids up to ₹2 lakh | No new money to company; large govt disinvestments use it |
| **Block deal / bulk deal** | Large secondary trades | Special window / normal market | See [block and bulk](../18-market-microstructure/block-bulk-and-special-windows.md) |

```
dilution_pct = new_shares / (old_shares + new_shares) × 100
eps_after    = PAT / (old_shares + new_shares)      # before any return on the new money
```
**[Strategy]** A QIP or preferential issue at a deep discount, or repeated issues to fund
losses, is a negative signal; a promoter warrant issue at market price is usually positive.

## Formulas / examples (INR)
```
post_issue_shares = pre_issue_shares + fresh_issue_shares
post_issue_mcap   = upper_band × post_issue_shares
PE_at_upper_band  = post_issue_mcap / latest_FY_PAT    (also annualised stub)
EV/EBITDA         = (post_issue_mcap + debt_after_repayment − cash_after_issue) / EBITDA
subscription_x(category) = shares_bid(category) / shares_offered(category)
retail_allotment_prob ≈ min(1, retail_shares_offered / (lot_size × valid_retail_applications))
listing_gain_pct  = (listing_open_price / issue_price − 1) × 100
OFS_share = OFS_amount / total_issue_size
```
Example: issue at ₹500 upper band; pre-issue 18 cr shares + 2 cr fresh = 20 cr shares →
mcap **₹10,000 cr**; FY26 PAT ₹250 cr → P/E **40×**; listed peers at 30× → IPO priced at a
33% premium; ask whether growth justifies it. Retail portion 35% of 3 cr shares = 1.05 cr
shares, lot 30 → 3.5 lakh lots; 35 lakh valid retail applications → allotment chance ≈ **10%**.

## How to use it in trading/investing
- **[Strategy]** Prefer IPOs with a high fresh-issue share used for growth/debt reduction, reasonable
  valuation vs peers, strong CFO, and QIB subscription led by long-only funds.
- **[Opinion]** Heavy OFS by PE/promoters at rich valuations and hype-led retail subscription often
  precede weak post-listing performance; academic studies show IPOs on average underperform over
  3–5 years in many markets (Ritter 1991) **[Fact — US evidence; India studies mixed]**.
- For a suggestion engine: treat the first 30–90 days post-listing as high volatility (anchor
  lock-in expiry at 30/90 days can bring selling).

## Common mistakes
- Applying based on GMP chatter.
- Ignoring that OFS money does not go to the company.
- Comparing P/E with wrong peers chosen by the company.
- Borrowing to apply (IPO financing) — losses on weak listings.

## Sources
- KPMG Flash News — SEBI ICDR (Amendment) Regulations 2022, preferential-issue pricing: https://www.in.kpmg.com/taxflashnews/KPMG-Flash-News-SEBI-ICDR-Amendment-Regulations-2022.pdf
- SEBI ICDR Regulations 2018 (Chapter V preferential issue, Chapter VI QIP): https://www.sebi.gov.in/legal/regulations/
- SEBI (ICDR) Regulations, 2018: https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListingAll=yes&search=ICDR
- SEBI circular — Reduction of listing timeline to T+3 (Aug 2023): https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListingAll=yes&search=T%2B3
- SEBI board meeting (Dec 2024) — SME IPO framework: https://www.sebi.gov.in/sebi_data/meetingfiles/jan-2025/1735725342588_1.pdf
- Zerodha — Changes to SME IPO applications (May 2025): https://zerodha.com/z-connect/updates/no-more-retail-participation-in-sme-ipos
- Business Standard — SEBI proposes SME listing norm changes (Oct 2026): https://www.business-standard.com/markets/news/sebi-proposes-sme-listing-norms-lower-application-size-126101400870_1.html
- Chittorgarh — IPO data and allotment statistics: https://www.chittorgarh.com/
- SEBI (ICDR) Regulations — Chapter VI (QIP) and Chapter V (preferential issue) pricing: https://www.sebi.gov.in/legal/regulations/
- SEBI — Comprehensive framework on Offer for Sale through stock exchange mechanism: https://www.sebi.gov.in/legal/circulars/
- Ritter, J. (1991), "The Long-Run Performance of Initial Public Offerings", *Journal of Finance* 46(1)
