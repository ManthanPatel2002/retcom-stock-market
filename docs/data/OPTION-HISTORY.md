# Option history: what we have, how to update it, what it may be used for

Status: built and loaded 2026-12-29. Knowledge used: `news/sources-india.md` §3a, `23-financial-data/data-engineering.md` §6,
`14-derivatives/`, `19-events/event-calendar.md`.

| Source | Covers | Folder (never committed) | Bid/ask |
|---|---|---|---|
| Our recorder (`retcom-md`) | NIFTY + BANKNIFTY full chain, every minute, from 2026-12-29 | DB `md.chain_snapshots` | yes |
| Hugging Face `thetrademarkk/india-index-options-1m`, revision `0f4800e4`, CC BY-NC 4.0 | 1-minute prices, volume, OI. NIFTY expiries 2021-05-27 to 2026-05-26, BANKNIFTY to 2026-06 | `data/md/options/hf` (raw), `clean` (checked) | no |
| NSE daily F&O file | end of day, every contract, official | `data/md/options/nse` | no |

**NSE files are never downloaded by a script.** NSE's terms forbid systematic or automated collection **[Fact]**. Download them
in a browser from https://www.nseindia.com/all-reports-derivatives and import the folder.

## Commands (in `stock-market/`)
```
.venv/bin/python -m retcom_market.md options fetch                # missing files only; checksums verified
.venv/bin/python -m retcom_market.md options check                # clean new files, compare with our index minutes
.venv/bin/python -m retcom_market.md options import-nse ~/Downloads/nse
.venv/bin/python -m retcom_market.advisor strategy backtest --id options_weekly --version 1 --universe real_options
```

## Check results, 2026-12-29
329 files, 321 passed, 101.1 million rows, 31.8 million exact copies removed. Near the money, option prices differ from our own
index minutes by 0.09% (median file) and 0.48% (worst file); the futures carry explains part of it. Refused: 8 files of
June to August 2026 that end before their expiry day.

## Limits
- Unofficial, personal and non-commercial use only. A public app needs licensed data.
- No bid/ask: the test pays half a percent per leg **[Uncertain]**. Lot sizes are today's.
- BANKNIFTY has monthly expiries only. Far strikes are sparse.
- The real-price test is shown on the Scoreboard as a second test. It never passes or fails a gate.
- The NSE importer is tested on made-up files in both layouts, not yet on a real one.
