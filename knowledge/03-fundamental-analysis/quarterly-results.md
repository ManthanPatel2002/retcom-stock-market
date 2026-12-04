# Reading Quarterly Results

## Summary
Listed companies must publish results within **45 days** after each quarter (60 days for
Q4/annual audited results) under SEBI LODR Reg. 33. Markets react to results **vs
expectations** (consensus estimates), not vs last year alone. Read **YoY** (vs same quarter
last year) and **QoQ** growth, margins, management commentary, and one-offs.
Indian fiscal year: **April–March** (Q1 = Apr–Jun, Q2 = Jul–Sep, Q3 = Oct–Dec, Q4 = Jan–Mar).

## Detailed explanation

### What is disclosed
- Results (standalone + consolidated), segment results, notes (exceptional items, tax,
  litigation), limited review report (Q1–Q3) or audit report (Q4).
- Balance sheet & cash flow: with Q2 (half-year) and Q4.
- **Investor presentation** and **earnings call** transcript (LODR requires recordings/
  transcripts to be uploaded).
- Shareholding pattern (quarterly, within 21 days of quarter-end): promoter, FII/FPI, DII,
  public, pledge.

### Analysis checklist
1. **Revenue growth** YoY and QoQ; volume vs price split (if given).
2. **EBITDA margin** and **gross margin** trend — raw-material cost pass-through.
3. **PAT growth** — adjust for exceptional items and other income.
4. **Segment** performance; geography mix.
5. **Order book** (capital goods, infra, defence), **NIM / GNPA / NNPA / credit cost** (banks),
   **same-store sales** (retail), **ARPU** (telecom), **constant-currency growth** (IT).
6. **Guidance** and management commentary (demand, pricing, capex).
7. **Beat/miss vs consensus** on revenue, EBITDA, PAT.
8. **Cash flow and working capital** (half-yearly).
9. Change in **promoter holding / pledge**.

### Seasonality
- **[Fact]** Many sectors are seasonal (FMCG/auto festive quarters Q2–Q3, cement weak in
  monsoon Q2, Q4 strongest for capital goods/infra due to year-end execution). Compare YoY,
  not QoQ, for seasonal businesses.

## Formulas / examples (INR)
```
yoy_growth = (value_q - value_q_last_year) / |value_q_last_year| * 100
qoq_growth = (value_q - value_prev_q) / |value_prev_q| * 100
margin_bps_change = (margin_q - margin_q_last_year) * 10000     # margin as fraction → bps
surprise_pct = (actual - consensus) / |consensus| * 100
ttm_eps = sum(eps of last 4 quarters)
adjusted_pat = pat - exceptional_gain*(1 - tax_rate) + exceptional_loss*(1 - tax_rate)
```
Example (₹ crore): Q2FY27 revenue 1,150 vs Q2FY26 1,000 → **+15% YoY**. EBITDA margin 21.5%
vs 20.0% → **+150 bps**. PAT 140 incl. a ₹20 crore one-off gain (25% tax) → adjusted PAT 125.
Consensus PAT 130 → reported beat (+7.7%) but **adjusted miss (−3.8%)**.

**Edge case:** if last-year value is negative or zero, growth % is undefined — report
"turnaround" / "N.M." instead of a misleading number.

### Earnings revisions, guidance and management commentary
- **[Fact]** An **earnings revision** is a change in analysts' consensus EPS estimate for a
  future period. Revisions are measured over a window (e.g. 1 or 3 months).
```
revision_pct      = (consensus_eps_now - consensus_eps_n_days_ago) / |consensus_eps_n_days_ago| * 100
revision_breadth  = (n_upgrades - n_downgrades) / n_analysts          # range -1 .. +1
# edge cases: fewer than 3 analysts → mark "low coverage", do not score; consensus near 0 → use absolute change
```
- **[Strategy]** Rising estimates (positive revision breadth) often go with positive price
  momentum; falling estimates with weak momentum. Use revisions as a confirming factor, not a
  stand-alone signal; consensus data in India is licensed (vendor data), check the licence.
- **[Fact]** **Guidance** = company's own forward numbers (common in IT services: revenue growth
  band; in others: volume, margin or capex targets). Track **guidance vs actual** over 8+
  quarters: a management that meets or beats its guidance earns more trust.
- **[Strategy]** Management commentary: record specific, checkable statements (order book,
  capacity start dates, margin targets) and test them next quarter. Vague statements carry
  no weight.
- **[Fact]** **EPS dilution**: new shares (QIP, ESOPs, convertibles, preferential issue) cut
  EPS growth below PAT growth — always compare **diluted EPS** growth with PAT growth.

## How to use it in trading/investing
- **[Strategy]** Post-earnings announcement drift (PEAD): stocks with large positive
  surprises tend to keep outperforming for weeks (documented academically in the US;
  evidence in India exists but varies **[Uncertain]**).
- **[Strategy]** Event filter: block new swing trades 1–2 days before results unless the
  strategy is event-based; IV in options rises before results and crushes after.
- **[Strategy]** Investors: track a 3–5 metric "scorecard" per company every quarter and
  check whether the original investment thesis is still intact.

## Common mistakes
- Celebrating PAT growth driven by other income, tax write-backs or one-off gains.
- QoQ comparison in seasonal businesses.
- Ignoring the earnings call — guidance often moves the stock more than the numbers.
- Using result data with the result date wrong in backtests (look-ahead bias: use the
  filing timestamp; many results come after market hours).

## Sources
- SEBI (LODR) Regulations 2015, Reg. 33 and Reg. 31: https://www.sebi.gov.in/legal/regulations/
- NSE — Financial results filings: https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- BSE — Results: https://www.bseindia.com/corporates/Comp_Resultsnew.aspx
- NSE — Shareholding patterns: https://www.nseindia.com/companies-listing/corporate-filings-shareholding-pattern
- Investopedia — Earnings surprise: https://www.investopedia.com/terms/e/earningssurprise.asp
- Bernard & Thomas (1989), "Post-Earnings-Announcement Drift", *Journal of Accounting Research* 27.
