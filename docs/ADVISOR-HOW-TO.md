# Financial Advisor — how to use (Phase 1: paper trading only)

The advisor **recommends only**. It never places orders. Every idea is a paper trade until the
Phase 1 exit criteria are met (ARCHITECTURE.md §11). You decide on, and place, any real trade yourself.
Not investment advice.

## 1. One-time setup
1. `stock-market/.env` (git-ignored). Set only what you have:
   - `DATABASE_URL=postgresql+psycopg://…` (approved storage). Then `cd stock-market && .venv/bin/alembic upgrade head`
     (creates schemas `news` and `advisor`). Without it, the advisor uses `data/advisor/advisor-dev.sqlite`.
   - The `ANGEL_*` keys (set with `backend/.venv/bin/python -m retcom.devenv --angel`) turn on Angel One data:
     Indian daily prices for stocks and indices, option chains (`advisor data options --underlying NIFTY`), and
     later intraday bars. Read-only data endpoints only. Upstox is no longer used (2026-12-07).
   - `advisor data fundamentals [--symbols A,B]` pulls annual fundamentals from Yahoo (free, unofficial) into the
     scorecard; pledge % and auditor opinion are not in Yahoo and show as "unknown".
   - `FRED_API_KEY=…` (optional, free) for later US-yield series.
2. News sync (existing): `systemctl --user enable --now retcom-news` (see README "News sync").
3. Schedule. Copy the units and enable the timers:
   ```
   cp stock-market/deploy/retcom-advisor-*.{service,timer} ~/.config/systemd/user/
   systemctl --user daemon-reload
   systemctl --user enable --now retcom-advisor-{premarket,intraday,eod,expiry,weekly,review}.timer
   loginctl enable-linger "$USER"
   ```
   Timers (IST): premarket 08:15 · intraday 09:35 then :05/:35 to 14:35 (skipped with no broker token)
   · EOD 19:30 · expiry plan 20:00 on the eve of NSE weekly expiry · weekly report Sat 10:00
   · monthly review first Sat 11:00. Each run has a $ cap (3 / 1 / 4 / 5). Logs: `stock-market/reports/logs/`.
4. Fill the **NSE holiday list** in `src/retcom_market/advisor/defaults/rules.toml` ([holidays]). It isn't in the
   knowledge base yet. Until it's filled, holidays count as trading days.

## 2. Every evening (about 2 minutes): manual NSE files
NSE's Terms of Use forbid automated collection, and its RSS feeds refuse non-browser clients. So download these
in your browser and save them to `stock-market/data/raw/inbox/`:

| File | NSE page (nseindia.in) | Command |
|---|---|---|
| FII/DII provisional (CSV) | Market Data → FII/DII trading activity | `bin/advisor import --kind fii_dii data/raw/inbox/<file>.csv` |
| Participant-wise OI (CSV) | All Reports → Derivatives → "F&O - Participant wise Open Interest" | `bin/advisor import --kind participant_oi --date YYYY-MM-DD data/raw/inbox/<file>.csv` |
| Bulk / block deals (CSV) | Market Data → Large deals | `bin/advisor import --kind bulk_block [--deal-type block] data/raw/inbox/<file>.csv` |
| Fundamentals (Retcom template) | your own sheet: columns in `data/manual_import.py` FUNDAMENTAL_COLUMNS | `bin/advisor import --kind fundamentals data/raw/inbox/<file>.csv` |

The column layouts are [verify on the first real file]. The import lists unknown columns and rejected lines.
If flows are not imported, the money-flows agent reports them **stale** and gives no flow view.

## 3. Running by hand
From the Retcom workspace root:
- Interactive: `claude --agent financial-advisor`, then type `/advisor-premarket`, `/advisor-eod`, `/advisor-status` …
- Headless (same as the timers): `stock-market/deploy/advisor-run.sh eod`
- Engine only (no AI cost): `stock-market/bin/advisor status | regime | news-check --scope swing | scan --style swing | paper status | perf --by strategy`

## 4. Reading a report
`stock-market/reports/<date>/<run>.md`. Every recommendation shows instrument, side, entry, stop loss, targets,
timeframe, quantity, risk ₹ and %, R:R, confidence (band + score, **not a probability**), reasons (technical,
fundamental, news, flows), knowledge files used, invalidation rule, data snapshot ids, and the time.
"Evidence: unproven" means the strategy hasn't passed backtest gates yet. Treat it as a learning paper trade.
"No recommendation" is a normal, honest outcome.

## 5. Self-improvement loop (nothing changes silently)
- `bin/advisor backtest` re-runs the walk-forward test of the active swing params and registers per-setup evidence.
  A strategy with ≥ 30 out-of-sample trades and negative expectancy is **vetoed automatically**.
- The performance-reviewer proposes changes: `bin/advisor change propose` → `change backtest --id N`
  (gates 2–3, must beat the current version out of sample) → status `shadow`.
  Gates 4–6 (robustness, Monte Carlo, ≥ 30 shadow paper trades) still apply before you promote it.
- Every step is appended to `stock-market/CHANGELOG-advisor.md`. Undo: `bin/advisor change rollback --id N`.
- Strategies auto-pause when their rolling 30-trade expectancy is below 0.

## 6. Safety rails
- No order code exists. `.claude/hooks/advisor_guard.py` blocks order-like calls in every session.
  Advisor agents may only run `stock-market/bin/advisor` and `bin/news`, and can't edit files or read secrets.
- The risk engine (`defaults/risk.toml`) is final: 0.5% risk per trade, 5% open risk, −2% daily stop (intraday −1.5%),
  3% sector risk, 15% max position, VIX > 25 → half size, drawdown 10% → half size, 20% → pause. Options are defined-risk only.
