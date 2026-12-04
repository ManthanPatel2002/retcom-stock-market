# News Sources — US and Global

## Summary
Indian markets react overnight to US and global news: Fed decisions, US inflation and jobs
data, the dollar and US yields, crude oil, and geopolitics ([global factors](../10-global-markets/global-factors-india.md)).
This guide lists the main **US/global news sources** with what each is good for, how fast and
reliable it is, whether it is paywalled, and whether it offers **RSS or an API** (useful for a
future news feature). **Primary official sources** (Fed, BLS, BEA, Treasury, SEC) are in
[primary sources](primary-sources.md) and always beat any news outlet for data releases.
**Note:** the user's own list of sources was left as a placeholder in the Part 6 request, so
**every source below was added by Claude** (as of 5 Dec 2026). Paywall and RSS/API details change
often **[Changes often — verify before building on them]**.

## Details

### 1. Wire services and financial news (fastest)
| Source (added by Claude) | URL | Covers | Speed | Reliability | Paywall | RSS / API | Best used for |
|---|---|---|---|---|---|---|---|
| Reuters | https://www.reuters.com/markets/ | Global markets, macro, companies, geopolitics, commodities | Seconds–minutes (wire) | Very high; corrections published | Metered/subscription on site | Public RSS discontinued (2020); paid feeds via LSEG | Fast, neutral breaking news; central-bank and oil headlines |
| Bloomberg | https://www.bloomberg.com/markets | Markets, macro, companies, data | Seconds (Terminal) / minutes (web) | Very high | Hard paywall; Terminal is expensive | Terminal/B-PIPE APIs (paid) | Market-moving scoops; professional consensus |
| Associated Press (AP) | https://apnews.com/hub/business | General + business, US politics, wars | Minutes | Very high | Free | Public feeds limited; AP API (paid) | Verifying geopolitical/political events |
| Dow Jones / WSJ | https://www.wsj.com/finance | US companies, Fed reporting ("Fed whisperer" stories), markets | Minutes | High | Paywall | Dow Jones Newswires (paid); some RSS | Fed-expectation stories; US corporate news |
| Financial Times | https://www.ft.com/markets | Global finance, Europe, policy | Minutes–hours | High | Paywall | Limited RSS | Analysis; European/UK policy |
| CNBC | https://www.cnbc.com/markets/ | US markets live, earnings, Fed | Minutes (live blogs) | Medium–high (TV interviews = opinions) | Mostly free (CNBC Pro paywalled) | RSS available | US session live updates, earnings reactions |
| MarketWatch / Barron's | https://www.marketwatch.com/ | US markets, personal finance | Minutes | Medium–high | Partial paywall | RSS available | Quick US market wraps |
| Yahoo Finance | https://finance.yahoo.com/ | Aggregated news, quotes, calendars | Minutes | Medium (aggregator) | Free (premium tier) | Unofficial APIs only (terms!) | Quick checks; earnings calendar |
| Investing.com | https://www.investing.com/economic-calendar/ | Global economic calendar with consensus/actual | Real time | Medium–high for calendar | Free with ads | No official API | Calendar view, consensus numbers |
| Trading Economics | https://tradingeconomics.com/calendar | Calendar, forecasts, historical macro data | Minutes | Medium–high | Free + paid | Paid API | Macro history across countries |

### 2. Central banks, markets data and specialist outlets
| Source (added by Claude) | URL | Covers | Best used for | Paywall / API |
|---|---|---|---|---|
| CME FedWatch | https://www.cmegroup.com/markets/interest-rates/cme-fedwatch-tool.html | Market-implied Fed rate probabilities | "What is priced in" before FOMC | Free |
| ECB / BoE / BoJ / PBoC sites | ecb.europa.eu, bankofengland.co.uk, boj.or.jp, pbc.gov.cn | Rate decisions | Global rate moves (yen carry trades, dollar) | Free; RSS on most |
| OPEC | https://www.opec.org/ | OPEC+ decisions, Monthly Oil Market Report | Crude supply news | Free |
| EIA (US Energy Information Administration) | https://www.eia.gov/ | Weekly crude/natural gas inventories, STEO | MCX crude/natural gas; OMC stocks | Free; open API |
| IEA | https://www.iea.org/ | Oil Market Report, energy outlook | Medium-term oil views | Partly paywalled |
| FRED (St. Louis Fed) | https://fred.stlouisfed.org/ | US and global macro time series | Historical data, charts | Free; open API |
| IMF / World Bank | imf.org, worldbank.org | WEO forecasts, country reports | Long-term macro context | Free; APIs |
| CFTC Commitments of Traders | https://www.cftc.gov/ | Weekly futures positioning | Commodities, currencies positioning | Free |
| Nikkei Asia / SCMP | asia.nikkei.com, scmp.com | Japan/China business and policy | Asian session context | Paywall |

### 3. Speed vs reliability (how to read headlines)
| Tier | Example | Rule |
|---|---|---|
| 1. Official release | Fed statement, BLS CPI | Act on it (it is the event) |
| 2. Wire flash | Reuters/Bloomberg "BREAKING" | Usually correct; wait for the official document if possible |
| 3. Sourced reports | "people familiar with the matter" (WSJ, Bloomberg) | Market moves on them; treat as probability, not fact |
| 4. TV/analyst commentary | CNBC interviews | Opinion |
| 5. Social media, X/Telegram | Unverified posts | Never act without tier 1–2 confirmation ([impact playbook](news-impact-playbook.md#6-verifying-news)) |

## Flows / rules / examples (INR)
**Timing for an Indian user (IST, winter / US standard time)**: US data at 08:30 ET → **19:00 IST**
(18:00 IST during US daylight time, mid-March to early November). FOMC statement at 14:00 ET →
**00:30 IST** next day (23:30 IST in summer). MCX gold/silver/crude react live. Nifty reacts at the next
09:15 open (GIFT Nifty trades overnight and shows the likely gap).

## Relevance for Retcom
- For a future news feature: prefer **official RSS/APIs** (Fed, BLS, BEA, EIA, FRED, SEC EDGAR) and
  licensed wire feeds. Scraping paywalled sites breaks their terms.
- Store every headline with **source tier, timestamp (UTC), and region**, so the engine can weigh it.

## Sources
- Reuters — Markets: https://www.reuters.com/markets/ ; Reuters RSS discontinuation (2020) reported widely, e.g. Nieman Lab: https://www.niemanlab.org/
- Bloomberg — https://www.bloomberg.com/professional/ (Terminal/data products)
- CME Group — FedWatch tool: https://www.cmegroup.com/markets/interest-rates/cme-fedwatch-tool.html
- EIA — Open data API: https://www.eia.gov/opendata/ ; FRED API: https://fred.stlouisfed.org/docs/api/fred/
- CNBC RSS: https://www.cnbc.com/rss-feeds/
- Investing.com economic calendar: https://www.investing.com/economic-calendar/ ; Trading Economics calendar: https://tradingeconomics.com/calendar
