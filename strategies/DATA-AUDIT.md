# Strategy Library — Data Audit (2026-12-05)

Status: **desk audit only.** There is no `stock-market/.env` yet, so no live SmartAPI probe has run.
Every item marked **[Verify]** is checked with a live probe in Task 0.3 of [PLAN.md](PLAN.md), and the
results are added to this file.

Knowledge used: `20-recommendation-playbooks/data-inputs-catalogue.md` (§1–4 point-in-time rules),
`23-financial-data/data-engineering.md` (§4 biases, §6 licensing), `05-technical-analysis/evidence-and-backtesting.md`
(§2, §4), `17-quant/strategy-evaluation-metrics.md` (Gate 1). Project docs:
`backend/docs/paper-trading/SMARTAPI-NOTES.md` (§5, §6, §10) and `ARCHITECTURE.md` (§4.5, §8).

## 1. What we have today

| Item | State |
|---|---|
| Cached price history | **None.** `stock-market/data/` is 2.6 MB (advisor cache only). There is no `data/parquet/`. |
| SmartAPI downloader (`md/backfill.py`) | Built and unit-tested: splits into chunks by the max-days table, resumes after a break, writes Parquet, uses the Redis rate limiter. **Never run live.** |
| F&O recorder (`md/recorder.py`) | Built. It saves 1-minute candles + OI for live contracts so that we keep them after expiry. **Not running** (no `.env`, no timer). |
| Yahoo provider (`providers/yahoo.py`) | Quotes only. It can also fetch daily history, but this is not used for backtests (see §4). |
| Fundamentals | Manual CSV rows (`advisor/fundamentals.py`, `FundamentalRow`). **No historical data loaded.** |
| Index membership history | **None.** The advisor universe is a 51-name seed list. |
| Corporate actions | `sim.settlement` can apply them, but there is **no historical feed**. |
| India VIX history | **None.** |
| Backtest engine on `sim` | **Not built** (paper-trading PLAN Phase 5). `advisor/backtest.py` is a daily-bar swing test only. |

## 2. Price data per timeframe (SmartAPI `getCandleData`)

Rate limit: 2/s, 40/min, 2000/hr per client code. Our backfill budget is ≤ 1.5/s, ≤ 35/min, ≤ 1800/hr,
which leaves room for live use. Exchanges: NSE, NFO, BSE, BFO, MCX (no CDS).

| Timeframe | SmartAPI interval | Max days / request | How far back | Plan |
|---|---|---|---|---|
| 1m | ONE_MINUTE | 30 | **[Verify]** (not documented) | Download. All other intraday timeframes are built from it. |
| 3m | THREE_MINUTE | 60 | [Verify] | **Built from 1m** (exact, and it saves calls). Spot-check 20 days against SmartAPI. |
| 5m | FIVE_MINUTE | 100 | [Verify] | Built from 1m, plus spot-check. |
| 10m | TEN_MINUTE | 100 | [Verify] | Built from 1m, plus spot-check. |
| 30m | THIRTY_MINUTE | 200 | [Verify] | Built from 1m, plus spot-check. |
| 1h | ONE_HOUR | 400 | [Verify] | Built from 1m (bars start 09:15, so the last bar is 15:15–15:30). |
| 1D | ONE_DAY | 2000 | [Verify] (expected several years) | **Download separately.** This is the official daily OHLC, needed when 1m does not go back far enough. |

Request counts for a 10-year backfill (if the history exists):

| Universe | 1m requests | Time at 1800/hr | 1D requests | Rows (1m) | Parquet size (est.) |
|---|---|---|---|---|---|
| Indices (Nifty 50, Bank Nifty, Fin Nifty, Midcap Select, Sensex, India VIX) | ~6 × 122 = 730 | 0.5 h | 12 | ~5.6 M | < 0.2 GB |
| F&O stocks (~200 **[Changes often]**) | ~24,400 | ~14 h | 400 | ~190 M | ~4 GB |
| Nifty 500 (not in F&O) | +~36,600 | +~20 h | +600 | +~280 M | +~6 GB |

Disk: 378 GB free, so space is fine. RAM: the machine has 6 GB, so backtests read **one symbol-month at a time**
from Parquet (ARCHITECTURE §8). The download runs one job at a time, resumes after a break, and runs in the evening
or at night so that it does not slow the live feed.

