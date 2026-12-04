# Data Inputs Catalogue — What the Engine Needs, From Where, How Often, and Pitfalls

## Summary
Every rule in this knowledge base depends on data. This catalogue lists each **input**, the
**source** (official first), **frequency/timing**, the **files that use it**, and the
**point-in-time pitfalls** that silently break backtests (survivorship, restatements,
look-ahead, corporate actions, series breaks). Rule values that change (lot sizes, margins,
STT, bands) follow the separate [rules-data spec](../02-official-sources/rules-data-spec.md);
company financials follow the [case-study data spec](../12-company-analysis/case-study-data-spec.md).
**[Fact]** Many NSE pages block automated scraping. Licensed data vendors or broker APIs (under
their terms of use) are the practical route; check licences before storing or redistributing data.

## Detailed explanation

### 1. Market data
| Input | Source (preferred → fallback) | Frequency / time (IST) | Used by | Pitfalls |
|---|---|---|---|---|
| Daily OHLCV, delivery qty (cash) | NSE/BSE bhavcopy (end of day) → vendor | Daily ~18:00 | All TA, breadth, RS | Unadjusted for corporate actions; series change (EQ/BE/BZ); closing method change on 3 Aug 2026 (CAS) |
| Intraday bars / ticks | Broker API / licensed vendor | Real time | Intraday playbook, VWAP, profile | Gaps in feed; time zone; auction prints |
| Pre-open indicative price & imbalance | Exchange/broker feed | 09:00–09:08 | Gap logic | — |
| F&O bhavcopy (futures/options OHLC, OI) | NSE F&O bhavcopy | Daily | OI, PCR, basis, rollover | Contract adjustments; lot-size changes |
| Option chain snapshots (bid/ask, IV, OI) | Broker API | Intraday (store fixed times) | IV, Greeks, liquidity filter | Use mid, not LTP; stale quotes |
| India VIX | NSE | Real time / daily | Regime | — |
| Participant-wise OI, FII/DII cash flows | NSE reports | Daily evening | Positioning | Provisional vs final figures |
| MWPL / ban list, ASM/GSM/ESM lists, price bands | NSE/BSE | Daily (before open) | Universe filters | Must be dated (as-of) |
| Bulk/block deals, insider (PIT), SAST, pledges | NSE/BSE filings | Daily / event | Block-bulk file, red flags | Names vary; entity mapping needed |
| Index constituents and changes | NSE Indices / Asia Index | Semi-annual + ad hoc | Universe, breadth | **Survivorship** — keep historical membership |
| Corporate actions | NSE/BSE corporate actions + F&O adjustment circulars | Event | Adjustments | Ex-date = record date (T+1) |
| Commodity futures (MCX) | MCX bhavcopy / vendor | Daily / real time | Commodities playbook | Contract rolls → build back-adjusted continuous series |
| Global benchmarks (S&P 500, Nasdaq, DXY, US 10Y, Brent, COMEX, LME, GIFT Nifty) | Vendor / exchange sites | Daily / real time | Global factors, macro matrix | Time-zone alignment (US close → next India open) |

### 2. Fundamental and corporate data
| Input | Source | Timing | Pitfalls |
|---|---|---|---|
| Quarterly results (P&L, segment), half-yearly balance sheet | Exchange filings (XBRL) | Within 45/60 days of quarter end | Use **as-reported** with filing timestamp; restatements later |
| Annual reports (notes, RPT, contingent liabilities, auditor report) | Company/exchange | Yearly | Parsing PDFs; manual review for red flags |
| Shareholding pattern (promoter, FPI, DII, pledge) | Exchange filings | Quarterly (within 21 days) | — |
| Consensus estimates | Commercial vendors | Continuous | Licence; survivorship of estimates |
| Credit ratings | Rating agencies' sites | Event | — |

### 3. Macro data
| Input | Source | Timing | Pitfalls |
|---|---|---|---|
| CPI (base 2024), WPI, IIP, GDP (base 2022-23) | MoSPI / DPIIT | Monthly/quarterly (calendar) | **Vintages**: store first release; base-year breaks |
| Repo, SDF/MSF, CRR, liquidity (LAF), WACR, G-sec yields, forex reserves, credit growth | RBI (DBIE, press releases, WSS) | Daily–fortnightly | — |
| PMI | S&P Global (HSBC India) | Monthly | Licensing (headline is public) |
| GST collections, CGA fiscal data, Budget | Finance Ministry / CGA | Monthly / yearly | BE vs RE vs actuals |
| Trade, BoP | Commerce Ministry / RBI | Monthly / quarterly | Revisions |
| Monsoon rainfall | IMD | Daily (season) | — |

### 4. Point-in-time rules (apply to every input) **[Fact — required for honest backtests]**
```
each record: value, as_of (event time), available_at (when we could have known it), source, vintage
backtest join: use only rows with available_at ≤ decision_time
never overwrite: append corrections as new vintages
universe on date d = constituents/listing status as of d (include later-delisted stocks)
prices: store raw + adjustment factors; derive adjusted series on read
```

## Formulas / examples (INR)
Results filed Friday 13 Nov 2026 at 17:40 IST → `available_at = 2026-11-13T12:10Z` → usable for a
decision at the next open (Monday 16 Nov 2026, 09:15 IST), not for the 13 Nov close. A backtest that
uses it on 13 Nov's close has look-ahead and will overstate PEAD returns.

## How to use it in trading/investing
- Build ingestion in this order: bhavcopy + corporate actions → F&O bhavcopy → filings → macro →
  intraday feeds. Each later playbook depends on the earlier inputs.
- Monitor feeds: missing-day checks, outlier checks (|return| > 25% without a corporate action →
  flag), and reconciliation with a second source monthly.

## Common mistakes
- Using today's index constituents for history.
- Using revised macro data in backtests.
- Treating vendor-adjusted prices as raw (double adjustment).

## Sources
- NSE — Reports archive (bhavcopy, F&O, participant OI, bulk/block): https://www.nseindia.com/all-reports
- BSE — Market data and corporate filings: https://www.bseindia.com/
- RBI — Database on Indian Economy (DBIE): https://data.rbi.org.in/
- MoSPI — Data releases and advance release calendar: https://www.mospi.gov.in/
- MCX — Bhavcopy and contract specifications: https://www.mcxindia.com/
- López de Prado, M. *Advances in Financial Machine Learning* (2018) — point-in-time data, survivorship.
