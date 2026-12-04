# Financial Data Engineering — Price, Fundamental, Derivatives and Macro Data; Quality, Calendars, Provenance, Licensing

## Summary
The suggestions can only be as good as the data. This file sets the **data model and quality
rules** for the three stores the platform needs: (A) **knowledge** (this knowledge base, for retrieval),
(B) **historical financial data** (OHLCV, fundamentals, corporate actions, option chains, macro —
point-in-time), and (C) **live market data** (ticks, depth, live option chain, news). The main
dangers are **look-ahead bias** (using data before it was available), **survivorship bias**
(only today's listed stocks), **unadjusted corporate actions** (fake crashes on bonus ex-dates),
**timezone mistakes**, **silent vendor corrections**, and **licensing breaches** (exchange data may
not be redistributed without a licence). What each strategy needs is listed in the
[data inputs catalogue](../20-recommendation-playbooks/data-inputs-catalogue.md); how brokers source
live data is in [market data and charts](../brokers/market-data-and-charts.md).

## Detailed explanation

### 1. Core datasets and fields
| Dataset | Key fields | Granularity | Notes |
|---|---|---|---|
| Equity OHLCV (EOD) | isin, symbol, series, date, open, high, low, close, last, prev_close, volume, turnover (₹), trades, **delivery_qty, delivery_pct** | Daily | NSE/BSE bhavcopy + delivery files; symbol changes → key on **ISIN** |
| Intraday candles | ts (UTC), o/h/l/c, volume, VWAP | 1/3/5/15/30/60-min | Build from ticks or vendor; session = 09:15–15:30 IST plus auction sessions |
| Adjusted series | adj factors per corporate action | Derived | Store raw + factors; adjust on read ([CA adjustments](../19-events/corporate-action-adjustments.md)) |
| Derivatives | contract (underlying, expiry, strike, type), OHLC, settle price, OI, ΔOI, volume, IV (computed), Greeks (computed), lot size | Daily + intraday snapshots | Lot sizes/expiry days change — store as dated rules ([rules spec](../02-official-sources/rules-data-spec.md)) |
| Index data | level, TRI level, constituents + weights with effective dates | Daily | Point-in-time constituents (survivorship) |
| Fundamentals | standalone & consolidated P&L, BS, CF lines; period, **filing_date**; restatement flag | Quarterly/annual | Use `available_at = filing timestamp`, never period end |
| Shareholding | promoter %, pledge %, FPI/DII/MF/retail % | Quarterly | Filing date matters |
| Corporate actions & events | see [corporate actions](../01-history-and-basics/corporate-actions.md) event record | Event | |
| Macro | CPI, WPI, IIP, GDP, PMI, repo, 10Y yield, USD-INR, Brent, gold, FPI/DII flows, forex reserves | Release-based | Store **release vintages** (first print vs revised) |
| News | URL, publisher, published_ts, fetched_ts, company tags, event type, tier | Event | Scoring in [news impact](../news/news-impact-playbook.md) §7 |

### 2. Quality rules (run on every load) **[Strategy — engine policy]**
| Check | Rule |
|---|---|
| Schema | Types, required fields, unknown fields rejected (Pydantic) |
| OHLC sanity | `low ≤ min(open, close) ≤ max(open, close) ≤ high`; prices > 0; volume ≥ 0 |
| Price band | `abs(close / prev_close − 1)` ≤ band + tolerance, unless a corporate action or listing day explains it |
| Missing data | Trading day in exchange calendar but no row → flag (suspension? holiday? vendor gap?) |
| Duplicates | Unique key (isin, date, series) / (contract, ts) |
| Stale data | Same OHLCV as previous day for liquid stock → flag |
| Corporate-action jump | Price ratio near split/bonus ratio on ex-date → must have a CA record |
| Cross-source check | NSE vs BSE close within tolerance; vendor vs exchange file |
| Freshness | Latest timestamp vs expected; alert if late |
| Outliers | Robust z-score on returns > 8 → manual review **[Opinion]** |

### 3. Time, calendars and identifiers
- **[Fact]** Store all timestamps in **UTC** (timezone-aware); display in IST (UTC+5:30, no DST).
  US data shifts by an hour when the US changes DST — convert from the exchange's own timezone.
- Maintain an **exchange calendar** table (trading holidays, special sessions such as Muhurat trading,
  Budget-day Saturday sessions, half days) per exchange and segment ([trading hours](../02-official-sources/trading-hours-and-sessions.md)).
- Key securities on **ISIN**; keep symbol history (renames, mergers). F&O contracts keyed by
  (underlying, expiry, strike, option type), with adjusted-contract flags.

### 4. Biases to prevent
| Bias | Cause | Fix |
|---|---|---|
| Look-ahead | Using results before filing time; using today's close for a decision made at 15:00 | `available_at ≤ decision_time` join; intraday decisions use only bars closed before that time |
| Survivorship | Universe = today's listed stocks | Point-in-time universe including delisted/suspended |
| Restatement | Fundamental values changed later | Keep each vintage |
| Adjustment drift | Re-adjusting history changes old signals | Store factors; record which factor set a backtest used |
| Data-snooping | Testing many variants on the same data | See [robustness testing](../17-quant/robustness-testing.md) |

### 5. Provenance, versioning and corrections
```
every row: source (exchange file / vendor / API), source_ref (file name or URL), fetched_at (UTC),
           available_at (UTC), vintage (int), checksum, loader_version
corrections: append a new vintage; never update in place; downstream jobs recompute from vintage n
```

### 6. Licensing and rate limits **[Fact — check current policies before launch]**
- Exchange market data (real-time, delayed, snapshot and end-of-day) is governed by the
  exchanges' data policies (NSE Data & Analytics; BSE). **Redistributing** data to app users or
  feeding it to clients normally needs a **licence** through the exchange or an authorised vendor;
  even delayed (15-min+) data supplied as feeds needs written consent. Internal non-display use
  (algorithms, analytics) has its own policy.
- **[Fact]** Viewing data publicly on a website does not grant the right to bulk-download,
  redistribute or train commercial models on it. Website scraping can also break terms of use.
- Broker APIs (Kite Connect, Upstox, others) license data **for the account holder's own use**;
  showing it to other users needs a separate arrangement **[Changes often — read the API terms]**.
- Respect API rate limits with token buckets, retries with exponential backoff and jitter, and
  timeouts on all outbound calls (security rules in the project's CLAUDE.md).

## Formulas / examples (INR)
```
delivery_pct = delivery_qty / traded_qty × 100
turnover_₹   = Σ price_i × qty_i      (exchange-reported; do not recompute from close × volume)
adjusted_close_t = close_t × Π (adjustment factors of all actions with ex_date > t)
```
Example: 1:1 bonus ex-date 10 Mar; close on 9 Mar ₹1,000 → adjusted to **₹500** (factor 0.5) so that
the ₹505 close on 10 Mar is +1 %, not −49.5 %. Volume before 10 Mar is multiplied by 2.

## How to use it in trading/investing
- Every backtest report states: data sources, vintage, universe rule, adjustment method, cost model.
- Every live suggestion stores the exact data snapshot IDs it used (audit trail).
- Separate stores: knowledge (RAG, see [AI and RAG](../25-ai-ml/rag-for-financial-knowledge.md)) ≠
  historical data (time-series DB) ≠ live data (stream + cache). The LLM reads numbers only from B and C.

## Common mistakes
- Joining fundamentals on quarter-end date instead of filing date.
- Using symbol as key (breaks on renames).
- Mixing IST-naive and UTC timestamps.
- Shipping exchange data to users without checking the licence.

## Sources
- NSE — Data policy and Data Sharing & Usage Policy: https://www.nseindia.com/market-data/nse-data-policy ; https://nsearchives.nseindia.com/web/sites/default/files/inline-files/NSE_Data_Sharing%26Usage_Policy.pdf
- NSE — 15-minute delayed data tariff and vendor consent: https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Download15mindelayeddatatariff.pdf
- NSE — Non-display data policy: https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Non_Display_Policy.pdf
- BSE — Information products pricing: https://bseindia.com/downloads1/Information_Products_Pricing_Sheet_Equity_October_1_2024.pdf
- NSE — Daily reports (bhavcopy, security-wise delivery): https://www.nseindia.com/all-reports
- López de Prado, M. *Advances in Financial Machine Learning* (2018) — point-in-time data, backtest biases.