**Gaps to verify in Task 0.3:**
1. **How far back 1m and 1D data go**, per segment (NSE cash, NFO futures, indices). Probe: request a 30-day 1m
   window in 2016, 2018, 2020 and 2022, and a 2000-day 1D window from 2010, for RELIANCE, NIFTY and one mid-cap.
   - If 1m goes back less than about 5 years, intraday strategies get a shorter history and a **~30%** holdout
     instead of 2 years. PLAN §3 handles this.
2. **Index candles:** check whether NIFTY / BANKNIFTY / INDIA VIX tokens return candles through `getCandleData`.
3. **Adjusted or raw prices:** check whether SmartAPI daily candles are adjusted for splits and bonuses.
   Probe a known split (for example a stock with a split in 2023–24). If they are raw, we need a corporate-actions feed (§5).
4. **Delisted and merged symbols:** check whether candles still return for a token that left the master (for example
   HDFC Ltd, merged in July 2023). If not, those stocks need another source (§4), or survivorship bias remains.
5. **Expired F&O tokens:** check whether candles still return for a contract that expired in the past
   (SMARTAPI-NOTES §5 expects "no").

## 3. F&O and options history

| Need | SmartAPI | Gap |
|---|---|---|
| Live contracts: 1m candles + OI | Yes (`getCandleData`, `getOIData` for live contracts only) | Nothing before today for contracts that have already expired. |
| **Expired contracts** (options and futures), intraday | **No documented way** (tokens leave the master) | **Main gap.** Without it, real-price options backtests over 5–10 years are not possible. |
| Expired contracts, end of day (OHLC, settle price, OI) | No | Available in the **NSE F&O bhavcopy archive** (daily file, every contract). NSE terms forbid automated collection (see NOTES), so it must be **downloaded by you** or bought from a vendor. |
| Continuous futures | Built from the downloaded contracts | Needs the expired contracts above. Index **spot** (§2) can stand in for index futures in research. |
| Historical lot sizes, expiry days, F&O ban list | `rules.toml` has dated values only from about 2024 | Old lot sizes and expiry weekdays must be added as dated rows (knowledge `02-official-sources/rules-data-spec.md`). Expiry-day rules changed in 2024–2025 (knowledge marks these **[Changes often]**). |

**What we can do without buying data:**
- (a) **Record from day 1.** The F&O recorder stores 1m + OI for the NIFTY/SENSEX weekly ATM ±10 strikes and
  the near-month contracts of liquid stocks. Real-price results build up from then: about 50 weekly expiries per year.
- (b) **Synthetic option prices** (Black-76 on the index spot + India VIX as the IV proxy, with a skew haircut). This is
  allowed for research only and is **never used to promote a strategy** (ARCHITECTURE §8).
- (c) **NSE F&O bhavcopy (EOD)**, if you download it. This gives real end-of-day prices for monthly and positional option
  structures that enter and exit at the close. It is **not enough for intraday or weekly-expiry-day strategies.**

## 4. Universe and survivorship

| Need | Source | Gap |
|---|---|---|
| Point-in-time index membership (Nifty 50/100/200/500), including stocks that were removed | NSE Indices press releases on index changes (public PDFs, semi-annual + ad hoc) | **None stored.** Without it, every equity backtest has survivorship bias (Gate 1 fails). Options: you download the change notices, or we buy a vendor file. |
| Historical F&O stock list (stocks added to and removed from F&O) | NSE circulars | Same as above. |
| Prices of delisted or merged stocks | SmartAPI [Verify §2.4] → else NSE cash bhavcopy archive (manual) → else vendor | If none works, the universe is "stocks listed today", and **the report will say so in every result**. |
| ASM/GSM history, price bands, circuits | NSE (manual) | Not needed for the first version. Circuits are checked from bar data (no fill at the limit price in the trade direction). |

Yahoo daily history is **not** used as a backtest source: it is not licensed for this use, delisted symbols are often
missing, and adjustments are not documented (`23-financial-data/data-engineering.md` §6). It may be used only as a
cross-check of SmartAPI daily closes.

## 5. Corporate actions

Needed for adjusted prices (raw + adjustment factors, `data-inputs-catalogue.md` §4) and for F&O adjustments.
Source: NSE/BSE corporate-action archives (manual CSV export) → vendor. **Not stored yet.** If SmartAPI 1D turns out
to be adjusted already [Verify §2.3], we still need the factors for 1m data and for dividend-aware total returns.

## 6. Fundamentals (5–10 years, point-in-time)

Needed by: CAN SLIM (C, A), quality/value/GARP portfolios, PEAD (needs result dates), and the long-term playbook
(5-year CFO, ROCE, debt).

