# 15-Year Indian Market History: 15-Chunk Free Backfill Plan

Status: **approved 2026-12-07 (all defaults D1–D7); Day 0 built 2026-12-08** — see section 8. Builds on [HISTORICAL-DATA-REPORT.md](HISTORICAL-DATA-REPORT.md)
(research done earlier today) and checks two outside reports: a DeepSeek chat ("Free Indian Stock Data Guide") and a
Claude doc ("15 Years of Indian Stock Market Data for Free").

Knowledge used: `23-financial-data/data-engineering.md` (§2 quality, §4 biases, §5 provenance, §6 licensing),
`03-fundamental-analysis/quarterly-results.md` (LODR Reg. 33: results within 45 days, Q4 within 60 days),
`01-history-and-basics/corporate-actions.md` (adjustment factors).

Budget rule: **₹0**. Anything paid is listed only as an option.


> **Current workflow (user decision 2026-12-09): manual chunks, no timer.** The work in section 4 is
> split into 15 chunks (the "nights" of the table). Each chunk is started by hand inside a Claude
> session, runs until that chunk is finished (no clock limit), writes a report, and stops. Claude
> then reports the result and **waits for "continue"** before starting the next chunk.
>
> ```
> python -m retcom_market.hist chunk --expect N   # run chunk N (resumes it if it was interrupted)
> python -m retcom_market.hist status             # which chunk is next, jobs per chunk
> ```
> Report per chunk: `reports/backfill/chunkNN_<date>_<HHMM>.md`. Ctrl-C or a shutdown stops cleanly;
> running the same chunk again resumes it. After chunk 15, `chunk` runs the daily update (chunk 16).
> The nightly timer described in sections 4 and 8 was removed.
---

## 1. Summary: what we can get free

| Data | Years we can get free | Source | 15-year target |
|---|---|---|---|
| Daily OHLCV, all NSE stocks | **26 years** (from 3 Jan 2000) | Angel One SmartAPI (you already have it) | **Met** |
| Indices daily + India VIX daily | Nifty from 2000, VIX from 2008 | SmartAPI | Met (VIX 18 y) |
| Weekly / monthly candles | same as daily | built from daily | Met |
| Intraday stocks: 1m, 3m, 5m, 10m, 15m, 30m, 1h | **from Jan 2017 (~10 years)** | SmartAPI 1m; other timeframes built from 1m | **Not possible free** |
| Intraday indices | from Jan 2015 (~12 years) | SmartAPI | Not possible free |
| Annual results (P&L, balance sheet, cash flow) | ~10 years | Screener.in free Excel export (you click), Upstox fundamentals API (to test) | Partly (~10 of 15) |
| Quarterly results | ~10–13 quarters easily; older only from exchange filings by hand | Screener export / Upstox API / NSE-BSE filings | **Not possible free for all stocks** |
| Corporate actions, index changes, delisted list | 15 years | NSE pages, exported by **you** (about 30 files) | Met (manual) |
| Expired F&O intraday | none free | Fyers Prime ₹589/month (option) | Out of free scope |

**Probe today (verified, 18 read-only calls):** SmartAPI returned **0 rows** for RELIANCE at 1h/15m/5m in Jan 2011,
Jun 2013 and Jan 2016. NIFTY returned 0 rows in 2011 and 2013, but returned 15m and 5m data in Jan 2016. So before 2017
(stocks) and before 2015 (indices), only daily, weekly and monthly charts exist. No free source has older intraday data.
The API also hit a `rate_limited` error after about 12 calls at 1 call per 1.6 s. So the nightly budget below is set lower than the
published 2,000 calls an hour.

---

## 2. What we use from the two reports

| Suggestion | From | Decision | Why |
|---|---|---|---|
| SmartAPI candles (daily 2000+, 1m 2017+) | DeepSeek (says 2016), our probe | **Use: main price source** | Official API with your own account. Prices are already adjusted for splits and bonuses. Delisted stocks are still served by token (checked earlier today). |
| Upstox candles as the main source | Claude doc | **Do not use as the main source** | Same daily depth as SmartAPI (2000), but 1m only from 2022, and it needs a new account. Keep it as a cross-check only. |
| Upstox fundamentals API | Claude doc | **Test on Day 0 if you open a free Upstox account** | Official API (allowed for your own use). Depth is not documented; the sample shows 4–5 years. |
| Screener.in Excel export | both | **Use, by hand only** (you click Export, ~35 companies a day) | Terms allow personal use. A bot scraping it would break the terms. |
| Company ratios, PE, ROE and similar | both | **Calculate ourselves** from statements + prices | Downloaded ratios are restated and not point-in-time. |
| Indicators (RSI, MACD, EMA, ...) | both | **Calculate ourselves** from stored candles | Never download indicators. |
| NSE bhavcopy by script, `jugaad-data`, `nsepy`, `nser` | DeepSeek | **Reject** | NSE Terms of Use forbid any automated collection **[Fact, knowledge §6]**. You may download single files by hand (inbox). |
| `finfetch`, `finstack`, `dalal` | DeepSeek | **Reject** | They scrape Screener, Moneycontrol, Tickertape and BSE pages. That breaks those sites' terms. Data is restated, and the packages are small and unmaintained (our dependency rule). |
| `yfinance` | DeepSeek | **Cross-check only** | Unofficial. Only about 4 years of fundamentals. The project already has a Yahoo quote provider. |
| WealthTechnical downloader | DeepSeek | **Reject** | Third-party desktop executable; we do not run untrusted downloads. |
| SQLite database | DeepSeek | **Reject** | You already run PostgreSQL + TimescaleDB locally (`md` schema). Use that. |
| Schema with `published_on` + `download_log` | Claude doc | **Adopt the idea** | Same as our planned `available_at` + `hist.jobs` (resume after a failure). |
| Warnings: splits, delisted stocks, results used too early | both | **Adopt** | Already in knowledge §4 and the report §6.3. |

