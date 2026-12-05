# Strategy Library — PLAN (waiting for approval)

Goal: a library of tested strategies for 5 styles (long-term, equity swing, equity intraday, options swing,
options intraday/weekly/monthly). They are tested on 5–10 years of data, improved over repeated rounds, and only the
strategies that stay profitable on unseen data after costs are kept. The approved ones are connected to the Financial Advisor.
**PAPER ONLY. No real orders.**

Data reality: [DATA-AUDIT.md](DATA-AUDIT.md). Engine design to reuse: `backend/docs/paper-trading/ARCHITECTURE.md`
§7 (strategy engine), §8 (backtest engine), §9 (daily loop), §10 (advisor). That design is not built yet; Task 0 builds it.

**Knowledge used:** `17-quant/robustness-testing.md`, `17-quant/strategy-evaluation-metrics.md` (gates §4),
`05-technical-analysis/evidence-and-backtesting.md` (§4 spec, §5 multiple testing, §6 registry),
`05-technical-analysis/strategy-comparison.md`, `05-technical-analysis/risk-management-position-sizing.md`,
`14-derivatives/option-strategy-selection-and-risk.md`, `17-quant/factor-investing-india.md`,
`20-recommendation-playbooks/` (intraday, swing-positional, long-term, options, data-inputs-catalogue),
`23-financial-data/data-engineering.md`, `09-global-traders/growth-momentum-traders.md` (index only).

## A. Conflicts and decisions — please answer (defaults marked; "approve" accepts all defaults)

1. **Stop loss for long-term strategies (conflict).** Your rule says every strategy has a stop loss. The long-term
   playbook (§5) says "a price fall without a thesis change is **not** a sell reason". Long-term stop rules are its
   *optional* [Strategy — test] item.
   **Default:** for long-term, the "stop" is a **defined exit rule**: rank drop, trend exit (monthly close < 20-month SMA),
   or a fundamental thesis break. Sizing is by weight caps. A fixed −25% price-stop variant is tested side by side,
   and the data decides.
2. **When a strategy counts as "approved" (Gate 6).** The knowledge base (Gate 6) requires ≥ 3 months or ≥ 30 paper trades
   in which live results stay inside the backtest's 90% confidence interval. `docs/DECISIONS.md` (2026-12-05) lets the
   advisor use backtest out-of-sample stats until it has 30 paper trades.
   **Default (strict):** `approved` only after Gate 6. A strategy that passes every backtest test becomes
   `paper-testing` and trades on paper automatically. Until then, the advisor shows its signals labelled
   "paper-testing, unproven" and does **not** count them as recommendations. Result: **expect 0 approved strategies
   for the first ~3 months.**
   Alternative: allow `approved` straight after the backtest gates.
3. **Holdout.** You asked for the most recent ~2 years. Gate 3 asks for ≥ 30% of the history out of sample.
   **Resolved:** the 2-year holdout plus the walk-forward test windows cover > 30%.
   If 1m data goes back less than ~6.5 years, the holdout becomes 30% of the available history, with a minimum of 1 year.
4. **Data decisions:** items 2–6 in [DATA-AUDIT §8](DATA-AUDIT.md#8-what-i-need-from-you) (F&O history, F&O bhavcopy,
   fundamentals, survivorship, corporate actions/VIX/TRI).
   Defaults: free route (record from now + synthetic options for research, price-only long-term, build membership from the NSE notices).
5. **Capital and risk for backtests:** the advisor defaults: **₹5,00,000 capital, 0.5% risk per trade, open risk ("heat")
   ≤ 5%, daily stop −2%**. Intraday uses 0.25–0.5%, options per the options playbook §4.
6. **Compute budget per improvement round:** **≤ 6 hours of wall-clock time, 6 worker processes, ≤ 4 GB RAM**, run at night.
   Each run starts only if `sysinfo.sh --level` is not HIGH. (Today it reports BUSY.)
7. **Timeframes:** your list (1m, 3m, 5m, 10m, 30m, 1h, 1D). ARCHITECTURE §7 lists 1m|5m|15m|1h|1d.
   **Default:** support your list; keep 15m because the existing scanners use it.

Other notes (no decision needed):
- The existing advisor setup **S1 (pullback) is negative out of sample** (NOTES). It is re-tested here as a candidate, with no favour.
- Commodities (MCX) and currency are **out of scope**. You didn't ask for them, and currency has no history (CDS).
- **Naked short options are never promoted.** This matches the advisor's defined-risk-only default and the "fake high win rate" rule.

