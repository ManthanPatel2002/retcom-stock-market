# FYERS API v3 as a Second History Source: Compatibility Check

Status: **analysis and design only** (2026-12-09). No code, schema or backfill changes. Nothing bought, no sign-ups.
Builds on [HISTORICAL-DATA-REPORT.md](HISTORICAL-DATA-REPORT.md) §3.2 and [BACKFILL-15Y-PLAN.md](BACKFILL-15Y-PLAN.md).

Knowledge used: `23-financial-data/data-engineering.md` (§3: ISIN keys and UTC; §5: per-row provenance; §6: broker data
is for the account holder's own use, **[Changes often]**), `19-events/corporate-action-adjustments.md`,
`01-history-and-basics/corporate-actions.md`.

Markers: **[Docs]** = official FYERS page (read 2026-12-09) · **[Ours]** = our code or earlier probe ·
**[Unverified]** = not found on an official page and not tested · **[Inference]** = my reading.

Note: the task named `BACKFILL-PLAN.md` and `BACKFILL-STATUS.md`. These files do not exist. The plan is
`BACKFILL-15Y-PLAN.md`, and the status comes from `python -m retcom_market.hist status` (chunk 1 of 15, 118/3,372 daily jobs done,
as of 2026-12-09 ~12:00 IST).

---

## 0. Verdict in one table

| Question | Answer |
|---|---|
| Will FYERS plug into our pipeline? | **Yes, technically.** About 1 adapter plus 4 schema additions (§4). No blocker in the data format. |
| Is it allowed for our use? | **Not clear. This is the main blocker.** The FYERS API terms §11 say the data is "intended exclusively for trading and investment activities through FYERS". They also say it "shall not be used for the development of different charting, technical tools, paper trading, gaming, and virtual trading purposes". §12 forbids building databases or copies of the content without FYERS's written consent. A local backtest and paper-trading database is exactly that use. |
| What does FYERS add over Angel One? | (1) **Expired F&O candles with OI and Greeks from 10 Oct 2018.** Angel One has none. (2) NSE daily from 1998 instead of 2000. (3) Seconds candles, last 30 days only. (4) A much faster bulk download: 100 days per 1m request at 500/min, against Angel's ~28 days at ~1,700/h. |
| What can't either source cover? | **Fundamentals (annual and quarterly): no API from either one.** Also corporate-action history, index membership, delisted-stock lists, stock 1m before 2017, F&O before Oct 2018, and expired F&O before Oct 2018. |
| Should you buy? | **Don't buy now. Buy only if** you want real expired-option backtests **and** FYERS confirms in writing that local storage for personal backtesting/paper trading is OK **and** the free sample test (§3) passes. Cost: **₹499 + 18% GST ≈ ₹589 for 1 month**, which is enough for the whole backfill. Prime is currently **waitlist-only**. |

---

## 1. FYERS facts (as of 2026-12-09)

| Topic | Fact | Marker / source |
|---|---|---|
| API price | API is free with a FYERS account. "For extended access and limits, subscribe to FYERS Prime membership." | [Docs] https://fyers.in/products/api |
| Paid plan | **FYERS Prime: ₹499 + 18% GST per month, or ₹4,990 + 18% GST per year.** The pricing page also shows "₹5,988/annum" (≠ 4,990 × 1.18 = 5,888; meaning unclear) | [Docs] https://fyers.in/prime/ , https://fyers.in/pricing/ |
| Availability | "Prime access is rolling out through a waitlist." It cannot be shared or transferred. | [Docs] https://fyers.in/prime/ |
| Account | A FYERS account is needed. Account opening and AMC cost ₹0. | [Docs] https://fyers.in/terms-and-conditions-api §1, https://fyers.in/pricing/ |
| Daily history | Standard: **5 years (from 2021)**, rolling. Prime: **25+ years**, NSE daily from 01 Jan 1998, BSE from 28 May 2019 | [Docs] https://fyers.in/api-docs/v3/api/market-data/historical-data/ , https://fyers.in/api-docs/v3/getting-started/plans-and-limits/ |
| Intraday history (1m…240m) | Standard: **1 year (from 2025)**. Prime: "9+ years" (historical page) vs **"5+ years"** (Prime page). NSE intraday start is given as **03 Jul 2017** (historical page) and **04 Dec 2017** (plans page). "For some symbols, data may not be available from the start date shown." | [Docs, **conflicting**] same pages. Treat the depth as **≥ Dec 2017, unconfirmed until tested**. |
| Seconds candles | 5S/10S/15S/30S/45S: Prime only, **last 30 trading days** | [Docs] historical-data page |
| Resolutions | 5S, 10S, 15S, 30S, 45S, 1, 2, 3, 5, 10, 15, 20, 30, 60, 120, 240, 1D, 1W, 1M | [Docs] historical-data page |
| Max per request | Minutes: **100 days**. 1D/1W/1M: **366 days**. Seconds: 30 days | [Docs] historical-data + expired-F&O pages |
| Expired F&O | Separate endpoint (`fno_historical_data`), **expired contracts only**. NSE from **10 Oct 2018**, BSE from 07 Aug 2023, MCX from 11 Oct 2018. Optional OI (`include_oi`) and Greeks/IV (`include_greeks`). Standard: daily for the last 2 years, intraday limited to **10 requests/day**. Prime: daily 7+ years, intraday within normal limits. Helpers: Get Expiry Dates (366 days per call) and Get Expired Contracts (per underlying + expiry). Whether **every strike** is listed: **[Unverified]** | [Docs] https://fyers.in/api-docs/v3/api/market-data/expired-fo-data/get-expired-fo-data/ , …/get-expiry-dates/ , …/get-expired-contracts/ |
| Rate limits, data APIs | Standard: **5/s, 50/min, 5,000/day**. Prime: **10/s, 500/min, 5,00,000/day**. Error `-429`. **Exceeding the per-minute limit more than 3 times in a day blocks the user for the rest of the day.** | [Docs] plans-and-limits page |
| Auth | OAuth-style: browser login → `auth_code` on your `redirect_uri` → `POST /api/v3/validate-authcode` with `appIdHash` = SHA-256 of `app_id:app_secret`. Header `Authorization: app_id:access_token`. **Access token expires daily at 06:30 IST.** A refresh token is returned in the example, but its validity and refresh endpoint are **[Unverified]** (the page gives 404). Individual apps work only for their creator. | [Docs] https://fyers.in/api-docs/v3/api/authentication/individual-app/validate-auth-code/ , …/authentication-flow/ |
| Unattended login | **Not documented.** Terms §3: access only "by the means described in the documentation", and circumventing it may terminate access. **[Inference]** Scripted TOTP or headless login is not covered by the docs, so plan for **one manual browser login per session**. | [Docs] https://fyers.in/terms-and-conditions-api §3 |
| Static IP | Needed only for order placement, not for data APIs | [Docs] https://fyers.in/products/api FAQ |
| Symbol format | `NSE:SBIN-EQ`, `NSE:NIFTY50-INDEX`, `BSE:SENSEX-INDEX`, futures `NSE:SBIN25MARFUT`, options `NSE:SBIN25MAR320CE` | [Docs] expiry-dates / expired-contracts pages |
| Symbol master | Public CSV/JSON per segment (`https://public.fyers.in/sym_details/NSE_CM_sym_master.json` etc.). JSON fields include **`isin`, `exToken` (exchange token), `fyToken`**, `exSeries`, `minLotSize`, `tickSize`, `expiryDate`, `strikePrice`, `optType`, `underSym`, `tradeStatus` (1 active / 0 inactive) | [Docs] https://fyers.in/api-docs/v3/api/market-information/symbol-master/symbol-master-json/ |
| Response | `{"s":"ok","candles":[[epoch_s, o, h, l, c, v], …]}`, OI appended with `oi_flag=1`. JSON numbers with 2 decimals in the examples | [Docs] historical-data page |
| Timestamp convention | **Not stated** (bar start or end, timezone). The docs' example `1690934400` = **2023-08-02 00:00 UTC (05:30 IST)** | [Unverified] needs the sample test |
| Split/bonus adjustment | **Not stated anywhere** in the docs | **[Unverified]** needs the sample test |
| Fundamentals | **None.** The API reference has Trading, Market Data, Reports, Account, Market Information, Margin, Alerts, WebSockets. No financials, results or ratios. | [Docs] navigation of https://fyers.in/api-docs/v3/ |
| Terms: storage/use | §2: personal use allowed ("a private interface exclusively for customizing personal trading and investment experience"). **§11: data "intended exclusively for trading and investment activities through FYERS"; it "shall not be used for the development of different charting, technical tools, paper trading, gaming, and virtual trading purposes".** §12: without written consent, no "scrape, build databases, or otherwise create permanent or temporary copies of such content". §15: on termination, cached/stored content is to be deleted. No "last updated" date on the page. | [Docs] https://fyers.in/terms-and-conditions-api |

**Terms reading [Inference, not legal advice]:** Downloading 9 years of candles into `hist.*` and using them for backtests
and paper trading falls under the §11/§12 restrictions as written. Only FYERS can clear this. **Before paying, email FYERS API
support and ask for written consent** for "local storage of historical candles for personal backtesting and paper
trading, no redistribution". Check Angel One's SmartAPI terms for a similar clause too. That was not part of this task, and
knowledge §6 marks broker terms as **[Changes often]**.

---

## 2. Compatibility with our code

### 2.1 What our pipeline expects **[Ours]**

- **The download interface is a callable, not a class:** `hist/runner.py` `Fetch = Callable[[exchange, token, interval, from, to], Awaitable[list[Candle]]]`.
  It wraps `md.backfill.fetch_uncapped` → `SmartApiClient.candles`. Errors are `SmartApiError(kind)`.
- `Candle(ts UTC = bar open, open/high/low/close Decimal, volume int)` (`md/candles.py`). JSON is parsed with `parse_float=Decimal`.
- `hist.securities` is keyed by **(exchange, Angel token)** with `isin` (nullable). Bars are keyed by **(security_id, ts)**, prices in **integer paise**,
  plus `vintage` (= adjustment basis). **No per-row `source` column on candles** (fundamentals have one).
- `hist.jobs` is unique on **(security_id, interval, period)**. **No source column**, so FYERS jobs would collide with Angel jobs.
- 5m/15m/1h are roll-ups of 1m. 3m/10m/30m/1w/1mo are views (anchored 09:15 IST). Daily is downloaded, not rolled up.
- Rate limiting: shared Redis limiter keyed for Angel (2/s, 40/min, 2,000/h). Daily top-up re-queues the full history when an old close moves by > 0.5% (source re-adjusted).
- **Backtests do not read `hist.*` yet:** `strategies/data.py` reads the Parquet files written by `md bulk` (`data/md/hist`).

Upstox: the current backfill does **not** use Upstox (BACKFILL-15Y-PLAN §2: cross-check only, not set up). The column below is for reference.

### 2.2 Side-by-side

| Aspect | Angel One SmartAPI **[Ours, probed]** | FYERS v3 **[Docs]** | Upstox v3 (reference) | Fit |
|---|---|---|---|---|
| Instrument id | numeric token = NSE exchange token (per security) | `NSE:SYMBOL-EQ` ticker + `fyToken`; master has `exToken` + `isin` | instrument_key with ISIN (`NSE_EQ\|INE…`) | Map via **(exchange, exToken) = (exchange, Angel token)**, checked against ISIN. **[Unverified]** that Angel token == NSE exToken for every row. Test with the master files. |
| Intervals | 1m, 3m, 5m, 10m, 15m, 30m, 1h, 1D | 1, 2, 3, 5, 10, 15, 20, 30, 60, 120, 240, D, W, M, seconds | 1–300m, h, D/W/M | We download only **1m and 1D** from either source. Everything else is rolled up. FYERS "1"→`ONE_MINUTE`, "D"→`ONE_DAY`. |
| Depth, stocks | 1D from 2000, 1m from Jan 2017 | 1D from 1998 (Prime), 1m from Jul or Dec 2017 (Prime) | 1D 2000, 1m 2022 | Angel is deeper for 1m. FYERS adds 1998–1999 daily only. |
| Depth, indices | 1D 2000 (NIFTY gaps 1997–99), 1m from 2015 | as stocks **[Unverified]** for indices | — | Angel is deeper. |
| Expired F&O | **No** (tokens leave the master) | **Yes, from Oct 2018**, OI + Greeks | Plus plan, patchy | **FYERS only.** |
| Per request | 1m ≈ 8,000-row cap (28-day windows) | 1m: 100 days | 1m: 1 month | FYERS needs ~4× fewer calls. |
| Rate | 2/s, 40/min, 2,000/h (403 on breach) | Std 5/s, 50/min, 5k/day; Prime 10/s, 500/min, 5 lakh/day; **3 minute-breaches = blocked all day** | 50/s, 500/min | Needs its own limiter key and a **hard ceiling under the limit** (e.g. 4/s, 400/min Prime). |
| Auth | TOTP login, scripted, documented by Angel | Browser login daily, token dies 06:30 IST | Browser OAuth daily | **FYERS cannot run unattended** (no documented path). It fits the manual-chunk workflow (user starts each chunk). |
| Timestamp | ISO string with +05:30, bar start; daily = 00:00 IST (18:30 UTC previous day) | epoch seconds; convention **not stated**; doc example daily = 05:30 IST | ISO +05:30 | **Risk: daily bars would land on a different `ts`** for the same day (18:30 UTC vs 00:00 UTC), so dedup by ts fails. Normalise daily ts to the trade date at 00:00 IST. |
| Prices | 2 decimals, Decimal parse | JSON numbers, 2 decimals in examples | — | Parse with `parse_float=Decimal`, then paise. Same as today. |
| Adjustment | **Back-adjusted** for split/bonus (probed RELIANCE 2024) | **Not stated** | adjusted (docs) | **Must test.** If FYERS is raw, mixing the two sources in one table would create fake jumps. |
| Volume | shares, index volume 0 | "total traded quantity" | — | Compare in the test. Index volume **[Unverified]**. |
| Missing bars | no bar when no trade (illiquid minutes) | **[Unverified]** | — | Both are expected to skip empty minutes. Our quality check counts gaps against the calendar either way. |
| Fundamentals | none | none | separate fundamentals API (not tested) | Neither helps. |

### 2.3 Issues and fixes

| # | Issue | Severity | Fix |
|---|---|---|---|
| 1 | **Terms §11/§12 restrict charting/technical tools/paper trading and building databases** without written consent | **Blocker** (legal) | Get written consent from FYERS before buying. Without it, don't store FYERS data. |
| 2 | Adjustment basis unknown. Angel is back-adjusted. | **High** | Sample test (§3) on a split/bonus stock. If raw: store FYERS rows with `adj_basis='raw'` and never mix them into the adjusted table without our own factors from `hist.corp_actions`. |
| 3 | Daily timestamp convention differs (00:00 IST vs 05:30 IST in the doc example) | **High** | The adapter normalises 1D to `trade_date 00:00 IST` (our convention). Test it. |
| 4 | No `source` column on candles. `jobs` unique key has no source. | **High** | Schema additions in §4.3 (later, with approval). Also needed by knowledge §5 (per-row provenance). The **existing schema already misses this rule**. |
| 5 | Symbol mapping: FYERS tickers vs Angel tokens | Medium | New `hist.source_symbols` table, filled from the FYERS JSON master by (exchange, `exToken`) and checked with `isin`. Unmatched rows are reported, never guessed. |
| 6 | Delisted stocks: FYERS master lists only today's symbols (tradeStatus) | Medium | Same problem as Angel (report §4.4). FYERS history for delisted tickers is **[Unverified]**. Keep Angel tokens + our daily master snapshots as the source. |
| 7 | Auth not unattended; token dies 06:30 IST | Medium | Manual login at the start of a FYERS session. Keep the token in memory/Redis only, never on disk or in logs. Stop cleanly on 401. Fits the manual-chunk flow. |
| 8 | Daily block after 3 per-minute breaches | Medium | Own Redis limiter key `fyers:data` with a ceiling at ~80% of the limit. On `-429`, stop for the day (don't retry-storm). |
| 9 | Depth conflicts in FYERS docs (Jul vs Dec 2017; 5+ vs 9+ years) | Medium | Probe the first intraday month per symbol (as we did for Angel). Mark `nodata` jobs. |
| 10 | Expired F&O needs new tables. `hist` covers EQ/IDX only. | Medium | `hist.fo_contracts` + `hist.fo_candles_1m/1d` with `oi` (and optional Greeks), keyed by (underlying, expiry, strike, opt_type) per knowledge §3. |
| 11 | Backtest reader reads `md bulk` Parquet, not `hist` | Medium | Point `strategies/data.py` at `hist` (or export `hist` → Parquet) before any new source is useful to backtests. Needed even without FYERS. |
| 12 | Float JSON in SDK | Low | Don't use the FYERS SDK (same choice as SmartAPI). Use our own httpx client with `parse_float=Decimal` and timeouts. |
| 13 | Option prices below ₹1 / 0.05 ticks | Low | Paise is exact for 0.05 ticks. No change. |
| 14 | Index volume, missing-bar policy | Low | Check in the sample test. |

---

## 3. Overlap sample test: **skipped**

Reason: no FYERS account or API app exists as far as the project records show. The task does not allow sign-ups. I also
**could not check `.env` for FYERS keys** (reading `.env` is blocked by this machine's permission rules, which is correct).

What's needed (all free, all done by you):
1. Open a FYERS account (₹0) and create an **individual API app** at https://fyers.in/web/api-dashboard/user-apps with the
   **Market Data** permission. Redirect URI: a local one you control, e.g. `http://127.0.0.1:8765/fyers/callback`.
2. Add `FYERS_APP_ID`, `FYERS_SECRET_KEY`, `FYERS_REDIRECT_URI` to `stock-market/.env` yourself. Don't paste them in chat.
3. At test time you log in once in the browser. The script reads the auth code from the local callback.

Test design (fits the **free Standard tier**: daily from 2021, intraday from 2025, 50/min, 5,000/day; about 60 calls):

| Item | Plan |
|---|---|
| Stocks | RELIANCE (1:1 bonus, ex 28 Oct 2024, inside the free daily window), one 2025 split/bonus stock taken from `hist.corp_actions` after the NSE import, HDFCBANK, INFY, one small cap |
| Data | 1D Jan 2024 → Nov 2026; 5m and 1m for 3 months in 2025–26 |
| Compare per bar | close/OHLC diff in paise and %, volume diff %, bars only in one source, daily ts convention, price ratio across the ex-date (adjusted or raw) |
| Pass rule | ≥ 99.5% of bars match within 1 tick, volume within 1%, same adjustment basis, no unexplained missing bars |
| Output | `reports/data/fyers-overlap-<date>.md`. Script in scratch, not committed. |

---

## 4. Integration design (for later; no code now)

### 4.1 Source adapter
- A `CandleSource` Protocol in `hist/` that formalises today's `Fetch`: `name`, `intervals`, `max_window(interval)`,
  `first_date(kind, interval)`, `async fetch(ref, interval, a, b) -> list[Candle]`, and an error type mapped to the
  existing kinds (`auth`, `rate_limited`, `nodata`, `bad_response`). `SmartApiSource` wraps the current code unchanged.
- `FyersSource` (own httpx client, no SDK): Decimal parsing, epoch → UTC, daily → 00:00 IST, Pydantic validation of the
  envelope (`s`, `candles`) with the same bad-row rules as `parse_candles`, timeouts, `-429` → `rate_limited`,
  401 → `auth` (fatal, ask for a new login). The token is held in memory or Redis only.
- `FyersExpiredSource` for `fno_historical_data` + expiry/contract listing.

### 4.2 Priority rules (which source wins)

| Dataset | Primary | Secondary | Rule |
|---|---|---|---|
| Equity/index 1D | Angel | FYERS for 1998–1999 only (if the adjustment basis matches) | Angel wins on overlap. FYERS is a cross-check. |
| Equity/index 1m | Angel | FYERS only for Angel `failed`/`nodata` windows **after** chunk 15 | Same adjustment basis required. Otherwise don't fill. |
| 3m–1h, 1w, 1mo | — | — | Always built from our 1m/1D, never downloaded |
| Active F&O | Angel live recorder | FYERS history (cont_flag) | Recorder wins for live days |
| Expired F&O | FYERS | — | Only source |
| Seconds | FYERS (last 30 days) | — | Optional, not in scope |
| Official daily close | NSE bhavcopy (manual) | — | Tie-breaker when Angel and FYERS disagree |

### 4.3 Schema additions (need approval; one migration later)
1. `hist.sources(source_id SMALLINT, name)`, then `source SMALLINT NOT NULL DEFAULT angel` on every candle table.
   The PK stays `(security_id, ts)`: **one canonical bar per timestamp**, which keeps the 53 GB estimate. Storing every
   source's copy would double it.
2. `hist.source_conflicts(security_id, ts, interval, field, winner_source, winner_value, other_source, other_value, diff_pct, vintage, seen_at)`. Only differences beyond tolerance are stored.
3. `hist.source_symbols(security_id, source, source_symbol, source_token, isin, valid_from, valid_to)`.
4. `hist.jobs`: add `source` to the unique key `(security_id, interval, period, source)`.
5. F&O tables as in issue #10.

### 4.4 Conflict detection
On writing a secondary-source bar where a primary bar exists: compare OHLC (tolerance = max(1 tick, 0.1%)) and
volume (1%). Beyond tolerance → a row in `source_conflicts` plus a count in the run report. The primary value is never overwritten.
A per-security conflict rate > 1% → the security is flagged for review.

### 4.5 Dedup and idempotency
The upsert stays `ON CONFLICT (security_id, ts)`, with `DO UPDATE ... WHERE excluded.source = existing.source OR existing.source has lower priority`
(a secondary never replaces a primary). Job rows per source make re-runs no-ops. Daily ts normalisation (issue #3) is
what makes dedup by ts work across sources.

### 4.6 Fit with the running 15-chunk backfill
- **No change to chunks 1–15.** They stay Angel-only. The FYERS work is a separate queue: `source = fyers`, never picked by `chunk --expect N`.
- **Expired F&O** is a new dataset with no overlap. It can run in its own session between chunks, using the same Postgres advisory lock so that only one runner is active at a time.
- **Gap fill** runs only after chunk 15 (which retries all failures). Plan FYERS jobs only for Angel jobs left `failed`/`nodata`
  inside FYERS's depth. No double downloads, because jobs are planned from the gap list.
- Limiters are separate (`angel:*`, `fyers:data`), so a FYERS run never eats the Angel budget of the live feed.
- Prime month budget (estimate): expired index options ATM±10, 2 expiries, 1m from Oct 2018 ≈ 30–60k calls (report §7.2)
  → **about 2–5 hours** at 200–400/min. One month of Prime is enough.

---

## 5. Coverage verdict, 2016–2026 (target: all years)

| Dataset | Angel One alone | FYERS alone (Prime) | Both | Remaining gap | Best source for the gap |
|---|---|---|---|---|---|
| Equity 1D | **2016–2026 full** (from 2000) | 2016–2026 (from 1998) **[Docs]** | Full + cross-check | Delisted stocks without a known token | NSE bhavcopy (manual) / our master snapshots |
| Equity intraday 1m (and 3m/5m/10m/15m/30m/1h rolled up) | **Jan 2017–2026** | Jul/Dec 2017–2026 **[Docs, conflicting]** | Jan 2017–2026 | **2016 entirely** | None free. Paid vendor (Global Datafeeds 1m since 2010 [Docs-3p]) |
| Index 1D | 2016–2026 (from 2000) | 2016–2026 [Unverified for indices] | Full | — | — |
| Index intraday | **2016–2026** (from 2015) | ~2017–2026 [Unverified] | 2016–2026 | — | — |
| F&O current contracts | Yes (contract life, NFO tokens) + live recorder | Yes | Yes | — | — |
| F&O expired, intraday | **No** | **Oct 2018–2026**, OI + Greeks [Docs]. All strikes [Unverified] | Oct 2018–2026 | **Jan 2016–Oct 2018** | NSE F&O bhavcopy = **daily only** (manual) or a paid vendor |
| F&O expired, daily | No | 7+ years (~2019–2026) [Docs] | ~2019–2026 | 2016–2018 | NSE F&O bhavcopy (manual) |
| Corporate actions | No | No | **None** | 2016–2026 | NSE corporate-actions CSV (manual, importer exists) |
| Delisted stocks | Prices yes **if the token is known** | [Unverified] | Same | Token/list discovery | NSE delisted list (manual) + master snapshots |
| Fundamentals, annual | **No** | **No** | **None** | 2016–2026 | Screener export (manual, ~10 y; importer exists), Screener Premium ₹4,999/y |
| Fundamentals, quarterly | **No** | **No** | **None** | 2016–2026 | Screener (~10–13 quarters free), NSE/BSE XBRL filings (manual), CMIE Prowess (institutional) |

**Fundamentals are the hard limit:** no broker API (Angel, FYERS) provides them. FYERS changes nothing here.

---

## 6. Recommendation

**Don't buy now. Buy FYERS Prime for 1 month (≈ ₹589) only if all three hold:**
1. You want backtests on **real expired option prices** (strategies `opi`/`opw` currently use synthetic options).
2. FYERS gives **written consent** (email) for local storage for personal backtesting/paper trading (terms §11/§12).
3. The free sample test (§3) passes. Most important: the adjustment basis and the daily timestamp.

Also: Prime is waitlist-only. Join the waitlist once 1–3 are clear. One month covers the expired-F&O backfill (hours of calls).
The annual plan (₹4,990 + GST ≈ ₹5,888) only makes sense if you later want FYERS as the live/daily source.

For equity and index candles, **Angel One already covers more** (1m from Jan 2017, indices from 2015) and is free.
FYERS would only make the download faster. That is not worth the terms risk or a second auth flow.

Do first, whatever you decide: finish the 15 Angel chunks, import NSE corporate actions and Screener files, and point
the backtest reader at `hist` (issue #11).
