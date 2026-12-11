# Free and Legal Data Sources for the US Market — What Each Gives, Limits, Terms, and How Our Code Can Use It

## Summary
For a later US data-sync feature we can get almost everything except real-time consolidated prices
for free and legally: **fundamentals** from **SEC EDGAR APIs** (XBRL companyfacts, filings index;
10 requests/second, descriptive User-Agent); **macro and rates** from **FRED** (free API key, ~120
requests/minute), the **US Treasury** yield-curve files and **BLS/BEA** (already used by our news
sync); **calendars** from NYSE/Nasdaq pages plus open-source calendar libraries; **universe and halts**
from **Nasdaq Trader** symbol files; **VIX, put/call and options OI** from **Cboe** and **OCC**; **short
interest** from **FINRA**; **futures positioning** from the **CFTC COT**; **factors** from the **Ken
French library**. **Prices** are the hard part: free tiers (Alpaca IEX feed, Finnhub, Alpha Vantage,
Massive/Polygon, Tiingo, Stooq) have tight limits and terms that often forbid redistribution. Real-time
consolidated (SIP) data needs a paid licence. Free-tier numbers below are **[Changes often]** — re-check
each provider's terms before coding.

## Detailed explanation

### 1. Official / public sources
| Source | What it provides | Access and limits | Terms (summary) | Use in Retcom |
|---|---|---|---|---|
| **SEC EDGAR — submissions API** `data.sec.gov/submissions/CIK##########.json` | Company metadata, tickers, every filing with dates/forms | No key; **≤ 10 requests/second** in total; must send a descriptive **User-Agent** header | Public data; fair-access policy; IPs that exceed limits are blocked temporarily | Filing calendar, 8-K alerts (Item 2.02 earnings, 4.02 restatement) |
| **EDGAR — XBRL APIs** `api/xbrl/companyfacts`, `companyconcept`, `frames` | All XBRL facts per company (10-K/10-Q), one concept over time, or one concept across all companies for a period | Same | Same | 10+ year fundamentals for case studies and screens |
| EDGAR bulk files | Nightly `companyfacts.zip`, `submissions.zip`; `company_tickers.json` (ticker → CIK) | Download once per day | Same | Initial backfill without hitting rate limits |
| EDGAR full-text search | Search filing text since 2001 | Web/JSON endpoint | Same | Red-flag keyword search ("material weakness") |
| Form 4 / 13F / 13D data | Insider trades, institutional holdings (XML in filings); SEC also posts quarterly 13F and insider data sets | Same | Same | Insider cluster buys; 13F of chosen investors |
| **FRED** (St. Louis Fed) | 800,000+ series: DGS10, DGS2, T10Y2Y, FEDFUNDS, CPIAUCSL, PCEPI, UNRATE, PAYEMS, BAMLH0A0HYM2 (HY spread), VIXCLS, DEXINUS (USD/INR), DTWEXBGS (broad dollar) | Free API key; **~120 requests/minute** per key **[Changes often]** | Free, but **some series are third-party copyrighted** (e.g., S&P 500 series limited to 10 years; check each series' notes) | Macro regime features; US 10Y and dollar for India pre-open |
| ALFRED (archival FRED) | Vintages (what was known on a date) | Same key | Same | Look-ahead-free macro backtests |
| **US Treasury** | Daily par yield curve (1M–30Y), real yields; Fiscal Data API (debt, auctions) | CSV/XML, no key | Public domain | Yield curve, inversion flag |
| **BLS / BEA** | CPI, NFP, PPI / GDP, PCE | API keys (BLS v2 ~500 queries/day; BEA ~100 requests/min) **[Changes often]** | Public | Already in `news` sync — reuse |
| Federal Reserve Board | H.15 (rates), H.10 (FX), FOMC statements, SEP | Data Download Program (CSV) | Public | FOMC calendar, dot plot |
| **Nasdaq Trader** | Symbol directories `nasdaqlisted.txt`, `otherlisted.txt` (daily), trading-halt RSS, LULD and halt codes | Free HTTP/FTP | Exchange terms; fine for reference use | US universe and ETF flags; halt monitor |
| NYSE / Nasdaq holiday pages | Holidays and early closes 3 years ahead | Web | — | Validate calendar data yearly |
| `exchange_calendars` / `pandas_market_calendars` (Python, open source) | Session times, holidays, early closes for XNYS/XNAS (and NSE/BSE) | Library | Apache-2.0 / MIT | Calendar service (cross-check with NYSE page) |
| **Cboe** | VIX/VIX3M/VVIX daily history (CSV), daily put/call ratios, US equities market-volume summary | Free downloads | Cboe terms; personal/non-commercial redistribution limits | Volatility regime, sentiment |
| **OCC** | Daily volume and open interest by product/series | Free web reports | OCC terms | Options OI for GEX/OPEX features |
| **FINRA** | Short interest (twice monthly), daily Reg SHO short-sale volume files, ATS/OTC transparency (weekly, delayed) | Free files; FINRA Query API (free developer account) | FINRA terms | Short-interest and squeeze-risk features |
| **CFTC** | Commitments of Traders (weekly; Socrata open-data API) | No key needed | Public | ES/NQ positioning, commodity positioning |
| **Ken French Data Library** (Dartmouth) | Fama-French factors (market, SMB, HML, RMW, CMA, momentum), industry portfolios | CSV/zip | Free for research | Factor attribution of US strategies |
| Robert Shiller data (Yale) | S&P 500 CAPE, earnings, dividends since 1871 | XLS | Free for research | Long-run valuation regime |
| OpenFIGI | Identifier mapping (ticker ↔ FIGI) | Free; low rate limit without key | Free | Symbol mapping across vendors |
| S&P DJI / FTSE Russell / Nasdaq index sites | Index methodology, announcements, constituent changes | Web | **Index data is licensed** — levels for display only | Rebalance calendar (manual/announcement watch) |

### 2. Free-tier price APIs (check terms before use) **[Changes often]**
| Provider | Free tier (as reported in 2026) | Notes |
|---|---|---|
| **Alpaca Market Data** | Free plan: real-time **IEX-only** stream, historical bars (SIP history up to 15 minutes ago), ~200 historical calls/minute; SIP real-time needs the paid plan (~$99/month) | IEX ≈ a small share of total volume → use SIP **historical** bars for daily data; an account is required |
| **Finnhub** | ~60 calls/minute; free WebSocket for US trades | Limited history on free plan |
| **Alpha Vantage** | ~25 requests/day | Too small for sync; ok for tests |
| **Massive (formerly Polygon.io)** | ~5 calls/minute; end-of-day and ~2 years history | Rename and limits reported by third parties **[Uncertain]** |
| **Tiingo** | Free tier with daily request caps; EOD prices with long history | Check limits on site **[Uncertain]** |
| **Stooq** | Free EOD CSV downloads | No SLA; data-quality checks needed |
| **Yahoo Finance (unofficial, e.g., yfinance)** | No official API; scraping-like access | Yahoo terms restrict automated use; our repo already uses a Yahoo provider for NSE quotes — **personal-use only, not for a public app** **[Opinion — legal check before launch]** |
| IEX Cloud | **Shut down in Aug 2024** | Do not plan around it |

### 3. Licensing rules that matter
- **[Fact]** Real-time exchange data (SIP or direct feeds) is licensed; **displaying** it to other users
  or **redistributing** it requires exchange agreements and fees. Delayed (15-minute) data has lighter
  terms. EOD data from vendors is usually licensed for personal use only.
- **[Fact]** SEC, FRED (most series), Treasury, BLS, BEA, CFTC data are public, but FRED marks some
  series as copyrighted by the source (S&P, ICE BofA indices).
- **[Fact]** Our rule (CLAUDE.md): **do not send personal details** (name, e-mail) in requests. EDGAR asks
  for a User-Agent with contact details — use a **generic project contact address** set in `.env`, not a
  personal e-mail, and never hard-code it.

## Formulas / examples (USD)
```
# EDGAR request budget
requests_needed      = n_companies × endpoints_per_company
min_seconds          = requests_needed / 10                         # ≤ 10 req/s overall
# FRED budget
min_minutes          = n_series / 120
# Data freshness check (US daily bars)
expected_bar_date    = last NYSE session date ≤ now (America/New_York)
stale                = latest_bar_date < expected_bar_date
# Adjusted close (split + dividend), backward adjustment factor
adj_factor_t         = Π over events after t of (1 − dividend/close_before_ex) × (1 / split_ratio)
```
Worked example (EDGAR backfill): S&P 500 universe = 503 share classes ≈ 500 CIKs; 2 calls each
(submissions + companyfacts) = 1,000 requests → at 8 requests/second (safety margin) ≈ **125 seconds**.
Better: download the nightly `companyfacts.zip` once and only call the API for changes.

Worked example (sync timing in IST): US close 16:00 ET = 02:30 IST (winter). Vendors finalise EOD bars
~30–60 minutes later → schedule the US EOD job at **04:00 IST** (03:00 IST in US summer); EDGAR filings
after the close appear the same evening ET → poll submissions at 04:00 and 07:00 IST.

## How to use it in trading/investing (plan for a later US data-sync feature)
- **[Strategy] Recommended free stack** for v1 (personal use):
  1. **Universe**: Nasdaq Trader symbol files + EDGAR `company_tickers.json` (ticker → CIK).
  2. **Calendar**: `exchange_calendars` XNYS, checked against the NYSE holiday page each January.
  3. **Daily prices**: Alpaca historical **SIP daily bars** (free account) as primary; Stooq or Tiingo
     as cross-check; store source + licence tag per row.
  4. **Fundamentals**: EDGAR companyfacts (bulk zip nightly + API for new filings).
  5. **Events**: EDGAR submissions (8-K items, Form 4, 13D) + earnings dates from company 8-Ks.
  6. **Macro/rates**: FRED + Treasury (+ existing BLS/BEA in `news`).
  7. **Volatility/positioning**: Cboe VIX CSV, Cboe put/call, OCC OI, FINRA short interest, CFTC COT.
  8. **Factors**: Ken French library (monthly).
- Follow the existing [data-engineering](../23-financial-data/data-engineering.md) rules: UTC storage,
  Decimal money, currency code `USD` on every amount, provenance, versioned restatements,
  survivorship-free universe (keep delisted CIKs).
- Rate limiting: reuse the Redis/memory rate limiter pattern from `retcom_market.md`; back off on HTTP 429.
- Never commit downloaded bulk data; store under `data/raw/` (git-ignored) or the database.

## Limitations and common mistakes
- Treating IEX-only volume as total volume.
- Using split-adjusted but not dividend-adjusted prices for long-term returns (or the reverse for
  price-level signals like stops).
- Ignoring XBRL restatements (the same period can have several values; keep the filing date).
- Hitting EDGAR without a User-Agent (requests get blocked).
- Building a public product on personal-use data terms.

## Sources
- SEC — Accessing EDGAR data (fair access, 10 req/s, User-Agent): https://www.sec.gov/os/accessing-edgar-data
- SEC — EDGAR application programming interfaces (data.sec.gov): https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- SEC — Developer resources: https://www.sec.gov/developer
- SEC — Financial statement and notes data sets: https://www.sec.gov/dera/data/financial-statement-and-notes-data-set
- FRED — API documentation: https://fred.stlouisfed.org/docs/api/fred/
- FRED — Terms of use: https://fred.stlouisfed.org/legal/
- US Treasury — Daily treasury par yield curve rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve
- US Treasury — Fiscal Data API: https://fiscaldata.treasury.gov/api-documentation/
- BLS — API: https://www.bls.gov/developers/
- BEA — API: https://apps.bea.gov/api/signup/
- Nasdaq Trader — Symbol directory definitions: https://www.nasdaqtrader.com/trader.aspx?id=symboldirdefs
- exchange_calendars (GitHub): https://github.com/gerrymanoim/exchange_calendars
- pandas_market_calendars (GitHub): https://github.com/rsheftel/pandas_market_calendars
- Cboe — VIX historical data: https://www.cboe.com/tradable_products/vix/vix_historical_data/
- Cboe — Daily options market statistics: https://www.cboe.com/us/options/market_statistics/daily/
- OCC — Volume and open interest: https://www.theocc.com/market-data/market-data-reports/volume-and-open-interest
- FINRA — Data catalog (short interest, Reg SHO daily files): https://www.finra.org/finra-data
- CFTC — Commitments of Traders: https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm
- Kenneth R. French — Data library: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
- Robert Shiller — Online data: http://www.econ.yale.edu/~shiller/data.htm
- OpenFIGI — API: https://www.openfigi.com/api
- Alpaca — About Market Data API (plans and limits): https://docs.alpaca.markets/docs/about-market-data-api
- Finnhub — API documentation: https://finnhub.io/docs/api
- Alpha Vantage — Documentation and premium page: https://www.alphavantage.co/documentation/
- Tiingo — Pricing: https://www.tiingo.com/about/pricing
- Dev.to — Free stock APIs 2026 tested (secondary): https://dev.to/tildalice/free-stock-apis-2026-setup-cost-rate-limits-tested-2o34