## B. Strategy categories and starting ideas

Verdicts come from `strategy-comparison.md`. They are only starting beliefs: **every idea is re-tested on Indian data
after costs.** Each idea is one *template* with ≤ 5 tunable parameters. Variants = template × parameter sets.

### B1. Long-term investing (`long-term/`) — 1D/weekly/monthly, rebalanced monthly
| ID | Idea | Data | Knowledge / evidence |
|---|---|---|---|
| LT1 | Momentum rotation: top 15–30 by 12-1-month or volatility-adjusted 6/12-month return; buy if in the top 10%, sell if it drops below the top 30% | Price | factor-investing §1/§5, P2 — **Strong** |
| LT2 | Trend-timed index: hold Nifty 50/500 when month-end close > 10-month SMA, else cash (Faber) | Price | strategy-comparison #3 — **Moderate** (cuts drawdowns) |
| LT3 | Low-volatility portfolio (lowest 1-year volatility, quarterly) | Price | factor-investing §1 |
| LT4 | Weinstein Stage-2 positional (weekly close > rising 30-week SMA after a base) | Price | swing-positional P1 |
| LT5 | Quality + value composite (ROCE/ROE, CFO/PAT, low debt + earnings yield, EV/EBITDA) | **Fundamentals** | factor-investing, long-term playbook §1 |
| LT6 | CAN SLIM / Minervini SEPA: price-only "trend template" variant now, full C/A/N/S/L/I/M version when fundamentals exist | Price (+ fundamentals) | growth-momentum-traders — **Moderate–strong** |
| LT7 | Fundamental screen + technical trigger (P3) | **Fundamentals** | swing-positional P3 |

### B2. Equity swing (`equity-swing/`) — 1D, with 1h/30m for entry timing; holds 2–40 days
| ID | Idea | Knowledge / evidence |
|---|---|---|
| SW1 | Trend pullback to EMA20/50 (existing S1) | playbook S1 — negative OOS so far |
| SW2 | Base / 52-week-high breakout with volume ≥ 1.5× (existing S2) | #4 — **Moderate–strong** with a regime filter |
| SW3 | VCP (volatility contraction) breakout | playbook S3 |
| SW4 | PEAD: buy after a strong results reaction (gap + volume) and hold 20–60 days (needs result dates) | #5 — **Moderate** |
| SW5 | Failed breakdown / reclaim of a key level (bear trap) | playbook S5 |
| SW6 | RSI(2) < 10 above SMA200, exit when close > SMA5 — index and Nifty 50 large caps | #6 — **high-win-rate candidate**, cost-sensitive |
| SW7 | Bollinger mean reversion in range regimes (ADX < 20), exit at the middle band | #9 — weak–moderate |
| SW8 | Donchian 20/55 trend-following on index and stock futures (volatility sizing) | #1 — **Strong** (diversified) |
| SW9 | SMC: liquidity sweep + order block / FVG retest. Event study first (do the zones beat random levels?), strategy only if it passes | #15 — **Unproven** |

### B3. Equity intraday (`equity-intraday/`) — 1m/3m/5m/10m/30m; flat by 15:15, no entries after 14:45
| ID | Idea | Knowledge / evidence |
|---|---|---|
| ID1 | Opening-range breakout (5/15/30-min range) on "stocks in play" (relative volume ≥ 1.5–2×) | #7 — promising, very cost-sensitive |
| ID2 | VWAP pullback in a trend day | #8 — unproven |
| ID3 | Previous-day high/low breakout, and the failed-break reversal | intraday I3 |
| ID4 | Gap-and-go vs gap-fill (gap bucket, with/without volume) | intraday I4 |
| ID5 | Market-profile value area (80% rule, open outside value) | intraday I5 |
| ID6 | Volatility breakout (open ± k × previous range) on index and stocks | #16 — unproven |
| ID7 | Intraday mean reversion to VWAP bands in range days | high-win-rate candidate |
| ID8 | SMC intraday: sweep of PDH/PDL or the opening range, then an FVG entry | #15 — unproven |

