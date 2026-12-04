# Official Primary Sources — Where Market-Moving Data and Decisions Are First Published

## Summary
Every important macro number, policy decision and company event is first published by an
**official source**: a central bank, a statistics agency, a ministry, a regulator, an exchange
filing system. News outlets **re-report** it, usually within minutes, sometimes with errors,
missing context, or a spin. Primary sources win on **accuracy** (the exact number, the base year,
the revisions), **timestamp** (needed for point-in-time backtests, see the
[data inputs catalogue](../20-recommendation-playbooks/data-inputs-catalogue.md)), **completeness**
(tables, footnotes, statements, voting), and **neutrality**. This file lists the US and Indian
primary sources, what each publishes, the timing, and the machine-readable channels (RSS/API).
As of 5 Dec 2026; **[Changes often]** for URLs and feeds.

## Details

### 1. United States
| Source | What it publishes first | Timing (ET → IST winter) | Machine-readable |
|---|---|---|---|
| **Federal Reserve Board** (federalreserve.gov) | FOMC statement, implementation note, **SEP/dot plot** (Mar, Jun, Sep, Dec), minutes (3 weeks later), speeches, H.4.1 balance sheet, Beige Book | Statement 14:00 ET → 00:30 IST; chair press conference 14:30 ET → 01:00 IST | RSS feeds (press releases, speeches) |
| **BLS** — Bureau of Labor Statistics (bls.gov) | **CPI**, **Employment Situation** (NFP, unemployment, wages), PPI, JOLTS, ECI | 08:30 ET → 19:00 IST (CPI/NFP); JOLTS 10:00 ET | Release calendar; RSS; public data API |
| **BEA** — Bureau of Economic Analysis (bea.gov) | **GDP** (advance/second/third), **PCE price index** and personal income/outlays, trade balance (with Census) | 08:30 ET → 19:00 IST | Release schedule; API (free key) |
| **US Treasury** (home.treasury.gov, TreasuryDirect) | Auction results (bills/notes/bonds), quarterly refunding, TIC flows, sanctions (OFAC), FX report | Auctions ~13:00 ET → 23:30 IST | Fiscal Data API |
| **Department of Labor (ETA)** | Weekly initial **jobless claims** | Thursday 08:30 ET → 19:00 IST | — |
| **Census Bureau** | Retail sales, durable goods, housing starts | 08:30/10:00 ET | API |
| **SEC** (sec.gov) — **EDGAR** | Company filings: 10-K, 10-Q, **8-K** (material events), 13F, S-1; SEC rules/enforcement | Continuous | EDGAR full-text search, RSS, JSON APIs |
| **ISM** (ismworld.org) | Manufacturing (1st business day) and services PMI (3rd business day) | 10:00 ET → 20:30 IST | — (private body; headline public) |
| **EIA** | Weekly petroleum status (Wed 10:30 ET), natural-gas storage (Thu 10:30 ET) | → 21:00 IST | Open API |

### 2. India
| Source | What it publishes first | Timing (IST) | Machine-readable |
|---|---|---|---|
| **RBI** (rbi.org.in) | **MPC statement** and resolution (repo, stance, votes), Governor's statement, minutes (14 days later), weekly statistical supplement (forex reserves, Fridays), liquidity (LAF) data, regulations and circulars, FX reference data (via FBIL), DBIE database | Policy 10:00; press conference 12:00 | RSS feeds; DBIE (data.rbi.org.in) |
| **MoSPI** (mospi.gov.in) | **CPI** (base 2024 = 100 from 2026), **IIP**, **GDP** (base 2022-23), PLFS employment, advance release calendar | CPI usually 12th (moved to next working day), 16:00; GDP last working day of Feb/May/Aug/Nov, 16:00 | Press releases; e-Sankhyiki portal/API **[verify]** |
| **Office of Economic Adviser (DPIIT)** | **WPI** inflation; eight core industries | WPI ~14th 12:00 | Press releases |
| **PIB** — Press Information Bureau (pib.gov.in) | Official releases of all ministries (cabinet decisions, schemes, GST collections, trade data, PLI, defence orders) | Continuous | RSS by ministry |
| **Ministry of Finance** (finmin.gov.in, indiabudget.gov.in) | **Union Budget** documents, Economic Survey, monthly economic review, GST notifications (CBIC), customs/excise duty changes | Budget 1 Feb, 11:00 | PDFs |
| **CGA** (cga.nic.in) | Monthly fiscal accounts (deficit, receipts) | Last working day | PDFs |
| **Ministry of Commerce** (commerce.gov.in) | Merchandise trade data | ~15th | Press releases |
| **SEBI** (sebi.gov.in) | Regulations, circulars, board-meeting decisions, orders (enforcement), consultation papers, F&O/market studies | Continuous; board meetings announced | RSS feeds |
| **NSE / BSE** | **Corporate announcements** (results, board outcomes, orders, M&A, management changes, credit ratings, rumour clarifications), shareholding, insider trading (PIT) disclosures, bulk/block deals, FII/DII provisional data, circulars (F&O ban, lot sizes, surveillance) | Continuous; FII/DII provisional ~18:00 | NSE/BSE announcement pages, RSS feeds; XBRL |
| **NSDL FPI Monitor** | Official FPI investment by date and sector | Daily/fortnightly | Web tables |
| **CCIL / FBIL** | G-sec trades and yields; USD/INR reference rate | Daily | Web |
| **Rating agencies** (CRISIL, ICRA, CARE, India Ratings) | Company rating actions (also filed on exchanges) | Event | Web |
| **IMD** | Monsoon forecasts and progress | Apr/May forecasts; daily in season | Web |

