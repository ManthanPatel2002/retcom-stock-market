# Historical Indian Market Database: Research Report and Implementation Plan

Status: **research and plan only** (2026-12-07). No bulk downloads, migrations or code changes were made.
All prices and limits are **as of 2026-12-07** unless another date is given.

Markers: **[Verified]** = checked on the official page or by our own probe on 2026-12-07.
**[Docs-3p]** = from a third-party or community page only. **[Unverified]** = could not be confirmed; check before relying on it.
**[ToU]** = the terms of use restrict automated download or redistribution.

Knowledge used: `23-financial-data/data-engineering.md` (§2 quality checks, §4 biases, §5 provenance, §6 licensing),
`20-recommendation-playbooks/data-inputs-catalogue.md` (point-in-time rules, via DATA-AUDIT),
`19-events/corporate-action-adjustments.md` (adjustment factors), `05-technical-analysis/evidence-and-backtesting.md` and
`17-quant/robustness-testing.md` (holdout, survivorship). Project docs: `strategies/DATA-AUDIT.md`,
`backend/docs/paper-trading/SMARTAPI-NOTES.md`, `docs/deploy/PLAN.md`, `migrations/versions/0003_md_schema.py`.

---

## 0. Summary

| Question | Answer |
|---|---|
| **Best free path** | **SmartAPI** (your Angel One account, official API) for prices: **daily from 2000**, **1-minute from Jan 2015 (indices) / Jan 2017 (stocks)**, already adjusted for bonus/split, and **delisted stocks still return data if you know the token** (all checked by our probe). For everything SmartAPI lacks, use NSE/BSE pages that **you** export by hand (corporate actions, index changes, FII/DII, deals, insider trades). Monthly/positional F&O tests can use the NSE F&O bhavcopy only if you fetch it by hand. NSE's Terms of Use forbid automated collection. |
| **What free cannot give** | (1) **Expired options/futures intraday** history. (2) Bulk **NSE bhavcopy** archives by script (NSE's Terms of Use forbid this). (3) **Fundamentals with exact release dates** for 500 stocks × 15 years. (4) 1-minute data **before 2015/2017**. |
| **Best paid path (cheapest reliable)** | **Fyers Prime, ₹499/month + 18% GST (≈ ₹589)**: expired NSE F&O candles (1m and above, OI, Greeks) **from 10 Oct 2018**, plus expired F&O daily for 7+ years. Fallbacks: **Dhan Data API ₹499 + GST/month** (expired options only as rolling ATM±N strikes, about 5 years) and **Upstox Plus** (free to activate, but brokerage becomes ₹30/order; expired data has many reported gaps). Fundamentals: **Screener Premium ₹4,999/year incl. GST** (personal use, about 10 years, no release dates). NSE's own official historical products cost **₹1–12.5 lakh per year**, far over a personal budget. |
| **Total storage** | **Recommended scope** (all EOD + Nifty 500 1m + key indices 1m + near-month futures 1m + index options ATM±10): **≈ 15–20 GB as Parquet**, ≈ 35 GB in TimescaleDB (compressed), ≈ 330 GB in plain PostgreSQL. **Everything** (all stocks and all option contracts at 1m): ≈ 95 GB Parquet / ≈ 190 GB Timescale / ≈ 1.9 TB plain PG. Local disk: 371 GB free → fine. Oracle VM: 200 GB total block storage → keep only recent data and a subset there. |
| **Recommended next step** | **Phase 1** (free, about 1 week of nightly runs): fix the backfill window bug (§4.3), then backfill SmartAPI 1D (2000+) and 1m (2015/2017+) for indices + Nifty 500 into the Parquet lake. You export corporate actions and index-change notices by hand. In parallel, decide on Fyers Prime (₹589/month) for expired options. |

---

## 1. Project check: what exists today

| Item | Where / format | Content (DB counted 2026-12-07) |
|---|---|---|
| `md.instruments` (TimescaleDB, schema `md`) | Postgres table, 80 MB | 127,412 **live** instruments only (NSE 3,574, BSE 13,119, NFO 39,169, BFO 42,157, MCX, CDS). **No expired or delisted rows:** the SmartAPI master drops them. |
| `md.candles_1m` | Hypertable, compression after 14 days, segment by `token,exchange` | **29,069 rows, 16 tokens, since 2026-11-30** (live recorder). 5.3 MB → **≈ 186 bytes/row uncompressed** (used in §5). |
| `md.candles_1d` | Hypertable | 3,950 rows, 16 tokens, Dec 2025 → Dec 2026. |
| `md.chain_snapshots` | Hypertable | 0 rows. |
| `app.iv_history` | Postgres | Empty. |
| `data/` | Files | 2.7 MB (advisor cache, SQLite dev DB). **No Parquet lake yet**, `data/raw/inbox` empty. |
| Downloader `md/backfill.py` | Python | Resumable SmartAPI backfill → Postgres + optional Parquet (`to_parquet`, Decimal, UTC). **Has a window bug, see §4.3.** |
| F&O recorder `md/recorder.py` | Python | Records live 1m + OI so we keep contracts after expiry. Running inside `retcom-md`. |
| Backtest code | `retcom_market.backtest` (stats, walk-forward, holdout lock, gates); `advisor/backtest.py` (daily swing) | No event-driven backtester on Parquet yet. |
| Fundamentals / corporate actions / index membership / VIX / FII-DII history | none | Manual CSV import paths exist in the advisor; **no history loaded.** |
| Rules history (lot sizes, charges, expiry days) | `sim/defaults/paper_rules.toml` | Dated rows only from ~2024. |

Machine: 12 cores, **6 GB RAM**, 371 GB free disk. Production: Oracle Always Free ARM VM, 200 GB block storage, 20 GB object storage (`docs/deploy/PLAN.md`).

---

## 2. Datasets needed

| Group | Dataset | Needed by | Minimum fields | Point-in-time rule |
|---|---|---|---|---|
| Prices | Equity EOD (all NSE incl. delisted) | swing, long-term, universe filters, ML | OHLC, **official close**, prev close, volume, turnover, trades, **delivery qty/%**, ISIN, series | Available at ~18:00 IST on the trade date |
| Prices | Equity intraday 1m | intraday, entries for swing | OHLCV | Bar ts = start of minute, available at end |
| Prices | Index EOD + 1m (Nifty 50, Bank, Fin, Midcap Select, Next 50, sectoral, Sensex), **TRI** | regime, benchmarks, synthetic options | OHLC (volume = 0 for indices) | same |
| Derivatives | F&O EOD bhavcopy, **including expired contracts** | positional options/futures, continuous futures, OI studies | symbol, instrument, expiry, strike, type, OHLC, **settle price**, contracts, turnover, **OI, change in OI** | EOD |
| Derivatives | Options/futures intraday 1m (expired) | intraday and expiry-day options | OHLCV + OI | — |
| Derivatives | India VIX (daily + 1m) | regime, IV proxy | OHLC | — |
| Derivatives | Lot sizes, strikes, expiry weekdays over time | costs, contract maths | dated rows | `effective_from` |
| Corporate | Corporate actions (split, bonus, dividend, rights, demerger, merger) | adjustment, total return, F&O adjustment | ex-date, record date, ratio/amount, purpose | announced_at ≤ decision time |
| Corporate | Delisted / suspended / merged / renamed securities | survivorship | symbol history, ISIN, dates, reason | — |
| Corporate | Index constituents over time (Nifty 50/100/200/500, F&O list) | universe without survivorship bias | index, symbol, from, to, announcement date | **Use announcement date** for "knowable", effective date for membership |
| Fundamentals | Quarterly P&L, balance sheet, cash flow, shareholding | quality/value/GARP, PEAD, CAN SLIM | standalone + consolidated, period end, **filing timestamp** | `available_at = filing time`; restatements = new vintage |
| Activity | FII/DII cash flows | flows module | buy, sell, net by category | ~18:00–19:00 IST same day (provisional) |
| Activity | Participant-wise OI and volume | flows, options | client/DII/FII/pro long-short by instrument | EOD |
| Activity | Bulk/block deals | flows, events | date, client, side, qty, price | same day |
| Activity | Insider (PIT) / SAST / promoter pledges | governance, events | person category, qty, mode, dates | **disclosure date**, not trade date |
| Activity | Market holidays / sessions (incl. Muhurat, special sessions) | calendar, gap checks | date, segment, session times | — |

---

## 3. Source research and comparison

### 3.1 Legal frame (applies to every row below)

- **NSE website and archives [Verified, ToU]:** NSE's Terms of Use (nseindia.com, which now redirects to nseindia.in) say: *"User is prohibited to conduct any systematic or automated data collection activities (including scraping, data mining, data extraction and data harvesting)"*. robots.txt allows crawling, but **the ToU is the binding rule.** So NSE bhavcopies, reports and exports are **manual downloads by you** (or a paid NSE/vendor product). We do **not** script them. This matches the existing project rule (NOTES: "NSE: ToU forbids automated collection").
- **niftyindices.com, BSE:** the ToU pages could not be loaded (timeouts / HTTP 403) **[Unverified]**. Treat them like NSE (manual only) until you have read them.
- **Broker APIs** (SmartAPI, Kite, Upstox, Dhan, Fyers): official APIs licensed **for the account holder's own use**. Bulk history download inside the published rate limits is the intended use. **Showing this data to other users needs a licence** (knowledge `data-engineering.md` §6; SMARTAPI-NOTES §10.4). This fits the current personal-use phase.
- **Exchange data policy:** NSE sells "non-display" (algorithmic) licences separately. For personal research on broker-API data this is the broker's licence. **Before a public launch, get a legal review** (already an open item in NOTES).
- **"Free open datasets"** (Kaggle minute dumps, GitHub bhavcopy mirrors, `nsepy`/`jugaad-data`-style scrapers): **not used**. They are usually scraped from NSE (ToU breach), have no stated licence, and miss delisted stocks. Wikipedia's Nifty 50 change table (CC BY-SA) may be used **only as a cross-check** of NSE notices.

### 3.2 Comparison table: prices and derivatives

| Source | Datasets | Years available | Granularity | Format / access | Price (as of 2026-12-07) | Limits | Terms | Delisted / expired | Reliability |
|---|---|---|---|---|---|---|---|---|---|
| **NSE archives** (CM + F&O bhavcopy, participant OI, VIX, FII/DII) | EOD equity, EOD F&O incl. expired, participant OI | CM and F&O bhavcopy from the start of each segment (F&O 2000) **[Docs-3p]**; participant OI from ~2012 **[Docs-3p]** | Daily | CSV/ZIP per day; format changed to **UDiFF from 8 Jul 2024** (old formats discontinued) **[Docs-3p, NSE circular cited]** | Free | — | **[ToU] no automated download.** 15 yrs × ~248 days × 2 segments ≈ **7,400 files by hand → not practical** | Yes: every listed security and every contract traded that day | Authoritative |
| **NSE Data & Analytics, paid** **[Verified, tariff PDF effective 1 Apr 2026]** | Historical Trade Data (CM/F&O) | per year bought | trade-level | delivered files | **₹1,10,000 per year/site per segment** + taxes | — | Licensed | Yes | Authoritative |
| ″ | Historical Order & Trade Data | ″ | order + trade (tick) | ″ | **₹12,50,000 per year** per segment (single site) | — | ″ | Yes | ″ |
| ″ | EOD data feed (CM / F&O) | going forward | daily | binary EOD files | **₹1,00,000 per year** per segment | — | ″ | — | ″ |
| ″ | EOD Corporate Data | going forward | — | — | **₹5,00,000 per year** | — | ″ | — | ″ |
| ″ | Snapshot 1-minute (real time) / 15-min delayed | going forward | 1m | feed | ₹16,00,000 / ₹1,20,000 per year | — | ″ | — | ″ |
| **Angel One SmartAPI** (have it) | Equity, index, VIX candles; live F&O + OI | **1D from 2000-01-03** (RELIANCE, NIFTY); VIX 1D from 2008; **1m from ≥ Jan 2015 for indices, ≥ Jan 2017 for stocks** (Jul 2016 empty for RELIANCE) **[Verified by probe]** | 1m, 3m, 5m, 10m, 15m, 30m, 1h, 1D | REST JSON | Free with the account | 2/s, 40/min, 2000/h; **≈ 8,000 rows max per response** **[Verified by probe]** | Personal use | **Delisted: yes if the token is known** (HDFC Ltd token 1330, merged Jul 2023, returned 2022 daily and Jun 2023 1m) **[Verified]**. Expired F&O: **no** (tokens leave the master) **[Docs]** | Good; prices are **back-adjusted** (see §4) |
| **Zerodha Kite Connect** | Equity, index, F&O candles | "several years" **[Verified, docs]** (exact depth not stated) | minute…60minute, day | REST | **₹500/month** per app incl. historical **[Verified]** | not stated on page | Personal use | `continuous=1` gives **daily** continuous futures (NFO/MCX); expired options **no** **[Verified]** | Good |
| **Upstox** (API v3) | Candles; expired F&O (Plus plan) | **1m/hours from Jan 2022, daily from Jan 2000** **[Verified]**; expired depth not stated, community says from ~Oct 2024 **[Docs-3p]** | 1–300 min, 1–5 h, D/W/M | REST | Data API free; **Upstox Plus free to activate**, brokerage ₹30/order instead of ₹20 **[Docs-3p]** | 50/s, 500/min, 2000/30 min **[Verified]** | Personal use | Expired F&O 1m/3m/5m/15m/30m/day + OI with Plus **[Verified]**; **many reports of missing strikes/days** **[Docs-3p]** | Mixed for expired |
| **Dhan Data API** | Candles; **rolling expired options** | intraday up to **5 years**; expired options "last 5 years" **[Docs-3p, Dhan support pages]** | 1m (intraday), daily | REST | **₹499 + GST / month** **[Docs-3p, Dhan support]** | 30 days per call (rolling options) | Personal use | Expired options **only as rolling ATM±N** (not fixed strikes); expired futures intraday **no** **[Docs-3p]** | Good for ATM-relative studies |
| **Fyers API** | **Expired F&O** candles, OI, Greeks | **NSE expired F&O from 10 Oct 2018**, BSE from 7 Aug 2023 **[Verified]**; expired daily "7+ years" (Prime) | 5s, 1–240 min, 1D | REST | Standard free (expired: daily for last 2 yrs, intraday 10 calls/day); **Prime ₹499 + 18% GST / month or ₹4,990 + GST / year** **[Docs-3p, Fyers support]** | Prime 10/s, 500/min, 5 lakh/day; 100 days per request (minutes) **[Verified]** | Personal use; needs a Fyers account | **Expired options and futures: yes (fixed strikes)** | Good, some community gap reports **[Docs-3p]** |
| **TrueData** | Real-time + history (Velocity plans) | **not stated** | tick, 1m, EOD | API needs separate approval | Velocity from **₹1,699/month** (configurator shows ₹1,440–2,796) **[Verified, conflicting]** | — | Licensed vendor; redistribution needs permission | Expired F&O **[Unverified]**; "back adjusted for split & bonus" | Authorised vendor |
| **Global Datafeeds** | IEOD 1m / tick after market | NSE F&O 1m **since 1 Sep 2010 (back-adjusted futures format)** **[Docs-3p, marketcalls]** | tick, 1m | CSV | ~₹26,630/year (old page) **[Docs-3p, likely outdated]** | — | Licensed vendor | Expired options **[Unverified]** | Authorised vendor |

### 3.3 Comparison table: corporate, fundamentals, activity

| Dataset | Source | Years | Format / access | Price | Terms | Notes |
|---|---|---|---|---|---|---|
| Corporate actions | NSE corporate actions page (date-range CSV export) | long history **[Unverified depth]** | **manual export by you** (≈ 1 export per year) | Free | [ToU] manual only | Best free source. BSE equivalent as cross-check. |
| ″ | NSE EOD Corporate Data (paid) | — | feed | ₹5 lakh/yr **[Verified]** | Licensed | Too expensive. |
| ″ | Derived from SmartAPI adjusted vs. raw prices | — | — | Free | — | Only possible where we also have raw prices (bhavcopy). |
| Delisted / suspended list | NSE "delisted / suspended companies" lists | — | manual download | Free | [ToU] | Gives symbols + ISIN; **SmartAPI token for each still has to be found** (open problem, §4.4). |
| Index constituents | NSE / niftyindices index-change press releases (semi-annual + ad hoc) | Nifty 50 since 1995 | PDFs, **manual** | Free | [ToU, Unverified for niftyindices] | Nifty 500 change history is long. Wikipedia table (since 2005/2009) as cross-check only. Vendors (TrueData/GDFL) **[Unverified]**. |
| Fundamentals with filing dates | NSE/BSE XBRL results filings | NSE XBRL module since ~2018 per circulars; older results listed from 2011 **[Docs-3p]** | XBRL, **manual** | Free | [ToU] | Best quality and exact timestamps; 500 × 40 quarters by hand is not practical. |
| ″ | **Screener.in Premium** | ~10 years ("Run queries on 10 years of financial data") **[Verified]** | Excel export per company / screen | **₹4,999/year incl. GST** **[Verified]** | Licence: no copying, no commercial use or public display **[Verified]**; data from CMOTS | **No release timestamps** → use the lag rule (DATA-AUDIT §6 C). Personal research only. |
| ″ | **Trendlyne MCP Pro** | not stated | AI tool calls (400/day, 2,000/month) | **₹299/month** **[Docs-3p]** | "individual use only" | Includes financials, shareholding, insider trades; too few calls for bulk history. |
| ″ | **CMIE Prowess dx** | 24+ years, 30,000+ companies **[Docs-3p]** | desktop/web | **No public price**; institutional (university) access **[Docs-3p]** | Licensed | Gold standard for research; check whether you have access through an institution. |
| FII/DII cash | NSE FII/DII report (historical page) | **[Unverified depth]** | manual export | Free | [ToU] | |
| FPI daily | NSDL FPI reports | **daily since 1 Jun 2014** (SEBI page) **[Verified via SEBI text]**; yearly since 2002 | web reports | Free | NSDL ToU **[Unverified]** | Treat as manual until terms are read. |
| Participant-wise OI | NSE archive `fao_participant_oi_DDMMYYYY.csv` | from ~2012 **[Docs-3p]** | daily CSV, manual | Free | [ToU] | 3,600 daily files → only practical going forward (daily manual import) or from a vendor. |
| Bulk/block deals, insider (PIT), SAST, pledges | NSE (date-range exports) / BSE | multi-year **[Unverified depth]** | manual export | Free | [ToU] | ≈ 1 export per year per dataset → feasible by hand. |
| Holidays / trading calendar | NSE holiday list + **derived from SmartAPI NIFTY 1D trading days** | 2000+ | API (derived) | Free | — | The derived calendar is exact for days traded. Keep the NSE list for future dates. |
| Lot sizes, expiry days, charges history | NSE circulars (manual) + knowledge `rules-data-spec.md` | — | dated rows | Free | — | Needed so old trades use old costs. |

---

## 4. Sample test findings

### 4.1 What was tested and how
- **NSE bhavcopy samples were NOT downloaded.** NSE's ToU forbids automated collection, and downloading through my tools would be automated. **Your action (2 clicks, optional):** download one old and one new file by hand into `stock-market/data/raw/inbox/`, and I will inspect the columns:
  `cm03JAN2000bhav.csv.zip` (old CM format) and one **UDiFF** CM + F&O file from after Jul 2024
  (NSE → Resources → All Reports → Capital Market / Derivatives → archive date picker).
- **Instead, a read-only SmartAPI probe** (official API, your account) ran on 2026-12-07 at about 12:15 IST: 24 `getCandleData` calls, ≤ 1 call per 1.5 s, results printed as counts only. Script: `/tmp/claude-1000/s/215202092469/scratchpad/probe/probe.py` (scratch, not committed).

### 4.2 Results **[Verified]**

| Probe | Result |
|---|---|
| RELIANCE 1m, Jan 2015 / Jul 2016 | **0 rows** |
| RELIANCE 1m, Jan 2017, Apr 2017, Jul 2017, Jan 2018 | 7,875 / 6,751 / 7,673 / 7,875 rows → **stock 1m starts between Jul 2016 and Jan 2017** |
| IDEA (mid-cap) 1m, Jul 2017 | 7,592 rows |
| NIFTY 50 1m, Jan 2015 / Jan 2016 / Jul 2016 / Jan 2018 | 7,125 / 7,500 / 7,500 / 7,875 rows → **index 1m from at least Jan 2015** |
| INDIA VIX 1m, Jan 2018 | 7,853 rows |
| RELIANCE 1D 2000→2010 | 1,361 + 1,358 rows, **first bar 2000-01-03** |
| NIFTY 1D 1994→1999 | 636 rows, **Jul 1994 → Mar 1997, then nothing to Dec 1999** (gap). 2000→2010 complete. |
| INDIA VIX 1D | from 2008-01-02 |
| RELIANCE 1D around 1:1 bonus (ex-date 28 Oct 2024) | Closes ~₹1,328–1,344 **both before and after** → **prices are back-adjusted** for bonus/split. 2000 close ₹28.2 is far below the raw price → old history is adjusted for several actions (whether dividends are adjusted is **[Unverified]**). |
| HDFC Ltd token 1330 (merged into HDFC Bank, Jul 2023) | 1D in 2022: 39 rows; 1m in Jun 2023: 7,875 rows → **delisted securities are still served by token.** |
| Index candles | volume = 0 (as expected) |
| **30-day 1m windows with > 21 trading days** (Jan 2020, Jul 2015) | **exactly 8,000 rows and the first bar starts at 13:25 on day 1** → the response is **capped at 8,000 rows and the earliest bars are silently dropped.** |

### 4.3 Consequences
1. **Bug to fix before any backfill:** `md/backfill.py` uses `MAX_DAYS["ONE_MINUTE"] = 30`. Months with 22–23 sessions exceed 8,000 rows → **silent loss of the first morning(s)**. Fix: ≤ 21 sessions per window (use 28 calendar days) and a check: `rows == 8000` → split the window and retry. Same cap logic for 3m (60 days ≈ 42 sessions × 125 = 5,250, OK) and all others (OK).
2. **Adjusted, not raw:** SmartAPI returns prices adjusted **as of the download date**. Each new split/bonus changes all older bars. So we must (a) store a `vintage` per download, (b) re-download a symbol's history after each corporate action (cheap: 1D = 1 call; 1m ≈ 120 calls), and (c) **rebuild raw prices = adjusted ÷ cumulative factor** from our own corporate-action table when raw prices are needed (circuit checks, F&O strike matching, old lot sizes). Cross-check against the NSE bhavcopy close for a sample each year.
3. **Survivorship:** survivorship-free equity history is **possible on SmartAPI**, but only if we can get each delisted symbol's token (§4.4).
4. **15-year minute target:** stocks have ~10 years of 1m data (Jan 2017 → now), indices ~12 years. **The 15-year 1m target cannot be met from free sources.** Daily data covers 26 years.

### 4.4 Open technical question: tokens for delisted symbols
NSE equity tokens are stable per security, but the current scrip master lists only live ones. Options, in order:
(a) recover tokens from **NSE UDiFF bhavcopy** files (`FinInstrmId` = token) for symbols delisted after Jul 2024;
(b) keep our own master snapshots from now on (`md-master` timer already runs; **store each day's master instead of overwriting**);
(c) for older delistings: test whether SmartAPI `searchScrip` finds them **[Unverified]**; otherwise this part comes from a vendor or from bhavcopy prices (which you download by hand).

---

## 5. Storage estimates

Assumptions: 248 sessions/year, 375 one-minute bars/session. Bytes per row: **CSV ≈ 60**, **plain PostgreSQL ≈ 186** (measured on our `md.candles_1m`, incl. indexes), **TimescaleDB compressed ≈ 20** (typical 8–10× on OHLCV segmented by token **[estimate]**), **Parquet + zstd ≈ 10** (sorted by symbol, ts; integer paise prices) **[estimate]**. "26y" = 2000–2026. Real availability caps some rows (1m from 2015/2017; expired options 1m from Oct 2018).

| Dataset | Rows 15y | Parquet 15y | Timescale 15y | Plain PG 15y | CSV 15y | Rows 26y | Parquet 26y | Timescale 26y |
|---|---|---|---|---|---|---|---|---|
| Equity EOD (all NSE incl. delisted) | 7 M | 0.1 GB | 0.1 GB | 1 GB | 0.4 GB | 11 M | 0.1 GB | 0.2 GB |
| F&O EOD bhavcopy (all contracts) | 149 M | 1.5 GB | 3 GB | 28 GB | 9 GB | 161 M | 1.6 GB | 3.2 GB |
| Index EOD (~120 indices) + VIX | 0.4 M | < 0.1 GB | < 0.1 GB | 0.1 GB | — | 0.6 M | < 0.1 GB | < 0.1 GB |
| Equity 1m, Nifty 500 universe (~600 names over time) | 837 M | 8.4 GB | 17 GB | 156 GB | 50 GB | (1m does not exist before 2017) | — | — |
| Equity 1m, all NSE stocks (~1,900 avg) | 2.65 B | 26.5 GB | 53 GB | 493 GB | 159 GB | — | — | — |
| Index 1m (10 key indices + VIX) | 15 M | 0.2 GB | 0.3 GB | 3 GB | 1 GB | — | — | — |
| Futures 1m, all stock + index futures, 3 expiries (upper bound; near month ≈ ⅓) | 837 M | 8.4 GB | 17 GB | 156 GB | 50 GB | — | — | — |
| Options 1m, index ATM±10, 2 expiries, 4 underlyings | 281 M | 2.8 GB | 5.6 GB | 52 GB | 17 GB | — | — | — |
| Options 1m, **all** option contracts (traded bars only) | ~5.6 B | ~56 GB | ~112 GB | ~1 TB | ~335 GB | — | — | — |
| Fundamentals, corporate actions, membership, activity | < 5 M | < 0.2 GB | < 0.5 GB | < 2 GB | — | — | — | — |

**Totals**

| Scope | Parquet | TimescaleDB | Plain PG |
|---|---|---|---|
| **Recommended** (all EOD + Nifty 500 1m + key indices 1m + near-month futures 1m + index options ATM±10) | **≈ 16 GB** (≈ 11 GB for the 1m years that really exist) | ≈ 35 GB | ≈ 330 GB |
| **Everything** (all stocks 1m + all futures + all options 1m) | ≈ 95 GB | ≈ 190 GB | ≈ 1.9 TB |

**Fit:** Local disk has 371 GB free → both scopes fit as Parquet, and the recommended scope fits as Timescale. Oracle VM: **200 GB total** block storage (OS, Postgres, Redis, backups) and 20 GB object storage → **do not put bulk history on the VM.** Keep ~1–2 years of 1m for the live universe in Timescale (≈ 3–5 GB) and keep the Parquet lake local. Optionally put the recommended Parquet (~16 GB) on the VM later. **No disk upgrade is needed** for the recommended scope. Backups of the lake: not on the 20 GB free bucket; use an external drive (Parquet is re-derivable from sources anyway).

**"Store only 1m, build higher timeframes from it": does it work?**

| Dataset | Works? | Why |
|---|---|---|
| Equity / index / futures 3m, 5m, 10m, 15m, 30m, 1h | **Yes**, exact (O = first, H = max, L = min, C = last, V = sum, OI = last), bars anchored at 09:15 IST | Spot-check against SmartAPI's own 5m/1h. |
| **1D** | **No: download 1D separately.** | NSE's **official close is not the last trade.** It is a weighted average of the last 30 minutes, and the closing auction session now applies (knowledge `nse-bse-overview`, Part 4). Delivery %, turnover, trades, settle price and prev close exist only in EOD files. 1D also goes back to 2000, while 1m only goes back to 2015/2017. |
| Options 1m → higher timeframes | Yes for OHLCV/OI | **Not** for settle price or EOD IV. |
| Pre-open (09:00–09:15), Muhurat, special sessions | Partly | Not in regular 1m bars; the calendar must mark them. |

---

## 6. Architecture recommendation

### 6.1 Where data lives

| Data | Local (research box) | Production (Oracle VM) |
|---|---|---|
| Bulk history (all 1m, all EOD, all F&O) | **Parquet lake** `stock-market/data/lake/` (source of truth for research) | Not stored (optional subset later) |
| Live and recent (last 1–2 years 1m of the live universe, last 5 years of 1D) | TimescaleDB `md.*` (exists) | TimescaleDB, compression after 14 days (exists) |
| Reference/point-in-time tables (instruments incl. delisted/expired, corporate actions, membership, fundamentals, calendar, rules) | Postgres schema `hist` (small, < 2 GB) **and** exported to Parquet for backtests | Postgres (same tables, synced) |

Lake layout (Hive partitions, zstd, one writer at a time, atomic rename):
```
data/lake/
  candles_1m/segment=NSE_EQ/year=2021/month=03/part-<symbol>.parquet  (sorted by symbol, ts)
  candles_1m/segment=NSE_IDX/... , segment=NFO_FUT/..., segment=NFO_OPT/underlying=NIFTY/expiry=2021-03-25/...
  candles_1d/segment=NSE_EQ/year=2021/part-0.parquet
  bhav_fo/year=2021/month=03/part-0.parquet        (one row per contract per day)
  ref/instruments.parquet, ref/corp_actions.parquet, ref/index_membership.parquet, ref/calendar.parquet
  _manifest/  (per file: source, source_ref, fetched_at, vintage, rows, sha256, loader_version)
```

### 6.2 Schema (planned; **no migration in this task**)

```
hist.securities        security_id (our surrogate, stable), isin, first_listed, delisted_on, delist_reason
hist.security_symbols  security_id, exchange, symbol, series, token, valid_from, valid_to     -- renames, token changes
hist.instruments       instrument_id, kind (EQ|IDX|FUT|CE|PE), underlying_security_id, exchange, token,
                       expiry, strike (Decimal), lot_size, tick_size, listed_on, expired_on, source, vintage
                       -- expired contracts kept forever; options keyed by (underlying, expiry, strike, type)
hist.candles_1m / candles_1d (Parquet + Timescale):
                       instrument_id, ts (UTC, bar start), o,h,l,c (Decimal or int paise), volume, oi,
                       adj_basis ('raw' | 'smartapi_adj@<vintage>'), source, vintage, gap flag
hist.bhav_eq / bhav_fo  official close, prev_close, settle_price, delivery_qty, trades, turnover, oi, chg_oi
hist.corp_actions      security_id, kind, ex_date, record_date, ratio_num, ratio_den, cash_amount, currency,
                       announced_at (UTC), price_factor, volume_factor, source, vintage
hist.index_membership  index_code, security_id, from_date, to_date, announced_at, source
hist.fundamentals      security_id, period_end, statement, basis (standalone|consolidated), item, value (Decimal),
                       currency, available_at (filing ts, UTC), vintage   -- restatement = new vintage
hist.activity_*        fii_dii, participant_oi, deals, insider (disclosed_at), each with source/vintage
hist.calendar          date, segment, session_open, session_close, kind (normal|holiday|muhurat|special)
hist.rules             key, value, effective_from, effective_to (lot sizes, charges, expiry weekday)
```
Money is Decimal + currency code (INR), timestamps UTC, no PII (workspace rules).

**Adjustment:** store prices as received with their `adj_basis`. Compute factors from `corp_actions`
(`adjusted_t = raw_t × Π factor(ex_date > t)`, knowledge `data-engineering.md`). Backtests ask for
`adjusted='as_of_decision'` (no future actions applied) or `adjusted='latest'` (research only). F&O contracts are
never back-adjusted. Exchange-adjusted strikes/lots come from the contract rows.

### 6.3 Bias controls (first-class)
- **Survivorship:** the universe on day *t* = `index_membership` valid on *t* (from `announced_at` for selection logic), with delisted securities included. Any result made without membership data is labelled "survivorship-biased" (existing Gate 1).
- **Look-ahead:** every non-price fact has `available_at`. The loader filters `available_at ≤ decision_ts`. Fundamentals without timestamps use the lag rule (quarter end + 46/61 days). HTF bars are only used after they close. Adjusted prices use only actions announced before *t*.
- **Vintages:** corrections are appended, never updated. A backtest records the lake manifest hash it used.

### 6.4 Data-quality checks (each load; failures stop the partition or flag bars)
OHLC order and positivity; ts inside session in UTC; duplicates; missing 1m bars against the calendar (flag, never fill);
the 8,000-row cap hit (`rows == 8000` → re-split); jumps > 20% (or > the price band) not explained by a corporate action;
1m→1D roll-up vs. official 1D within tolerance (except the close, see §5); SmartAPI adjusted close vs. bhavcopy raw × factor for sample days;
index volume = 0 allowed; options: price ≤ underlying-based bounds, OI ≥ 0, no trades after expiry; Decimal-exact round-trip to Parquet.

### 6.5 Reading for backtests and ML (6 GB RAM)
- **Polars lazy scans** (or DuckDB) on Parquet with partition pruning: one symbol-month (≈ 8k rows) or one expiry at a time (matches ARCHITECTURE §8).
- Pre-built **roll-ups** (5m, 15m, 1h) as separate lake folders, so the 1m data is not re-aggregated each run.
- ML: feature tables written as Parquet with `(security_id, decision_ts)` keys and a `label_available_at` column. Splits are time-based (walk-forward + locked holdout, `retcom_market.backtest`).

---

## 7. Implementation plan

### 7.1 Downloader design (applies to every phase)
- **Job model:** `job = (source, dataset, instrument, window)`. State in `md.sync_state` (exists) / `hist.jobs`: pending → done/failed with attempts, rows, checksum. **Resumable** (restart picks up pending), **idempotent** (re-running a window overwrites the same partition file via write-temp-then-rename; DB upsert on the natural key + vintage).
- **Rate limits:** the existing Redis token bucket (all three windows), backfill budget ≤ 1.5/s, 35/min, 1,800/h for SmartAPI (shared with live). Backoff with jitter on 403/429. Runs **only 18:30–08:00 IST** and on weekends.
- **Window rules:** 1m ≤ 21 sessions; if `rows == 8000` → split and retry; empty window before the known start → mark "no data", not "failed".
- **Logging:** structured, no tokens/PII; per job: source, window, rows, duration, outcome. Daily summary to the advisor report.
- **Manual-import inbox** for NSE/BSE files you download: `data/raw/inbox/<dataset>/` → validator (zod-like Pydantic schemas, strict, reject unknown columns) → lake + `hist.*`, with `source_ref` = file name and sha256.
- **Daily incremental (after close):** 16:15 IST record EOD from the live feed. **18:30 IST**: SmartAPI 1D + 1m for the day (1 call per instrument), options/futures from the recorder, then the quality checks. Next morning: check the master diff → new listings, delistings (stores tokens before they disappear), corporate actions → re-download affected symbols (new vintage). You drop NSE files into the inbox (FII/DII, participant OI, deals, bhavcopy) whenever convenient. The importer handles any backlog.

### 7.2 Phases

| Phase | Scope | Source | Calls / effort | Elapsed | Cost |
|---|---|---|---|---|---|
| **0. Prep** (code, ~2 days) | Fix the 1m window bug; add `data/lake/` to `.gitignore` (today only `data/raw`, `data/advisor`, `data/md` are ignored); `hist` schema + lake writer + manifest; store daily master snapshots; inbox importers for corp actions, index changes, calendar | — | — | 2–3 days of build | ₹0 |
| **1. Free EOD + core intraday** | 1D 2000→now for all live NSE EQ (~2,400) + indices + VIX; 1m for indices (2015→) and Nifty 500 (2017→); corporate actions + index changes + holidays (your manual exports, ~30 files); daily incremental on | SmartAPI + manual NSE | 1D ≈ 2,400 × 5 windows ≈ 12k calls (≈ 7 h). 1m ≈ 600 × ~125 windows ≈ 75k calls (≈ 42 h) | **~1 week of nights** | ₹0 |
| **1b. Survivorship** | Tokens for delisted Nifty 500 members (§4.4), their 1D/1m; membership table 2011→ | SmartAPI + manual NSE notices | small | 1–2 weeks part-time | ₹0 |
| **2. Fundamentals** | 10 years of quarterly/annual data for the Nifty 500 + shareholding; result dates from board-meeting announcements (manual exports) | **Screener Premium** export (or CMIE if you have institutional access) | ~500 exports (or screens) by you, with my importer | 2–3 weeks part-time | **₹4,999/yr** |
| **3. F&O history** | Expired index options (NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY, SENSEX) ATM±10, 2 expiries, 1m from Oct 2018; near-month futures 1m; expired F&O daily | **Fyers Prime** (needs a Fyers account) | ~8 years × ~50 expiries × 4 × 42 contracts ÷ 100-day windows → ~30–60k calls at 500/min (≈ 1–2 days) | 1 month of subscription is enough for the backfill | **≈ ₹589 (1 month) – ₹1,770 (3 months)** |
| **3b. Stock 1m long tail** (optional) | All NSE stocks 1m 2017→ | SmartAPI | ≈ 160k more calls (≈ 90 h) | ~2 weeks of nights | ₹0 |
| **4. Activity history** | FII/DII, participant OI, deals, insider disclosures: yearly manual exports where NSE offers date ranges; participant OI going forward | manual NSE / NSDL | ~5–10 exports per dataset | part-time | ₹0 |
| **5. Before 2015/2017 intraday** (optional) | 1m for 2010–2016 | vendor (GDFL F&O from 2010, TrueData) | quote needed | — | **[Unverified]** likely ₹10k–30k+ one time |

Each phase ends with: quality report, row counts vs. estimate, a DATA-AUDIT.md update, tests (lint, mypy, pytest), and the security check.

### 7.3 Costs summary (as of 2026-12-07)
| Item | Cost | Required? |
|---|---|---|
| SmartAPI, manual NSE exports, Parquet lake, local disk | ₹0 | yes |
| Fyers Prime (expired F&O 1m from Oct 2018) | ₹499 + GST/month (₹4,990 + GST/year) | for real-price options backtests |
| Screener Premium (fundamentals, personal use) | ₹4,999/year incl. GST | for fundamental strategies |
| Dhan Data API (alternative, rolling ATM options, 5y) | ₹499 + GST/month | alternative only |
| Kite Connect (cross-check source, continuous futures daily) | ₹500/month | optional |
| NSE official historical products | ₹1–12.5 lakh/year | **not recommended** (personal scope) |
| Disk upgrade | ₹0 | **not needed** |

---

## 8. Decisions needed from you

1. **Expired F&O data:** open a Fyers account and buy **Prime for 1–3 months** (≈ ₹589–1,770) to backfill expired index options from Oct 2018? (Opening the account and paying is yours to do.) Alternatives: Dhan (rolling strikes only), Upstox Plus (free but patchy), or record-from-now plus synthetic only (the current default).
2. **Fundamentals:** Screener Premium (₹4,999/yr, no exact release dates → lag rule), CMIE via an institution if you have one, or stay price-only for now.
3. **Manual NSE work you accept:** about 30–60 one-off exports (corporate actions, index changes, deals, insider data, delisted list) plus, optionally, the two sample bhavcopy files in §4.1. Bulk bhavcopy (7,400 files) is **not** realistic by hand. Accept SmartAPI 1D as the EOD source (no delivery %/settle prices before we record them), or buy the NSE paid product?
4. **Universe for 1m:** Nifty 500 (recommended, ≈ 8 GB) or all NSE stocks (≈ 27 GB, +90 h of downloads)?
5. **Production copy:** keep bulk history local only (recommended), or also put the ~16 GB Parquet on the Oracle VM?
6. **Written permission from NSE:** if you want the full bhavcopy archive for free, the only clean route is to ask NSE for written consent. Do you want me to draft that request?

---

## 9. Verification log (sources)
- NSE Terms of Use (automated collection clause): nseindia.com/nse-terms-of-use → nseindia.in/static/nse-terms-of-use, read in browser 2026-12-07.
- NSE paid historical products and tariff: nseindia.in/static/market-data/eod-historical-data-subscription and *NSE Data & Analytics: Product offerings and commercials for Domestic Customers effective 1 April 2026* (nsearchives…/2026-04/Download_Pricing_file_-_Domestic_clients_20260424122229.pdf), pages 6–8.
- Kite Connect: kite.trade/docs/connect/v3/historical/; support.zerodha.com "What are the charges for Kite APIs".
- Upstox: upstox.com/developer/api-documentation/v3/get-historical-candle-data/, …/expired-instruments/, …/get-expired-historical-candle-data/; Upstox help center (Plus pricing), community threads (gaps).
- Dhan: dhan.co/support/platforms/dhanhq-api/ (Data API ₹499 + GST, expired options FAQs); dhanhq.co/docs/v2/expired-options-data/ (did not render).
- Fyers: fyers.in/api-docs/v3/api/market-data/expired-fo-data/get-expired-fo-data/; …/getting-started/plans-and-limits/; support.fyers.in "How much does FYERS Prime cost?".
- TrueData: truedata.in/price, truedata.in/llms.txt. Global Datafeeds: globaldatafeeds.in, /products/; marketcalls.in (IEOD, F&O 1m since 2010).
- Screener: screener.in/premium/, screener.in/guides/terms/. Trendlyne: trendlyne.com/subscription/mcp/plans/. CMIE: cmie.com, IIM library guides.
- SEBI FPI statistics (daily dissemination since 1 Jun 2014); NSDL FPI pages.
- UDiFF switch: NSE circulars (via search, e.g. NSE/MSD/62424, 12 Jun 2024), BSE UDiFF page.
- Own probe: SmartAPI `getCandleData`, 24 calls, 2026-12-07 ~12:15 IST.
- Note: the three NSE pages above (terms, paid-data page, tariff PDF) were **read** through browser automation. No market data was collected. DECISIONS.md (2026-12-05) says "No browser automation … for NSE". If that rule is meant to cover reading policy pages too, future checks should be done by you by hand.
- Not loadable (marked [Unverified]): niftyindices.com terms, BSE terms and bhavcopy page (HTTP 403), Trendlyne API page (429), CMIE Prowess page, Dhan docs pages.
