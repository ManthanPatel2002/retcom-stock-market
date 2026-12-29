# Free Sources for the Three Remaining Gaps (2016–2026)

Status: research + one small read-only SmartAPI probe, 2026-12-09. No code, schema or backfill changes.
**Update 2026-12-29:** a free 1-minute history of expired index options from May 2021 is loaded: [OPTION-HISTORY.md](OPTION-HISTORY.md).
Follows [FYERS-COMPATIBILITY.md](FYERS-COMPATIBILITY.md) §5 (coverage gaps).

Knowledge used: `23-financial-data/data-engineering.md` §6 (**[Fact]** viewing data publicly does not grant bulk-download
rights; scraping can break terms; broker APIs are licensed for the account holder's own use),
`12-company-analysis/case-study-data-spec.md` (India primary source = NSE/BSE results XBRL),
`03-fundamental-analysis/quarterly-results.md` (LODR Reg. 33 lag rule).

Markers: **[Verified]** = official page read or our own probe today · **[Claim]** = third-party page, not checked ·
**[Unverified]** = not found.

---

## 0. Short answers

| Gap | Free and legal? | Best free route | What stays missing |
|---|---|---|---|
| **Stock 1-minute data, 2016** | **Partly.** New finding today: **Angel One serves stock 1m from 3 Oct 2016** (our backfill starts at 1 Jan 2017). | Add Oct–Dec 2016 to the Angel backfill (~4 calls per stock) | **Jan–Sep 2016.** No official free source. The only free copy is a Kaggle dataset of unclear origin (§1.3). |
| **Expired F&O intraday, 2016 – Oct 2018** | **No.** No official free source has it. | Real **daily** data for every contract from NSE F&O bhavcopy (manual), plus **synthetic minute prices** calibrated to it, using Angel NIFTY/BANKNIFTY 1m (available from 2015) | Real minute prices of options before Oct 2018 (paid vendors only) |
| **Fundamentals (annual + quarterly), 2016–2026** | **Annual: yes, by hand. Quarterly: only recent years automatically.** | Annual: Screener free Excel export (manual, ~10 years **[Unverified]**). Quarterly: **Upstox Fundamentals API** (official, free, can run automatically; depth ~4–5 years **[Unverified]**) + Screener quarters sheet | **Quarterly 2016 – ~2021** for most stocks. Only by hand from BSE/NSE filings, so practical only for a short watchlist. |

---

## 1. Stock 1-minute data for 2016

### 1.1 Our probe today **[Verified]** (8 read-only `getCandleData` calls through the shared Redis limiter, while chunk 1 was running)

| Call | Rows | First bar → last bar (IST) |
|---|---|---|
| RELIANCE 1m, 1–20 Aug 2016 | 0 | — |
| RELIANCE 1m, 1–20 Sep 2016 | 0 | — |
| RELIANCE 1m, 19 Sep – 1 Oct 2016 | 0 | — |
| **RELIANCE 1m, 3–21 Oct 2016** | **4,875** | 2016-10-03 09:15 → 2016-10-21 15:29 |
| **INFY 1m, 3–21 Oct 2016** | **4,875** | 2016-10-03 09:15 → 2016-10-21 15:29 |
| **RELIANCE 1m, 1–20 Nov 2016** | **4,875** | 2016-11-01 09:15 → 2016-11-18 15:29 |
| RELIANCE 1m, 20 Dec 2016 – 6 Jan 2017 | 5,250 | 2016-12-20 09:15 → 2017-01-06 15:29 |
| HDFCBANK 5m, Mar 2016 | 0 | — |
| RELIANCE 1h, Jan–Jun 2016 | 0 | — |
| NIFTY 1m, 1–20 Dec 2014 | 0 | (index 1m starts Jan 2015, as probed on 7 Dec) |

(One more call, RELIANCE 1–20 Dec 2016, returned `rate_limited` because it competed with the running chunk. The call after it shows that December exists.)

**Result:** stock intraday on SmartAPI starts on **Monday 3 Oct 2016**, for all timeframes. Nothing exists before that.
`hist/prices.py` has `INTRADAY_START["EQ"] = 2017-01-01`, so **Oct–Dec 2016 (~60 sessions) is free but not planned.**
This corrects HISTORICAL-DATA-REPORT §4.2, which said "stock 1m starts between Jul 2016 and Jan 2017".
Cost: about 4 extra 28-day calls per stock. That is ~2,000 calls for Nifty 500 (≈ 1 hour) or ~7,000 for all NSE.

### 1.2 Jan–Sep 2016: other places checked

| Source | 2016 stock 1m? | Cost | Legal / quality | URL |
|---|---|---|---|---|
| Angel One SmartAPI | **No** (probe above) | free | — | — |
| FYERS | No (intraday from Jul/Dec 2017) | Prime ₹589/mo | — | FYERS-COMPATIBILITY §1 |
| Upstox | No (1m from Jan 2022) | free | — | HISTORICAL-DATA-REPORT §3.2 |
| ICICI Breeze | No ("3 years of data", rolling) **[Verified]** | free | static IP since 1 Apr 2026 | https://www.icicidirect.com/futures-and-options/api/breeze |
| Zerodha Kite | "several years", depth not stated | ₹500/mo | — | https://kite.trade/docs/connect/v3/historical/ |
| Kaggle `hk7797/stock-market-india` | No (starts 1 Jan 2017) **[Verified metadata]** | free | CC BY-NC-SA 4.0; 150 stocks; last update Jan 2021 | https://www.kaggle.com/datasets/hk7797/stock-market-india |
| GitHub `ShabbirHasan1/NSE-Data` | No (2017–2020, copied from the Kaggle set above) | free | GPL-3.0 | https://github.com/ShabbirHasan1/NSE-Data |
| **Kaggle `debashis74017/algo-trading-data-nifty-100-data-with-indicators`** | **Claims "2015 to 2026"** for Nifty 100/500 stocks, 1m, 21 GB, one CSV per stock **[Verified metadata; per-file ranges unchecked]** | free (Kaggle account) | Labelled "CC0", **but** the uploader writes "collected from the internet and some google drive … I don't own these datasets" and "retrieved from the NSE India website". "RESEARCH PURPOSE ONLY". Today's constituents only (survivorship bias). | https://www.kaggle.com/datasets/debashis74017/algo-trading-data-nifty-100-data-with-indicators |
| Kaggle `debashis74017/stock-market-data-nifty-50-stocks-1-min-data` | Same author, Nifty 100, 5.6 GB; one file reportedly starts 26 Dec 2015 **[Claim]** | free | Same caveats | https://www.kaggle.com/datasets/debashis74017/stock-market-data-nifty-50-stocks-1-min-data |
| `openchart` (Python, NSE chart endpoints) | depth unknown | free | **Reject:** automated collection from NSE pages (NSE ToU, project rule) | https://github.com/marketcalls/openchart |
| NSE Data & Analytics | Yes (trade-level) | ₹1.1 lakh/yr per segment | Licensed | HISTORICAL-DATA-REPORT §3.2 |
| Global Datafeeds / TrueData | Yes (GDFL 1m since 2010 **[Claim]**) | paid | Licensed vendors | HISTORICAL-DATA-REPORT §3.2 |

### 1.3 Knowledge conflict: needs your decision

The debashis Kaggle data is the only free copy of Jan–Sep 2016 stock 1m. Its own description says it came from the NSE website
and "the internet". Knowledge `data-engineering.md` §6 **[Fact]** says viewing data publicly gives no bulk-download rights,
and the NSE ToU forbids automated collection. A CC0 label from someone who says they don't own the data does not make it
licensed. **Using it is a grey area for personal research. I recommend not mixing it into `hist`.** If you want it anyway:
- keep it in a separate quarantined table with `source = kaggle_debashis`, never shown to anyone else;
- check it before use against Angel 1D (daily OHLC rebuilt from the 1m bars must match the Angel close and volume within tolerance), and check its adjustment basis around a 2016 split/bonus;
- remember it covers only today's Nifty 100/500 names (survivorship bias).

---

## 2. Expired F&O intraday, Jan 2016 – Oct 2018

### 2.1 What exists

| Source | Covers 2016–Oct 2018 intraday? | Cost | Notes | URL |
|---|---|---|---|---|
| FYERS | No, starts **10 Oct 2018** **[Verified]** | Prime ₹589/mo | — | FYERS-COMPATIBILITY §1 |
| Dhan Data API | No, "last 5 years" rolling ATM±10 **[Verified]** | ₹499/mo | — | https://docs.dhanhq.co/docs-export.md |
| ICICI Breeze | No, "3 years of data" **[Verified]** | free | — | https://www.icicidirect.com/futures-and-options/api/breeze |
| Upstox Plus | No (expired data from ~2024) | free to activate | — | HISTORICAL-DATA-REPORT §3.2 |
| Zerodha Kite | No (daily continuous **futures** only) **[Verified]** | ₹500/mo | — | https://kite.trade/docs/connect/v3/historical/ |
| Kaggle `djjain21/nse-bse-and-mcx-f-and-o-historical-data-1-min-and-tick` | Says "NSE F&O 1-Minute OHLCV, Jan 2015 – Jun 2026" | — | **The dataset is only 1.9 MB.** That is a sample/advert for a paid product, not the data. | https://www.kaggle.com/datasets/djjain21/nse-bse-and-mcx-f-and-o-historical-data-1-min-and-tick |
| Kaggle `npartha/…weekly-options-1-minute…` | No (2024–2026) | free | Apache 2.0 | Kaggle search |
| Hugging Face `rissin/nse-options-intraday` | No: intraday from Oct 2024; **daily** bhavcopy NIFTY from 2001, BANKNIFTY from 2005 | free | licence "other"; source = NSE bhavcopy + Upstox | https://huggingface.co/datasets/rissin/nse-options-intraday |
| CloudTraderPro | Free "few expiries" samples, years not stated; full data paid via Telegram | — | No licence; source not stated | https://cloudtraderpro.in/free-historical-options-data/ |
| indfolio comparison (Nov 2026) | "What nobody gives away is minute-level history for expired options." | — | Matches our finding | https://indfolio.com/blog/nse-historical-data-free |
| **NSE F&O bhavcopy** (daily, every contract: OHLC, settle, OI, contracts traded) | **Daily only**, full 2016–2018 | free | **Manual download only** (NSE ToU). ~700 trading days. Also "Historical Contract-wise Price Volume" by date range on the NSE derivatives reports page. | https://www.nseindia.com/all-reports-derivatives |
| `nser` R package / `jugaad-data` (bhavcopy downloaders) | daily | free | **Reject:** automated NSE download (already rejected in BACKFILL-15Y-PLAN §2) | https://zenodo.org/records/5115977 |
| Global Datafeeds, TrueData, NSE Data & Analytics | Yes | paid | Licensed | HISTORICAL-DATA-REPORT §3.2 |

### 2.2 Best free approach: "bhavcopy-calibrated synthetic minutes"

Real minute prices don't exist for free. The closest free result:
1. **Real underlying minutes:** NIFTY/BANKNIFTY 1m from Jan 2015 and stock 1m from Oct 2016 come from Angel (already in the backfill).
2. **Real daily option data:** NSE F&O bhavcopy, downloaded by hand. Only index options are needed for our option strategies,
   so one file per day covers all strikes. With NSE's date-range "Historical Contract-wise" export, ~1 export per underlying per month
   is about **70 exports** for NIFTY + BANKNIFTY over Jan 2016 – Oct 2018 **[Unverified: that the export allows a whole month and all strikes]**.
3. **Implied volatility per strike per day:** solve Black-76 from the bhavcopy settle/close price. Then build minute prices from the
   real underlying minutes with that IV (our `strategies` synthetic options engine already does this from VIX).
   **India VIX 1m from Angel** (VIX daily from 2008) can move the IV level inside the day.
4. **Label it clearly:** `source = synthetic_bhav`, never mixed with real FYERS data. Fills, slippage and spreads are modelled, not observed.
   Use it for direction and timing studies. Don't use it for spread or slippage-sensitive results.

Estimated work: about 70 manual exports (or ~700 daily files), a new importer (strict Pydantic schema), an IV solver (with unit tests),
and a synthetic generator. This is a design choice, so it needs your approval before any build.

---

## 3. Fundamentals 2016–2026, annual and quarterly

### 3.1 Sources checked

| Source | Annual depth | Quarterly depth | Cost | Automation allowed? | URL |
|---|---|---|---|---|---|
| **Screener.in free (Hobby)** | ~10 years **[Unverified]**. The Premium page says "Excel Automation" is on the free plan too; depth not stated | Quarters sheet (~10–13 quarters) **[Unverified]** | ₹0 | **Manual only.** Terms: "personal, non-commercial transitory viewing only"; no mirroring | https://www.screener.in/premium/ , https://www.screener.in/guides/terms/ |
| **Upstox Fundamentals API** (since 11 May 2026) | Yearly income statement, balance sheet, cash flow, ratios, shareholding, corporate actions, by **ISIN**, standalone/consolidated. Examples show FY2022–FY2026; max depth **[Unverified]** | `time_period=quarterly` supported; depth **[Unverified]** | **Free** ("All trading + data APIs are free of cost") **[Verified]**; needs an Upstox account | **Yes, official API.** Usage policy allows storing data locally "for your own private use only". That policy is written for market data; whether it covers fundamentals is **[Unverified]**. Rate limit 50/s, 500/min | https://upstox.com/developer/api-documentation/announcements/company-fundamentals-api/ , https://upstox.com/developer/api-documentation/api-usage-policy/ , https://upstox.com/trading-api/ |
| Yahoo (`yfinance`, already used for the scorecard) | ~4 years | ~5 quarters | free | Unofficial; cross-check only | existing `advisor/data/fundamentals_yahoo.py` |
| DalalOS (BSE/NSE XBRL) | **Free plan: 3 years**, 50 credits/month. Paid plans from FY2018-19 | quarterly P&L + ratios | free / ₹199+ | Yes (terms allow local storage) | https://dalalos.in/pricing , https://dalalos.in/terms |
| Stoxim | "3 yrs" **[Claim]**, XBRL-parsed | quarterly + annual **[Claim]** | free 500 req/day | Terms not found | https://www.stoxim.com/ |
| Fincrux | not stated | not stated | free 5 req/day | Terms not found | https://fincrux.org/pricing |
| HF `HarshitKZ/india-quarterly-results-2019-2026` | — | Quarter-ends Dec 2018 – Mar 2026, only 8k rows, **news-derived** | free | CC BY-NC 4.0 (personal OK) | https://huggingface.co/datasets/HarshitKZ/india-quarterly-results-2019-2026 |
| Kaggle `kalyan197/…daily-ohlcv-and-fundamentals` | **None**: current P/E, P/B etc. pasted onto every row (not history) | — | free | — | Kaggle |
| **BSE / NSE results filings (XBRL / PDF)** | full, since well before 2016 | full | free | **Manual only** (NSE ToU; BSE ToU page could not be fetched: 403) | case-study-data-spec.md |
| Company annual reports (PDF) | full | — (annual only) | free | Manual | company IR / BSE |
| MCA21 AOC-4 XBRL | full | — | per-document fee **[Unverified]** | Manual | site returned 403 |
| Screener Premium | ~10 years | more quarters + "Download Results" | ₹4,999/yr | Manual export | https://www.screener.in/premium/ |

### 3.2 Best free combination for 2016–2026

| Need | Route | Covers | Effort |
|---|---|---|---|
| **Annual FY2016–FY2026**, Nifty 500 | Screener free export by hand (importer already exists: `hist import`, `screener/`) | ~10 years → FY2016/17 onward **[Unverified until your first file]** | ~35 companies a day for ~14 days (already in the backfill plan) |
| **Quarterly, recent (~2021/22 → now)**, all stocks | **Upstox Fundamentals API**, automatic, nightly, by ISIN | ~4–5 years **[Unverified]** | Free Upstox account (yours to open) + a new adapter (design approval) |
| Quarterly, **2016 → ~2021** | BSE/NSE results filings by hand | only for a **short watchlist** (e.g. 20 names × 20 quarters = 400 files) | heavy |
| Filing dates (point-in-time) | NSE board-meeting / results export by date range (manual, ~15 files) or the LODR 45/60-day lag rule | all years | light |
| Cross-check | Yahoo (existing), Upstox vs Screener | — | automatic |

**Honest limit:** free + legal + automatic **quarterly** data for **all stocks back to 2016** does not exist. The legal
automatic route (Upstox) probably reaches ~2021. Screener Premium (₹4,999/yr) adds ~10 years of quarters, still by
hand and without filing dates. Full point-in-time history needs CMIE Prowess (institutional) or NSE's paid corporate data.

---

## 4. Recommended next steps (each needs your OK)

1. **Add Oct–Dec 2016 stock 1m to the Angel backfill.** Change `INTRADAY_START["EQ"]` to 2016-10-01 and plan the extra jobs
   **after chunk 15** (or as an extra chunk), so the running chunks are not disturbed. Free, ~2,000–7,000 calls.
2. **Open a free Upstox account** (you), add the keys to `.env` yourself, then I test the Fundamentals API depth on 5 companies.
   If it reaches ≥ 4 years of quarters, build an `upstox_fundamentals` importer into `hist.fundamentals` (`source = upstox`).
3. **Send your first Screener export** (one company) to `data/raw/inbox/screener/`, so we can confirm its real depth (annual years, quarter count).
4. **Expired F&O 2016–2018:** decide whether the bhavcopy-calibrated synthetic approach (§2.2) is worth building. If yes, try one NSE
   "Historical Contract-wise" export by hand for NIFTY options in one month to confirm the layout.
5. **Jan–Sep 2016 stock 1m:** decide on the Kaggle dataset (§1.3). My default is **don't use it**, and accept that stock intraday starts in Oct 2016.

---

## 5. Sources (as of 2026-12-09)

- Angel SmartAPI probe: scratch script `/tmp/claude-1000/s/159155354300/scratchpad/probe2/probe.py` (not committed)
- https://www.icicidirect.com/futures-and-options/api/breeze · https://api.icicidirect.com/breezeapi/documents/index.html
- https://kite.trade/docs/connect/v3/historical/ · https://docs.dhanhq.co/docs-export.md
- https://upstox.com/developer/api-documentation/announcements/company-fundamentals-api/ · https://upstox.com/developer/api-documentation/get-income-statement/ · https://upstox.com/developer/api-documentation/api-usage-policy/ · https://upstox.com/developer/api-documentation/rate-limiting/ · https://upstox.com/trading-api/
- https://www.screener.in/premium/ · https://www.screener.in/guides/terms/
- https://dalalos.in/pricing · https://dalalos.in/terms · https://www.stoxim.com/ · https://fincrux.org/pricing
- Kaggle metadata API (`/api/v1/datasets/view/…`): debashis74017 (3 datasets), hk7797/stock-market-india, djjain21/…, kalyan197/…
- https://huggingface.co/datasets/rissin/nse-options-intraday · https://huggingface.co/datasets/HarshitKZ/india-quarterly-results-2019-2026
- https://github.com/ShabbirHasan1/NSE-Data · https://github.com/marketcalls/openchart · https://zenodo.org/records/5115977
- https://cloudtraderpro.in/free-historical-options-data/ · https://indfolio.com/blog/nse-historical-data-free
- https://www.nseindia.com/all-reports-derivatives (NSE ToU page timed out today; the ToU rule is from knowledge §6 and NOTES)