### B4. Options swing (`options-swing/`) — defined risk only, 15–45 DTE
| ID | Idea | Knowledge |
|---|---|---|
| OS1 | Debit spreads (bull call / bear put) triggered by the best equity-swing signals (SW-series) | options playbook §2 |
| OS2 | Long call/put Δ 0.5–0.6 on swing signals when IV percentile < 50 | §2 |
| OS3 | Monthly credit spreads with the trend (bull put / bear call), Δ 0.15–0.30, take profit at 50%, exit at 21 DTE | strategy-selection §2/§3 — the 50% rule is unverified for India |
| OS4 | Monthly iron condor beyond 1σ and the OI range, IV percentile ≥ 60, ADX < 20 | high-win-rate candidate |
| OS5 | Results-event straddle (implied move < 0.8× historical) vs event iron fly (> 1.3×) | options playbook §2 |
| OS6 | Index put-spread hedge, tested as an overlay on LT1/LT2 (cost vs drawdown cut) | §2 |

### B5. Options intraday / weekly / monthly (`options-intraday/`) — Nifty & Sensex weeklies, monthlies
| ID | Idea | Knowledge |
|---|---|---|
| OW1 | Weekly iron condor / iron fly, 2–5 DTE, small size, exit the day before expiry | strategy-selection §2; small size by rule |
| OW2 | Intraday ATM/ITM option buying on index ORB / VWAP signals (≤ 0.25% risk; no OTM buying on expiry day) | options playbook §2 (last row) |
| OW3 | Intraday short-premium **with hedges** (iron fly) on range days. No new trades in the last hour of expiry; exit by 15:15 | strategy-selection §6 |
| OW4 | Calendar spread in low IV (front weekly vs monthly) | strategy-selection §1 |

Rejected up front (never promoted): naked short straddles/strangles (unlimited tail loss), standalone candlestick patterns,
RSI 70/30, MACD crossovers, Fibonacci/Elliott (verdict "weak/unproven"). They may appear only as **baselines** in reports.

## C. Stock universe per category (point-in-time, survivorship-aware)

| Category | Universe | Filters (as of each date) |
|---|---|---|
| Long-term | Nifty 500 members **on each rebalance date**, incl. stocks later removed or delisted; LT2 on Nifty 50/500 index | mcap ≥ ₹2,000 cr, ADV ≥ ₹2 cr, exclude ASM/GSM stage ≥ 2 when data exists |
| Equity swing | Nifty 500 point-in-time; SW6 on the Nifty 50 index + members; SW8 on index + F&O stocks; shorts only on F&O stocks | ADV ≥ ₹10 cr, price ≥ ₹50 |
| Equity intraday | F&O stocks point-in-time + Nifty/Bank Nifty index (spot standing in for futures) | ADV(20d) ≥ ₹50 cr, price ≥ ₹100, spread filter when depth data exists |
| Options swing | Nifty, Bank Nifty (monthly), Sensex; top ~30 stock options by option volume (point-in-time) | Liquidity filter: spread ≤ 2% (index) / 5% (stock) of mid, OI ≥ 50 lots |
| Options intraday | Nifty and Sensex weeklies; Bank Nifty weeklies only **before Nov 2024** (a structural break, tested as its own regime) | ATM ± 10 strikes |

Survivorship: until the point-in-time membership is loaded (DATA-AUDIT §4), every equity result is labelled
**"survivorship-biased (today's members)"**, and such a result **cannot pass Gate 1**. It can be `candidate` at most.

## D. Test design

**Time windows** (planned for 10 years of data; scaled if the history is shorter):
```
history H = earliest available → 2026-12-04
LOCKED HOLDOUT = 2024-12-01 → end   (≈2 years; per DATA-AUDIT, ≥30% of H if H < 6.5 years, minimum 1 year)
research period = start → 2024-11-30 (all tuning, walk-forward and improvement rounds happen here only)
forward period  = every new day after 2026-12-04, from the daily job (a second, growing unseen sample)
```
- **Walk-forward (rolling, in the research period):**
  - daily/long-term: train on 3 years, test the next 1 year, then step 1 year
  - swing: train on 3 years, test the next 6 months
  - intraday and weekly options: train on 1 year, test the next 3 months
  - Parameters are picked on each training window from a small grid, at the **centre of the plateau**, not the peak.
  - Only the **joined-up test-window equity curve** is reported as "out-of-sample". Walk-forward efficiency (WFE) is also reported.