### 3. Why primary beats news channels **[Fact/opinion as marked]**
1. **Exact numbers and definitions** **[Fact]**: e.g. CPI headline vs core, YoY vs MoM, base year (India's CPI moved to base 2024 in 2026, so old comparisons break), revisions to the previous month.
2. **Timestamp for backtests** **[Fact]**: the official release time defines `available_at`. A news timestamp can be later or wrong.
3. **Context in the document** **[Fact]**: an MPC resolution includes votes and the stance. A company filing includes the auditor's review and segment tables. Headlines drop these.
4. **No spin** **[Opinion]**: outlets compete on speed and clicks, and headlines can overstate.
5. **Errors happen** **[Fact]**: portals have misreported results (consolidated vs standalone) and later corrected them. Trades made on the wrong headline cannot be undone.
News outlets remain useful for **expectations** (consensus polls), **scoops** (before official
confirmation) and **interpretation**. Use them for those jobs, not as the record.

## Flows / rules / examples (INR)
**CPI day (India)**: MoSPI release at 16:00 IST (after the 15:30 close) → headline 6.09% (Oct 2026, base
2024) → a portal headline compares it with 2023 numbers on the old base (not comparable) → a Retcom rule
using "CPI rose from 5.5% to 6.1%" could be wrong. Always read MoSPI's own table and base note
([growth and inflation](../13-economics-macro/growth-and-inflation.md)).

## Relevance for Retcom
- The news-check workflow ([NEWS-CHECK-WORKFLOW](NEWS-CHECK-WORKFLOW.md)) uses primary sources as the
  record and news outlets as context.
- Future ingestion priority: NSE/BSE announcements → RBI/SEBI/PIB/MoSPI releases → Fed/BLS/BEA/EIA → news wires.

## Sources
- Federal Reserve — FOMC calendars and statements: https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm ; RSS: https://www.federalreserve.gov/feeds/feeds.htm
- BLS — Release schedule: https://www.bls.gov/schedule/ ; CPI schedule: https://www.bls.gov/schedule/news_release/cpi.htm
- BEA — Release schedule: https://www.bea.gov/news/schedule
- SEC — EDGAR: https://www.sec.gov/edgar/search/
- RBI — Press releases and RSS: https://www.rbi.org.in/ ; DBIE: https://data.rbi.org.in/
- MoSPI — Advance release calendar 2026-27: https://www.mospi.gov.in/uploads/documents/releaseCalender/1793948871564-ARC%202026-27%20updated%20till%20October%202026.pdf ; CPI Oct 2026 press release: https://www.mospi.gov.in/uploads/latestreleasesfiles/1794480048335-Press%20Release%20of%20CPI%20for%20October%202026%20.pdf
- PIB — https://pib.gov.in/ ; Union Budget — https://www.indiabudget.gov.in/
- SEBI — https://www.sebi.gov.in/ ; NSE corporate filings — https://www.nseindia.com/companies-listing/corporate-filings-announcements ; BSE announcements — https://www.bseindia.com/corporates/ann.html
