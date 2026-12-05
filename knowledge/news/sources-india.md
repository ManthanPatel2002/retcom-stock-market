# News Sources — India

## Summary
Indian stock-level moves are driven by **company announcements** (results, orders, M&A,
management changes, all first filed on NSE/BSE), **RBI** policy and data, **government**
decisions (PIB, Finance Ministry, Budget), **SEBI** rules, and **flows** (FII/DII data). This guide
lists the main Indian news sources: business newspapers and portals, TV channels, specialist
outlets and data portals. For each it gives coverage, speed, reliability, paywall, RSS/API and
best use. Official primary sources (RBI, MoSPI, PIB, MoF, SEBI, exchange filings) are in
[primary sources](primary-sources.md). **Note:** the user's list was a placeholder, so **every source
below was added by Claude** (as of 5 Dec 2026). Paywall/RSS details **[Changes often — verify]**.

## Details

### 1. Business news (text)
| Source (added by Claude) | URL | Covers | Speed | Reliability | Paywall | RSS / API | Best used for |
|---|---|---|---|---|---|---|---|
| The Economic Times (ET Markets) | https://economictimes.indiatimes.com/markets | Markets, companies, policy, IPOs | Minutes | Medium–high (volume-heavy; check headlines vs filings) | ET Prime paywall for analysis | RSS available | Broad daily coverage; market live blog |
| Business Standard | https://www.business-standard.com/markets | Policy, economy, companies | Minutes–hours | High | Partial paywall | RSS available | Policy and regulatory reporting (RBI, SEBI, MoF) |
| Mint (Livemint) | https://www.livemint.com/market | Markets, economy, personal finance | Minutes–hours | High | Partial paywall | RSS available | Explainers, policy stories |
| Moneycontrol | https://www.moneycontrol.com/news/business/markets/ | Markets live, results, stock news, data | Minutes | Medium–high | Moneycontrol Pro for some content | RSS available | Results-day coverage, stock pages, corporate-action calendars |
| The Hindu BusinessLine | https://www.thehindubusinessline.com/markets/ | Markets, commodities, agri | Hours | High | Partial paywall | RSS available | Commodities and agriculture |
| Financial Express | https://www.financialexpress.com/market/ | Markets, economy | Minutes–hours | Medium–high | Free | RSS available | Policy and economy |
| NDTV Profit (formerly BQ Prime) | https://www.ndtvprofit.com/ | Markets, companies, deals | Minutes | Medium–high | Free | RSS available | Deal/block-trade news, brokerage-call roundups |
| Reuters India / Bloomberg India | reuters.com/world/india ; bloomberg.com | RBI/government scoops, FX, bonds | Seconds–minutes | Very high | Paywall (Bloomberg) | Paid feeds | Rupee, bonds, RBI-sourced stories |
| The Ken / The Morning Context | the-ken.com ; themorningcontext.com | Deep business investigations | Days | High (long-form) | Paywall | — | Long-term investing context, governance questions |

### 2. TV and video (fast but opinion-heavy)
| Source (added by Claude) | URL | Best used for | Caution |
|---|---|---|---|
| CNBC-TV18 / CNBC Awaaz | https://www.cnbctv18.com/ | Live market hours, management interviews on results day | "Sources say" items and buy/sell calls by guests are opinions; some past SEBI actions involved TV stock tips (front-running cases) |
| ET Now / ET Now Swadesh | https://www.etnownews.com/ | Same | Same |
| Zee Business | https://www.zeebiz.com/ | Same, Hindi | Same |

### 3. Data and specialist portals
| Source (added by Claude) | URL | Use |
|---|---|---|
| NSE — corporate announcements, FII/DII provisional data, bulk/block deals | https://www.nseindia.com/companies-listing/corporate-filings-announcements | **Primary**: see [primary sources](primary-sources.md) |
| BSE — corporate announcements | https://www.bseindia.com/corporates/ann.html | **Primary** |
| NSDL FPI Monitor | https://www.fpi.nsdl.co.in/ | Official FPI flows (daily/fortnightly, by sector) |
| Trendlyne / Tickertape / Screener.in | trendlyne.com, tickertape.in, screener.in | Fundamentals, results summaries, alerts (third-party data; check the original filing) |
| Value Research / Morningstar India | valueresearchonline.com | Mutual-fund news and data |
| Chittorgarh | https://www.chittorgarh.com/ | IPO calendar, subscription data |
| CCIL / FBIL | ccilindia.com ; fbil.org.in | Bond yields, reference rates (USD/INR FBIL reference) |
| IMD | https://mausam.imd.gov.in/ | Monsoon forecasts (rural, FMCG, agri) |