- **Overlapping holds** (swing/long-term): purge plus a gap equal to the max holding period between the training and test windows.
- **Regimes** (computed from data, not hand-picked):
  - trend: Nifty vs its 200-DMA plus the sign of its 6-month return → bull / bear / sideways
  - volatility: India VIX percentile < 30 / 30–80 / > 80
  - size: large / mid / small
  - named episodes: 2016 demonetisation, 2018 mid-cap fall, **Feb–Apr 2020 crash**, 2020–21 rebound, 2022 rate hikes, 4 Jun 2024 election day
  - structural breaks: T+1 (2023), F&O rule changes (Nov 2024, 2025), STT changes (Oct 2024, Apr 2026), closing auction (Aug 2026)
- **Monte Carlo** (on test-window trades):
  - 10,000 reshuffles of trade order
  - block bootstrap of daily returns
  - random 20% of trades skipped
  - Output: drawdown, CAGR and Sharpe at the 5th/50th/95th percentiles, and P(ruin) defined as −30% from the start.
- **Parameter sensitivity:** ±20–50% around the chosen parameters, 5–9 points per parameter. Robust if ≥ 70% of the
  neighbouring settings keep ≥ 50% of the best expectancy with the same sign. A heat-map goes in the report.
- **Stress and placebo tests:**
  - entry delayed by 1 bar
  - slippage × 2
  - ±0.1–0.2 ATR price noise (100 runs)
  - top 5% of trades removed
  - same rules on other symbols without re-tuning
  - **random-entry benchmark** (1,000 runs, same exposure): the strategy must beat ≥ 95% of the runs
- **Execution model (same as paper trading):** `sim.fills` bar mode, `sim.charges` (dated), `sim.margin` and `sim.settlement`.
  - Signal on the close of bar t → order at the open of bar t+1.
  - No fill at a circuit limit in the trade direction. Order size ≤ 5% of the bar's volume.
  - Slippage = max(5 bps, k × spread), or a volume-based estimate.
  - Options: the bid/ask haircut comes from the liquidity filter.
  - A **parity test** proves identical fills, charges and P&L in backtest and paper replay.
- **Costs and taxes:** all charges (brokerage, STT, exchange, SEBI, stamp, GST, DP) are taken off every trade.
  Reports also show an **after-income-tax** line: STCG/LTCG for delivery, business income at an assumed 30% slab for
  intraday/F&O, marked [Changes often]. If the old charge rates are missing (DATA-AUDIT §7), today's rates are used
  for old trades and the report says so.

## E. Overfitting controls

- **Variant ledger:** every variant ever tried is counted, including fast-screen (Stage A) variants and earlier rounds,
  per idea and per category. That count `N` feeds the deflated Sharpe.
- **Deflated Sharpe ratio ≥ 0.95** (given N). **PBO < 0.3** (CSCV, 16 blocks). Benjamini–Hochberg FDR q = 0.10 across the ideas in a category.
- **Complexity budget:** ≤ 5 tunable parameters per template. Trades ≥ 10× the parameter count (30× preferred).
  Filters come from a fixed menu (regime, volume, time of day, VIX, event), each counted as a parameter.
- **No look-ahead, enforced in code:**
  - only closed bars go in
  - features come from a point-in-time store (`available_at ≤ decision_time`)
  - fundamentals are used from the filing date + 1 day, or the statutory-deadline lag rule
  - the universe is taken as of each date
  - a **look-ahead injection test**: changing future bars must not change today's signals
- **Holdout lock, enforced in code:** the data loader refuses dates ≥ the holdout start unless it is run in
  `final-validation` mode. Every holdout run is written to the ledger.
  - Each strategy family is tested on the holdout **once**.
  - A family changed after seeing holdout results is labelled `holdout-contaminated` and can only advance on forward paper data.
- **Honest scope of the improvement loop:** studying the losing trades in the walk-forward test windows makes those windows
  partly in-sample. That is why the holdout and the forward period are the deciding tests.

## F. Pass criteria (all net of charges and slippage; the stitched walk-forward results AND the holdout must pass)