**Conflict to confirm (knowledge rule):** DeepSeek's main scripts (bhavcopy scraping, finfetch, finstack) conflict with
the NSE Terms of Use and with the project rule in NOTES ("NSE: ToU forbids automated collection"). This plan rejects them. Tell me if you want otherwise.

---

## 3. Local database design (TimescaleDB, new schema `hist`)

One local database, the one you already run. History stays separate from the live `md` tables, because history prices are
**adjusted as of the download date** and live prices are raw.

| Table | Content | Size (all NSE) |
|---|---|---|
| `hist.securities`, `hist.security_symbols` | stable security id, ISIN, symbol/token history, listed/delisted dates | small |
| `hist.candles_1d` (hypertable) | daily OHLCV 2000→now, `adj_basis`, `source`, `vintage` | ~0.2 GB |
| `hist.candles_1m` (hypertable, compressed) | 1m OHLCV 2017→now (indices 2015→) | ~53 GB all NSE / ~17 GB Nifty 500 |
| `hist.candles_3m…1h` | **continuous aggregates** built from 1m (3m, 5m, 10m, 15m, 30m, 1h), bars anchored at 09:15 IST | ~+30% |
| `hist.candles_1w`, `_1mo` | aggregates from 1D | small |
| `hist.corp_actions` | split, bonus, dividend, rights, demerger; ex-date, ratio, `announced_at` | small |
| `hist.index_membership` | index, security, from/to, announced date (removes survivorship bias) | small |
| `hist.fundamentals` | long format: security, period_end, period_type (Q/Y), basis (standalone/consolidated), item, value `NUMERIC`, currency `INR`, **`available_at`**, source, vintage | < 1 GB |
| `hist.shareholding` | promoter / FII / DII / public %, pledge %, per quarter | small |
| `hist.calendar` | trading days (derived from NIFTY daily) + holidays + special sessions | small |
| `hist.jobs` | one row per (source, dataset, instrument, window): pending/done/failed/no-data, rows, attempts | small |

Rules: money as `NUMERIC`/Decimal with currency, timestamps in UTC, no PII. Fundamentals without a filing date use the
**lag rule** (`available_at` = quarter end + 45 days, Q4 + 60 days, LODR Reg. 33). Corrections add a new vintage and never
overwrite. Backtests read with `available_at ≤ decision time`. Disk: 371 GB free, so the full plan (~70–80 GB) fits.

Daily candles are **downloaded**, not built from 1m, because NSE's official close is not the last trade (report §5).

---

## 4. The 15-night schedule

**How it runs:** a resumable job runner (`python -m retcom_market.hist run`) starts each night through a systemd timer at
18:30 IST and stops at 08:00. It uses at most **1 call / 2 s (~1,700 calls an hour, ~20,000 a night)** and shares the
existing rate limiter with the live feed. If the internet drops, it continues from the next `pending` job. Each morning it
writes a short report (`reports/backfill/<date>.md`): rows, failures, quality checks.

**Your daily session (10–20 min):** open Claude in `stock-market/` and say *"backfill day N"*. I read the night's report,
fix failures, import the files you put in `data/raw/inbox/`, and confirm the next night's queue.

Call counts: 1m windows = 28 calendar days (≤ 21 sessions, under the 8,000-row cap), so about 13 calls per stock per year.

