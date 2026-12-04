# Research Platforms and Tools — Which Source for Which Question, and How Far to Trust It

## Summary
Research uses two kinds of platforms. **Official/primary** sources (exchanges, regulators, RBI,
AMFI, MCA, Income Tax Department, depositories, NISM) are the **truth** for rules, filings and
official data; they are slower to use. **Third-party** platforms (Screener.in, Trendlyne, Tickertape,
TradingView, Moneycontrol, Value Research, Investing.com and broker tools) are faster and convenient,
but they **re-process** data, may differ in definitions (TTM, consolidated vs standalone, adjusted
prices) and may contain errors or delays. Rule: **discover on third-party tools, confirm on primary
sources**, and never copy their data into our product without a licence. News sources and their
reliability tiers are in [Indian sources](../news/sources-india.md) and
[global sources](../news/sources-us-global.md); official document links in [primary sources](../news/primary-sources.md).

## Detailed explanation

### 1. Official / primary sources
| Source | Use it for | Notes |
|---|---|---|
| NSE (nseindia.com) | Announcements, results, shareholding, bulk/block deals, F&O data, circulars, bhavcopy, holidays | Primary for NSE-listed data; site blocks heavy scraping; data licensing via NSE Data & Analytics |
| NSE Indices (niftyindices.com) | Index methodology, constituents, factsheets, P/E, TRI | Primary for Nifty indices |
| BSE (bseindia.com) | Announcements (often first), SME, Sensex, corporate actions | Primary |
| SEBI (sebi.gov.in) | Regulations, circulars, orders, consultation papers, investor education, SCORES | Primary for rules; check effective dates |
| RBI (rbi.org.in) and DBIE | Policy, liquidity, banking data, FSR, forex reserves | Primary |
| AMFI (amfiindia.com) | NAVs, AUM, monthly flows, market-cap category list | Primary for MF data |
| MCA (mca.gov.in) | Company filings (annual returns, charges, directors) | Paid/per-document access for some filings |
| Income Tax Department (incometaxindia.gov.in, incometax.gov.in) | Act text, circulars, AIS/26AS | Primary for tax |
| NSDL / CDSL | FPI monitor (NSDL), demat statistics, CAS | Primary |
| NISM, NSE Academy | Structured certification material | Education |
| MoSPI, Office of the Economic Adviser | CPI, GDP, IIP, WPI | Primary macro |
| CCIL / FBIL | Bond yields, reference rates | Primary for debt/FX reference |

### 2. Third-party research tools
| Tool | Best for | Watch out for |
|---|---|---|
| Screener.in | 10-yr financials, ratios, custom screens, peer tables, annual-report links | Definitions (TTM, consolidated toggle); restated numbers; user screens are opinions |
| Trendlyne | Screeners, results summaries, DVM-style scores, superstar portfolios, analyst estimates | Proprietary scores are black boxes — do not use as facts |
| Tickertape | Stock/MF screeners, valuation charts | Same |
| TradingView | Charts, indicators, Pine Script prototyping, alerts | Indicator defaults differ across platforms; data feed may be delayed without paid NSE feed |
| Moneycontrol / ET Markets | Quick news, live prices, results calendar | News speed vs accuracy; use primary filing for numbers |
| Value Research / Morningstar India | MF portfolios, ratings, rolling returns | Ratings are backward-looking |
| Chittorgarh | IPO calendars, subscription, GMP reports | GMP is unofficial and manipulable |
| Investing.com | Global indices, commodities, economic calendar | Check times/timezones and revisions |
| Zerodha Varsity and broker education | Concept learning | Educational; verify rules on SEBI/NSE |
| Broker platforms (Kite, Upstox, Groww, Angel One) | Execution, option chains, margins calculators | Margin numbers are broker-specific; see [brokers](../brokers/END-TO-END-REPORT.md) |

### 3. Reliability ladder **[Strategy — engine policy]**
`exchange/regulator filing > company document (annual report, presentation) > licensed data vendor > reputable news wire > third-party portal > TV/social media`.
When two sources disagree, use the higher one and record the disagreement.

## Formulas / examples (INR)
Example check: a screener shows P/E 18 for a company; the NSE filing shows TTM EPS ₹42 (consolidated)
and price ₹840 → P/E = 840 / 42 = **20**. The screener used standalone EPS (₹46.7). Always state which
basis the app uses (we use consolidated unless noted).

## How to use it in trading/investing
- Research workflow: idea from a screener → verify financials in filings/annual report → compute in our
  own engine from our data store → write report with primary citations.
- Product rule: our app shows **our** computed numbers from licensed/official data, not scraped third-party values.

## Common mistakes
- Quoting a portal's number as fact without checking the filing.
- Comparing ratios across portals that use different definitions.
- Scraping portals in breach of their terms.

## Sources
- NSE: https://www.nseindia.com/ ; NSE Indices: https://www.niftyindices.com/
- BSE: https://www.bseindia.com/
- SEBI: https://www.sebi.gov.in/ ; RBI DBIE: https://dbie.rbi.org.in/
- AMFI: https://www.amfiindia.com/ ; MCA: https://www.mca.gov.in/
- Income Tax Department: https://www.incometaxindia.gov.in/ ; NSDL FPI: https://www.fpi.nsdl.co.in/
- MoSPI: https://www.mospi.gov.in/ ; NISM: https://www.nism.ac.in/
- Screener.in: https://www.screener.in/ ; Trendlyne: https://trendlyne.com/ ; Tickertape: https://www.tickertape.in/ ; TradingView: https://www.tradingview.com/
- Value Research: https://www.valueresearchonline.com/ ; Zerodha Varsity: https://zerodha.com/varsity/