| Criterion | Long-term | Equity swing | Equity intraday | Options (both) |
|---|---|---|---|---|
| Expectancy (net) | Beats Nifty 500 TRI CAGR, **or** same CAGR with max DD ≤ 0.7× the benchmark's | ≥ 0.1R in-sample; out-of-sample ≥ 50% of in-sample and > 0 | Same, and ≥ 0.1R on ≥ 300 trades (intraday playbook §6) | ≥ 0.1R; out-of-sample ≥ 50% of in-sample |
| Profit factor | ≥ 1.3 | ≥ 1.3 in-sample, ≥ 1.2 out-of-sample/holdout | same | same |
| Max drawdown (stitched out-of-sample, default risk) | ≤ 25% | ≤ 15% | ≤ 10% | ≤ 15% |
| Monte Carlo 95th-pct drawdown | ≤ 35% | ≤ 22% | ≤ 15% | ≤ 22% |
| P(ruin, −30%) | < 1% | < 1% | < 1% | < 1% |
| Sharpe / Sortino (net, annual) | ≥ 0.7 / ≥ 1.0 | ≥ 0.7 / ≥ 1.0 | ≥ 1.0 / ≥ 1.3 | ≥ 0.7 / ≥ 1.0 |
| Min trades (out-of-sample, all test windows) | ≥ 60 monthly rebalances and ≥ 100 positions | ≥ 100 | ≥ 300 | ≥ 100 (monthly structures with fewer are capped at `candidate`) |
| Stability | WFE ≥ 0.5; profitable in ≥ 60% of test windows; parameter plateau; deflated Sharpe ≥ 0.95; PBO < 0.3; beats random entry; profitable in ≥ 2 of 3 trend regimes **or** regime-gated (with the gate tested out of sample) | ← same | ← same | ← same, plus a stress test: a 2σ daily move costs ≤ 2% of capital |
| Defined rules | Exit rule + weight caps (decision A1) | stop + target/trail + time stop + risk-% sizing | same + flat by 15:15 | max loss defined at entry; lots from max loss |

**Win rate** is reported with a Wilson 95% confidence interval for every strategy. The **80–90% target is tracked as a
"high-win-rate" tier, not a pass gate** (your assumption). Anti-fake checks apply to every strategy and are hard gates:
- worst single trade ≥ −3R
- average of the worst 5% of trades (CVaR 5%) ≥ −2R
- still profitable with slippage × 2 and with the top 5% of trades removed
- no undefined-risk positions

Expected honestly (from the knowledge base): trend and breakout strategies win **30–45%** of trades. High win rates
(65–85%) usually come only from mean reversion (SW6, SW7, ID7) and credit structures (OS3, OS4, OW1, OW3). Those have
small wins against bigger losses, and many fail the anti-fake checks. I will report the real numbers.

## G. Improvement loop

```
for round r = 1..5 (per idea, research period only):
  1 generate  : parameter sets (Sobol sampling within the template ranges) + ≤ 3 structural changes from the last
                round's losing-trade analysis (from the fixed filter/exit menu); write each one as a hypothesis in versions.md
  2 screen    : Stage A, a fast vectorised screen with a cost haircut, ≤ 2,000 variants per idea → keep the top 5%
  3 backtest  : Stage B, the full event-driven engine on `sim` with walk-forward, ≤ 100 variants per idea
  4 validate  : the gates in §F (except the holdout) + plateau + deflated Sharpe/PBO with the updated N
  5 analyse   : losing trades grouped by regime, time of day, gap, event closeness, MAE/MFE, holding time, sector
  6 adjust    : pick the changes for the next round
stop the idea when: improvement in median test-window expectancy < 0.02R for 2 rounds, or 5 rounds are done,
  or test-window expectancy < 0 with ≥ 100 trades after round 2 → rejected (the reason is recorded)
final: the best version of each surviving idea → holdout once → Monte Carlo → status
```
Budget per round: decision A6 (6 h, 6 workers, ≤ 4 GB). With ~35 ideas that is about 70k Stage A and about 3.5k Stage B
variants per round. Any number shown or used for a status change comes **only from Stage B**.

## H. Folder layout, registry and how the Financial Advisor uses it

