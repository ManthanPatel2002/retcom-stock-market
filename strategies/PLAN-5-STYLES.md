# Nakshatra — 5 strategies on Angel One, backtested, self-improving, auto paper-traded (2026-12-07)

Approved by the user on 2026-12-07 ("make plan and complete all the things end to end, I approved all the things").
Builds on [PLAN.md](PLAN.md) (strategy library; its decision defaults A1–A7 are now accepted) and
[DATA-AUDIT.md](DATA-AUDIT.md). **PAPER ONLY.**

**Knowledge used:** `20-recommendation-playbooks/` (swing-positional, long-term, intraday, options, recommendation-framework),
`17-quant/robustness-testing.md`, `17-quant/strategy-evaluation-metrics.md`, `05-technical-analysis/evidence-and-backtesting.md`,
`14-derivatives/option-strategy-selection-and-risk.md`, `03-fundamental-analysis/key-ratios.md`, `19-events/`, `news/`.

## The 5 strategies the user asked for

| # | User's words | Strategy id | Built from (PLAN.md §B) | Fundamental part | Technical part | News part |
|---|---|---|---|---|---|---|
| 1 | Swing, stocks, fundamental + technical | `swing_ft` | SW2 breakout / SW1 pullback | scorecard ≥ threshold (quality, growth, debt), no red flags | trend + base breakout or pullback, volume, regime | NEWS-CHECK veto before entry |
| 2 | Long term, fundamental + technical | `longterm_ft` | LT1 momentum + LT5/LT7 quality | quality + valuation composite (ROE/ROCE, CFO/PAT, debt, earnings yield) | 12-1 momentum rank, trend exit (20-month SMA) | thesis-break news → review |
| 3 | Intraday, a stock with fresh company news, fundamental + technical | `intraday_news` | ID1 ORB / ID2 VWAP on "stocks in play" | sanity filter (no red flags, min market cap) | opening-range / VWAP trigger, relative volume | company news in the last 18 h with impact score ≥ threshold picks the stock |
| 4 | Intraday options, fundamental + technical + news | `options_intraday` | OW2 ATM/ITM option buying on index signals | index regime / macro calendar | index ORB / VWAP trigger, IV filter | no entry near high-impact events; news bias filter |
| 5 | Weekly-expiry options, fundamental + news + technical | `options_weekly` | OW1 iron fly/condor (range) or debit spread (trend) | macro calendar, FII flows | regime (trend vs range), OI range, IV percentile | event filter (RBI, CPI, Fed, results) |

All five are **defined-risk**: stop at entry, sized by risk %. Naked short options are never used.

## Honest limits (from the data probes on 2026-12-07)

- **Angel One price history:** daily from **2005** (adjusted for bonuses/splits), 1-minute from **~2017**, NIFTY and
  India VIX included. Enough for real backtests of #1, #2, and the price part of #3.
- **News history only starts when our news service started (Dec 2026).** #3's news filter cannot be backtested on
  past years; the backtest uses the standard proxy for "stock in play" (gap ≥ x% and relative volume ≥ y), and
  the real news filter is judged on forward paper trades.
- **No history for expired option contracts** from Angel One. #4 and #5 are researched on **synthetic** option
  prices (Black-76 on the index + India VIX as IV, with a skew haircut) and are judged on **forward paper trading**
  with real prices. Synthetic results are labelled and never promote a strategy.
- **Fundamentals:** Yahoo Finance (free, unofficial, research use) gives ~5 annual periods, ~5 quarters and
  result dates. Used with the lag rule (usable from the result date + 1 day). Fundamental backtests cover ~4 years.
- **"Improve win rate":** the system improves **net expectancy and robustness**, and reports win rate with a 95%
  confidence interval. Raising win rate alone usually hides big losses (knowledge: anti-fake rules), so win rate is a
  tier, not the goal. No strategy can be promised to be profitable; the gates decide, and failures are kept as evidence.

## Phases

**P1 — Move to Angel One (no Upstox)**
1. SmartAPI candle parser drops invalid rows (e.g. the 2 Mar 2024 special session) instead of failing the request.
2. Advisor data: Indian daily bars from Angel One (Yahoo stays only for global cues); intraday bars from Angel One;
   option chain from Angel One (instrument master + quotes with OI + option greeks/IV); `broker_token` means Angel One.
3. Fundamentals fetcher (Yahoo) → snapshot store with release dates; replaces manual-only import.

**P2 — Data store:** Parquet cache: 1D for Nifty 500 + indices + VIX (2005→), 1m for indices + F&O stocks (2017→),
resumable, rate-limited, at night; roll-ups to 5m/15m/1h; daily top-up timer.

**P3 — Backtest engine:** strategy protocol, event-driven bar backtester with real charges/slippage (`sim`), walk-forward
with purge, holdout lock, Monte Carlo, deflated Sharpe, PBO (stats already built), synthetic option pricer, registry.

**P4 — The 5 strategy templates** (≤ 5 tunable parameters each), unit tests per rule, first backtests and reports.

**P5 — Self-improvement + auto paper:** nightly improvement rounds within budget (PLAN.md §G); a version passes the
gates → `paper-testing` → trades automatically in its own paper account ("Auto · Swing", …); auto-pause on
rolling-30-trade expectancy < 0 or drawdown > 1.5× the backtest 95th pct; `approved` only after Gate 6 (≥ 30 paper trades
inside the backtest's 90% band). Multi-leg option baskets in auto paper.

**P6 — "Paper Trading" section in the app:** a Paper Trading button opens its own area with tabs:
Overview (5 strategy cards: status, paper P&L, win rate with CI, expectancy, open trades) · Strategy detail (backtest
report: equity curve, gates, Monte Carlo, regimes, versions and what changed, losing-trade analysis) · Trades & journal
per strategy · Today's picks (with reasons, for manual checking) · Backtests (history, run). Paper Desk and Strategy Lab
move inside it.

Each phase ends with tests + ruff + mypy + frontend checks, NOTES.md, commit and push. P1–P6 is many sessions of work
plus nights of data download; it is done in order and reported after each phase.

## Status (2026-12-07)

| Phase | State |
|---|---|
| P1 Angel One move | done (daily bars, option chain + IV, fees, fundamentals) |
| P2 data store | built; `md bulk` resumable, nightly 20:45 IST; first fill in progress (≈130 stocks + 5 indices daily so far; India VIX and 1-minute bars come with the nightly runs) |
| P3 engine | done: `strategies.engine`, `synth`, `evaluate` (report + walk-forward), holdout lock |
| P4 templates | done: 5 templates, ≤ 5 params each, unit-tested; first full backtests run in the weekly research job once data is complete |
| P5 improve + auto paper | done: live `strategies scan` (eod after the daily top-up, intraday 09:46 IST) → advisor `store.submit` (risk veto, regime, NEWS-CHECK, auto-pause on rolling-30 expectancy < 0); params adopted only from walk-forward with ≥ 30 OOS trades and positive expectancy; one paper account per strategy; option baskets (wings first, squared off on expiry day) |
| P6 UI | done: Paper Trading area (Overview cards, strategy report, Today's picks, Backtests, Paper desk, Strategy lab) |

Open items: (1) first backtest numbers need the full history (nights of download); (2) live intraday
news filter is judged only on forward paper trades (no news history); (3) synthetic option results
never promote a strategy; (4) exchange holidays are ignored in synthetic expiries.