| Night | API work (overnight, automatic) | Calls | Your manual work (daytime) |
|---|---|---|---|
| **Day 0** (build, no night run) | Code + tests (section 5) | — | Check `.env` Angel keys; optional: open a free Upstox account |
| 1 | Daily 2000→now for all ~2,400 NSE stocks; ~120 indices + VIX daily; 10 key indices + VIX 1m 2015→ | ~14,500 | Export NSE corporate actions 2011–2015 (5 files) |
| 2 | Nifty 500 1m: 2026 + 2025 | ~13,000 | Corporate actions 2016–2020; Screener export, Nifty 50 (50 firms) |
| 3 | Nifty 500 1m: 2024 + 2023 | ~13,000 | Corporate actions 2021–2026; Screener next 35 |
| 4 | Nifty 500 1m: 2022 + 2021 | ~13,000 | Nifty 50/500 index-change notices; Screener next 35 |
| 5 | Nifty 500 1m: 2020 + 2019 | ~13,000 | NSE delisted/suspended list; Screener next 35 |
| 6 | Nifty 500 1m: 2018 + 2017; build 3m–1h aggregates for Nifty 500 | ~13,000 | Screener next 35 |
| 7 | Delisted Nifty 500 members (tokens found on Day 5): daily + 1m | ~5,000 | Screener next 35 |
| 8 | Rest of NSE (~1,900 stocks) 1m: 2026 | ~20,000 | Screener next 35 |
| 9 | Rest of NSE 1m: 2025 | ~20,000 | Screener next 35 |
| 10 | Rest of NSE 1m: 2024 | ~19,000 | Screener next 35 |
| 11 | Rest of NSE 1m: 2023 | ~18,000 | Screener next 35 |
| 12 | Rest of NSE 1m: 2022 | ~17,000 | Screener next 35 |
| 13 | Rest of NSE 1m: 2021 + 2020 (fewer listed names) | ~20,000 | Screener next 35 |
| 14 | Rest of NSE 1m: 2019 + 2018 + 2017 | ~20,000 | Screener last batch (~500 firms done) |
| 15 | Retry every failed job; build all aggregates; full quality report | small | Review the final report with me |

From night 16 the same timer runs a **daily incremental update** after close: new day's 1D + 1m, the master diff
(new listings, delistings, corporate actions → re-download the affected stocks as a new vintage).

If the API is slower than planned, nights 8–14 (rest of NSE 1m) move to extra nights. Nifty 500 data is complete by night 7 either way.

---

## 5. Day 0 build (needs your approval)

1. Migration `0005_hist_schema.py`: tables in section 3, hypertables, compression, continuous aggregates.
2. `src/retcom_market/hist/`: job planner (nights → jobs), runner (time window, rate limit, resume, 8,000-row check),
   writers (upsert on natural key + vintage), quality checks (OHLC order, gaps vs calendar, unexplained jumps > 20%).
   Reuses `md/smartapi.py` and `md/backfill.py` (the 1m window is already 20 days with a cap split).
3. Inbox importers with strict Pydantic schemas: NSE corporate actions CSV, index-change list, delisted list, Screener Excel export.
4. Daily SmartAPI master snapshots kept (not overwritten), so delisted tokens are not lost again.
5. `deploy/retcom-hist-backfill.{service,timer}` (night window) + `reports/backfill/` morning report.
6. Tests for every calculation (adjustment factor, lag rule, aggregation, window split), ruff + mypy strict, pip-audit.
   No new dependency planned (pandas/polars, httpx, SQLAlchemy already exist).

Estimate: one long session.

---

## 6. Fundamentals: the honest limit

- **Free and allowed:** Screener free account Excel export, by **you**, one company at a time. About 35 a day for 14 days
  covers the Nifty 500. Whether the free export holds 10 years annual + ~10 quarters is **[Unverified]**. Check it on Day 0 with one
  file in `data/raw/inbox/screener/`.
- **Upstox fundamentals API** (free with an Upstox account): if the Day-0 test shows usable depth, it can run automatically
  and replace most of the clicking. **[Unverified]** depth and terms.
- **Exact filing dates:** NSE "financial results" / board-meeting exports by date range (manual, ~15 files). Without them
  we use the 45/60-day lag rule.
- **Not free at all:** 15 years of point-in-time quarterly data for all stocks. Options if you want it later:
  Screener Premium ₹4,999/year (~10 years, still no filing dates), CMIE Prowess via an institution.

---

## 7. Decisions needed from you

| # | Question | My default |
|---|---|---|
| D1 | Approve the source decisions in section 2 (reject scrapers, SmartAPI as main source)? | Yes |
| D2 | 1m universe: **all NSE stocks** (15 nights, ~53 GB) or Nifty 500 only (7 nights, ~17 GB)? | All NSE, Nifty 500 first |
| D3 | Store 1m in TimescaleDB (one local DB, as you asked) rather than Parquet files? | TimescaleDB (Parquet export later for fast backtests) |
| D4 | Fundamentals: Screener export by hand (~35/day) + test Upstox API? | Yes, both |
| D5 | BSE-only stocks (~2,500 small, illiquid names): skip? | Skip for now |
| D6 | F&O expired history (Fyers Prime ₹589/month): out of scope for this free plan? | Out of scope; keep recording live F&O |
| D7 | You said "15 days" and also "50 days". I planned **15 nights**. Correct? | 15 |