```
stock-market/
  src/retcom_market/strategy/        # Strategy protocol, Intent, sizing, option selector, templates/<category>/*.py
  src/retcom_market/backtest/        # event-driven engine on sim, Stage A screen, metrics, validation, Monte Carlo, DSR, PBO
  src/retcom_market/research/        # variants, rounds, ledger, registry I/O, report writer, CLI `python -m retcom_market.research`
  strategies/
    DATA-AUDIT.md  PLAN.md  REGISTRY.md (generated leaderboard)  registry.json (machine-readable, schema-validated)
    <category>/<strategy_id>/
      spec.md          # entry, exit, stop, target, sizing, timeframe, filters, regime, data needed, knowledge sources
      params.toml      # chosen parameters + search ranges (Pydantic, extra="forbid")
      versions.md      # version history: hash, date, change made + why, before/after metrics
      reports/<version>/report.md  metrics.json  equity.csv  equity.svg  regimes.csv  heatmap.svg  montecarlo.csv
      losing-trades.md
  data/research/  # trade lists and run ledgers (Parquet, git-ignored)
```
- **Statuses:** `candidate` → `paper-testing` (passes all backtest gates incl. the holdout) → `approved` (Gate 6; decision A2)
  → `retired`. Plus `rejected` and `blocked: data`, both kept with the reason, because failures are evidence too.
- **Registry row:** strategy_id, version (hash), category, status, timeframe, universe, data flags (survivorship-biased,
  synthetic-options), N variants tried, out-of-sample trades, win rate (Wilson CI), expectancy R (CI), PF, CAGR,
  max DD, Monte Carlo 95% DD, Sharpe, Sortino, deflated Sharpe, PBO, holdout result, status date, reason.
- **Advisor integration (Task 8):**
  - `technical-scan` and the scanners run **`approved` templates from `registry.json`** instead of the hard-coded S1/S2.
  - `options-chain-analysis` proposes only structures from `approved` options strategies.
  - `risk-sizing` uses the strategy's sizing rule, **and the risk veto still has the final word**.
  - `paper-testing` versions are sent to the paper engine as deployments: one paper account per strategy, ARCHITECTURE §9/§10.
    This needs the Phase 6 deployment piece, which Task 8 builds in a minimal form.
  - Auto-pause and retire: when the rolling 30-trade expectancy falls below 0, or drawdown exceeds 1.5× the backtest's 95th percentile.
  - The **daily job** is added to the existing post-market systemd timers (`deploy/`):
    - 16:30 data top-up
    - 18:00 Stage A/B on the new days (the forward period) + one improvement round on a few ideas, within budget
    - 21:00 gates and status changes, logged with before/after metrics
    - 21:30 summary into the EOD report
  - Nothing changes silently. Rollback uses the same change log as the advisor.

## I. Tasks (each ends with tests + ruff + mypy strict; NOTES.md updated)

0. **Prerequisites** (needed before anything else):
   - 0.1 Build the backtest engine (paper-trading Phase 5): Strategy protocol + Intent + sizing; event-driven backtester on
     `sim` + Parquet; batch runner (process pool, RAM cap, resumable); metrics; walk-forward / holdout lock / regimes /
     Monte Carlo / deflated Sharpe / PBO; Stage A screen. **Tests:** parity, look-ahead injection, metric formulas against
     hand-worked examples, batch resume, holdout lock.
   - 0.2 Data layer additions: 1m → 3m/5m/10m/15m/30m/1h roll-ups + checks against SmartAPI; quality checks (DATA-AUDIT §9);
     point-in-time stores for index membership, corporate actions (adjustment factors), fundamentals, VIX, result dates;
     dated historical charges/lot sizes in the rules files.
   - 0.3 **(needs your `.env`)** Live probes from DATA-AUDIT §2 → update DATA-AUDIT.md → **short check-in with you** if the
     history depth changes the plan.
3. Download and cache data: indices + F&O stocks 1m first, then the Nifty 500 1D, then the rest of the 1m data.
   Resumable, rate-limited, at night. Start the F&O recorder so real option data begins to build up.
4. Write the strategy spec + template code per category (B1–B5), with unit tests for each signal and exit rule.
5. Improvement rounds (§G) per category, in this order: swing → long-term → intraday → options swing → options intraday.
6. Final validation: holdout once, Monte Carlo, regimes, stress tests. Statuses set.
7. Write the reports, `registry.json` and `REGISTRY.md`.
8. Advisor integration + deployments for `paper-testing` versions + daily job (§H).
9. NOTES.md (done/next), knowledge README (add "own Indian backtest results" as a new knowledge file; this closes a listed gap), this PLAN.

**Rough size:** Task 0 ≈ 8–12 sessions (the biggest part). Download ≈ 1–2 days of wall time (14–35 h of rate-limited calls).
Tasks 4–7 ≈ 8–12 sessions plus several nights of compute. Task 8 ≈ 3–4 sessions.
Options strategies can reach `approved` only after real recorded prices or forward paper data have built up (DATA-AUDIT §3).