| Option | Depth | Release dates (point-in-time)? | Cost / terms | Note |
|---|---|---|---|---|
| A. Exchange XBRL results filings (NSE/BSE) | ~2011+ for XBRL | **Yes** (filing timestamp) | Free, but **no automated collection** under NSE terms; BSE terms **[Verify]** | Best quality. Manual download is not practical for 500 stocks × 40 quarters. |
| B. Licensed vendor (e.g. CMIE Prowess, Ace Equity, Capitaline, Trendlyne/other data APIs) | 10–20 years | Usually yes, or a result date per quarter **[Verify per vendor]** | Paid. **Prices not checked — [Changes often]** | Cleanest route to honest results. Your choice and your budget. |
| C. Export from a screener site under your own account | ~10 years annual, fewer years quarterly | **No** → we use a conservative lag rule: available on (statutory deadline + 1 day), that is quarter end + 46 days (Q1–Q3) and + 61 days (Q4) | Free or low cost, for personal use; **read the site's terms first** | Works for annual-based factors. Too coarse for PEAD. |
| D. Price-only long-term strategies for now (momentum, low volatility, trend filter) | — | — | Free | Fundamental strategies stay "blocked: data" in the registry. |

Rule in all cases: a fundamental value is used only when `available_at ≤ decision_time`, and restated numbers are
added as new versions (never overwritten).

## 7. Other inputs

| Input | Use | Source | Gap |
|---|---|---|---|
| India VIX daily (and 1m if available) | Regime splits, synthetic option IV, options strategies | SmartAPI index token [Verify] → NSE historical VIX CSV (manual) | Not stored |
| Results / board-meeting dates | PEAD, event filters | Exchange announcements (manual / vendor) | Not stored. The news module has NSE/BSE announcements switched off. |
| Nifty 50 / Nifty 500 TRI | Benchmark | NSE Indices (manual CSV) | Not stored. The price index can stand in, clearly labelled. |
| 91-day T-bill yield | Sharpe risk-free rate, cash benchmark | RBI DBIE (manual) | Not stored. A flat 6.5% can stand in, labelled **[Uncertain]**. |
| Dated charges and STT history (2016+) | Costs in old years | Knowledge `01-history-and-basics/taxes-and-costs.md`, `sim/defaults/paper_rules.toml` | **Rules file starts at the current rates.** Older STT/stamp/exchange rates must be added as dated rows, or every old trade is costed at today's rates (stated as a limitation). |

## 8. What I need from you

**Required to start (Task 0):**
1. `stock-market/.env` with `ANGEL_API_KEY`, `ANGEL_CLIENT_CODE`, `ANGEL_PIN`, `ANGEL_TOTP_SECRET`,
   `ANGEL_CLIENT_PUBLIC_IP`, `DATABASE_URL`, `REDIS_URL` (and `MD_DATA_DIR` if not `data/`). Then I run the
   [Verify] probes in §2 and update this file.

**Decisions (each changes what can be tested honestly):**
2. **Historical F&O data:** (a) record from now only + synthetic research (free, default), or (b) buy intraday
   expired-options history from a vendor. Tell me your budget, and I'll compare vendors before you buy. Without (b),
   **no option strategy can reach "approved" on 5–10 years of real prices.** They can only be promoted after forward paper trading.
3. **NSE F&O bhavcopy (EOD, expired contracts):** are you willing to download the archive by hand (or buy it)?
   This enables real-price tests of monthly option structures.
4. **Fundamentals:** option B (vendor), C (screener export, with the lag rule), or D (price-only for now). Default: **D now, C later.**
5. **Survivorship:** download the NSE index-change notices yourself, or buy a membership file? Default: **build from the
   NSE notices** (I'll give you the list of files to fetch). Until then, results carry a "survivorship-biased" label.
6. **Corporate actions + India VIX + TRI:** a one-time manual export from NSE (I'll give you the exact pages).

## 9. Data quality checks (run on every load)

From `23-financial-data/data-engineering.md` §2. Each check stops the load or marks the bar:
- OHLC order (low ≤ open, close ≤ high), no negative or zero prices or volume, timestamps inside the session in UTC.
- Missing 1m bars (flag a gap, do not fill it with made-up prices), duplicate bars, and jumps > 20% not explained
  by a corporate action.
- 1m bars rolled up to 1D must match the downloaded 1D close (within one tick). Any mismatch is reported.
- Every row stores `source`, `downloaded_at` and a version, so corrections are added, not overwritten.