### 3a. NSE official RSS feeds and NSE terms (checked 5 Dec 2026)
- **[Fact]** nseindia.com now redirects to **nseindia.in**. Its Terms of Use say users are "prohibited to conduct any
  systematic or automated data collection activities (including scraping, data mining, data extraction and data
  harvesting)". So we do not scrape or browser-automate NSE pages.
- **[Fact]** NSE publishes 23 RSS feeds (list page: https://www.nseindia.in/static/rss-feed), all at
  `https://nsearchives.nseindia.com/content/RSS/<file>.xml`: Online_announcements, Annual_Reports, Board_Meetings,
  brsr, Corporate_action, Corporate_Governance, Daily_Buyback, Financial_Results, Integrated_Filing_Financials,
  InsiderTrading, Investor_Complaints, Offer_Documents, Related_Party_Trans, Sast_Regulation29, Sast_Regulation31,
  Sast_ReasonForEncumbrance, Secretarial_Compliance, Share_Transfers, Shareholding_Pattern, Statement_Of_Deviation,
  Unitholding_Patterns, Voting_Results, Circulars.
- **[Fact]** These feeds cover filings only. FII/DII flows, participant-wise OI and bulk/block deals are **not** in the RSS list.
- **[Changes often]** On 5 Dec 2026, every feed timed out for a non-browser client with an honest User-Agent (Akamai CDN).
  They are configured in the news sync as disabled. `python -m retcom_market.news probe` re-checks them.

### 4. Reliability notes **[Opinion, based on observed practice]**
- **Headline ≠ filing.** Portals publish within minutes of an exchange filing, sometimes with
  wrong numbers (standalone vs consolidated, YoY vs QoQ). Always open the filing.
- **"Sources say" stories** about block deals, stake sales and M&A move stocks. SEBI's **rumour
  verification** rule requires the top listed companies to confirm, deny or clarify market-moving
  rumours in mainstream media within 24 hours (LODR Reg. 30(11), phased in 2024 for the top 100, then the top 250).
- **Telegram/WhatsApp "tips"** are a known pump-and-dump channel. SEBI has acted against such
  operators repeatedly. Never use them.

## Flows / rules / examples (INR)
**Results-day sequence (typical)**: board meeting ends → company files results on NSE/BSE (PDF/XBRL,
timestamped) → portals flash headlines within 1–5 minutes → TV interviews the management → brokerages'
notes the next morning. A trader reading only a portal headline at 15:20 might see "profit up 40%", while
the filing shows a one-time gain and flat operating profit ([earnings quality](../03-fundamental-analysis/earnings-quality-red-flags.md)).

## Relevance for Retcom
- Build news ingestion from **exchange announcements first** (free, official, timestamped), then RBI/SEBI/PIB
  RSS, then licensed news. Treat portals and TV as low-weight signals.
- Show the **source and time** of every news item next to a recommendation.

## Sources
- SEBI — LODR amendment on verification of market rumours (Reg 30(11)); SEBI circular May 2024 on industry standards for rumour verification: https://www.sebi.gov.in/legal/circulars/
- NSE — Corporate filings and announcements: https://www.nseindia.com/companies-listing/corporate-filings-announcements
- NSDL — FPI Monitor: https://www.fpi.nsdl.co.in/
- Economic Times RSS: https://economictimes.indiatimes.com/rss.cms ; Moneycontrol RSS: https://www.moneycontrol.com/rss/ ; Business Standard RSS: https://www.business-standard.com/rss-feeds/listing ; Livemint RSS: https://www.livemint.com/rss
- FBIL — Reference rates: https://www.fbil.org.in/ ; CCIL — https://www.ccilindia.com/