---

## 8. As built (Day 0, 2026-12-08) and daily runbook

**What exists now**

| Part | Where |
|---|---|
| Schema `hist` (migration 0005, applied) | `src/retcom_market/hist/db.py`, `ddl.py` |
| 15-night schedule as data | `hist/schedule.py` |
| Downloader (resumable jobs, newest daily window first, stops at listing date, 28-day 1m windows with the 8,000-row split, quality flags) | `hist/runner.py`, `hist/prices.py`, `hist/store.py` |
| Manual-file importers (NSE corporate actions CSV, niftyindices constituent CSV, Screener Excel) | `hist/importers.py` |
| CLI | `python -m retcom_market.hist nightly | status | import | maintain` |
| Trigger | Manual only: `python -m retcom_market.hist chunk --expect N` (timer removed 2026-12-09) |
| Morning report | `reports/backfill/<date>.md` |
| Tests | `tests/hist/` (35 tests; DB tests need `TEST_DATABASE_URL`) |

**Changes from sections 3–5, found while building**

1. **Timeframes:** 5m, 15m and 1h are stored tables (`hist.candles_5m/15m/1h`), rebuilt for each
   security-year right after its 1m download. TimescaleDB continuous aggregates were tested and
   dropped: refresh took ~18 s per year on a few thousand rows. 3m, 10m, 30m, 1w and 1mo are views
   (filter by `security_id` and time when you query them). `hist.v_candles_1d` / `v_candles_1m` show
   symbol + prices in rupees.
2. **Prices are stored as integer paise** (`open_p` … `close_p`), exact and compact. SmartAPI prices
   have 2 decimals (probed); anything finer is rounded HALF_UP and counted per job.
3. **md-bulk overlap:** the existing `retcom-md-bulk` timer already downloads F&O stocks and 6
   indices to Parquet (`data/md/hist`). The backfill does **not** download those again; it imports
   the Parquet files into `hist` before and after every run. `md bulk` now uses the shared Redis
   rate limit (it used a per-process limit, so together the two could exceed Angel's 2,000/h).
4. **Universe:** "all NSE stocks" = series EQ, BE, BZ, SM, ST in today's master (~3,500 incl. SME).
   Nifty 500 = the imported niftyindices list if present, else the 500 most traded EQ-series stocks
   (median close × volume, last 250 days).
5. **Nights roll on automatically:** when a night has no pending jobs the runner plans the next one
   in the same run; a slow night spills over. After night 15 it switches to a **daily top-up**
   (1 daily + 1 one-minute call per security). When the top-up sees older closes changed by > 0.5 %
   (source re-adjusted for a split/bonus), it re-queues that security's full history.
6. **Safety stops:** never starts 08:00–16:00 IST on weekdays; stops at 08:00; stops below 25 GB free
   disk; one runner at a time (Postgres advisory lock); 30 errors in a row → stop.
7. **The PC is not always on (found 2026-12-09):** nights 1–2 were cut by shutdowns after 16 and 3
   minutes. So the timer now starts the run at 16:10 on weekdays (stops 19:20, before the advisor
   runs), at 20:50 every night (stops 08:00), at 08:05 on weekends (runs until next 08:00) and 5
   minutes after every boot. On shutdown it stops within seconds, releases the job and still writes
   its report (`reports/backfill/<date>_<HHMM>.md`, one per run). A job cut off 4 times is marked
   `failed` (`interrupted`) instead of blocking the schedule; night 15 retries all failures.
   **The 15-night target assumes the PC is on for most of each night.** Each hour it is off delays
   the plan by about one hour of downloads.

**Daily session ("backfill day N"), 10–20 minutes**

1. `python -m retcom_market.hist status` and read `reports/backfill/<today>.md`.
2. Fix anything in "Errors"; failed jobs retry automatically (4 attempts; night 15 resets them).
3. Put the day's manual files in `data/raw/inbox/` (folders below), then
   `python -m retcom_market.hist import`. A file with an unexpected layout is reported as
   `error: ...` with the header it saw; we adapt the importer that day.
   - `corp_actions/` NSE → Corporate Actions → Equity → date range (1 year) → CSV
   - `index/NIFTY500/` niftyindices.com → Nifty 500 → constituent list CSV; put the date in the
     name, e.g. `ind_nifty500list_2026-12-08.csv`
   - `screener/consolidated/` (or `standalone/`) Screener.in → company page → Export to Excel.
     Name the file `SYMBOL.xlsx` if the company name does not match the Nifty 500 list.
4. Check disk (`df -h /`). Then, when you say "continue", run the next chunk.
