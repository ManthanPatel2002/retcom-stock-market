# ARCHITECTURE — "Financial Advisor" agent system (DRAFT, awaiting approval)

Status: design only, nothing built yet. The plan and decisions are in [PLAN.md](PLAN.md).
This file covers the advisor system. `docs/ARCHITECTURE.md` still covers the package layout.

**Knowledge used:** `20-recommendation-playbooks/` (framework, data-inputs catalogue, intraday, swing,
long-term, options, commodities), `17-quant/strategy-evaluation-metrics.md` + `robustness-testing.md`,
`05-technical-analysis/risk-management-position-sizing.md`, `16-risk-and-portfolio/` (drawdown control,
trade management), `14-derivatives/oi-and-option-chain-analysis.md`, `02-official-sources/fo-rules.md`,
`01-history-and-basics/taxes-and-costs.md`, `news/NEWS-CHECK-WORKFLOW.md`, `23-financial-data/data-engineering.md`,
`brokers/revenue-models.md` + `market-data-and-charts.md`, `24-algo-trading/execution-and-backtest-infrastructure.md`.

---

## 1. Core principle: LLM reasons, Python computes

| Layer | What it does | Why |
|---|---|---|
| **Python (`retcom_market.advisor`)** | Fetch and validate data, compute indicators, levels, sizing, costs, P&L, metrics; enforce hard risk rules; store everything | Deterministic, tested, auditable. Money is `Decimal`. |
| **Claude Code agents** | Read Python outputs and the knowledge base, judge context, resolve conflicts, write reasons | Judgment and synthesis, not arithmetic |

Hard rules that follow from this:
1. **Every number in a recommendation comes from a Python tool output.** That covers prices, levels, quantities, risk ₹, and R:R. Each output carries a `snapshot_id` and an `as_of` time. An agent may not type a price that no tool produced.
2. **The only way to create a recommendation is `advisor rec submit`.** It runs Pydantic validation and then the risk engine. If either fails, the recommendation is rejected and stored with a reason code. A risk veto cannot be bypassed.
3. **No order code exists.** There is no broker order endpoint in the codebase, and the broker API keys are read-only/data scope where the broker allows it. A `PreToolUse` hook also blocks any Bash or WebFetch call that matches order URLs or SDK order methods (defence in depth).
4. **Stale or missing data lowers confidence or skips the idea.** Every input has a freshness limit (§6). When an input is stale, the reason code is recorded.

## 2. Claude Code features used (checked 5 Dec 2026, Claude Code 2.1.337)

| Feature | How we use it | Limit or note |
|---|---|---|
| Subagents `.claude/agents/*.md` | 9 specialists, each with its own tools, model, and preloaded skills | Nesting is allowed (default depth 3). We **don't nest**: only the orchestrator spawns. Specialists run in parallel. |
| Main-session agent | The orchestrator runs as the session agent: `claude --agent financial-advisor` | Gives the persona plus the right to spawn subagents |
| Skills `.claude/skills/<name>/SKILL.md` | Reusable procedures, preloaded into agents via `skills:` | `.claude/commands/` is merged into skills |
| Slash commands | `/advisor-premarket`, `/advisor-intraday`, `/advisor-eod`, `/advisor-weekly`, `/advisor-review`, `/advisor-status` as skills with `disable-model-invocation: true` | They run only when typed or scheduled |
| Hooks | `PreToolUse`: block order calls and writes to `knowledge/` from advisor runs. `SubagentStop`: check that the report JSON has `knowledge_used` and `snapshot_ids`. | Exit 2 blocks the call. |
| Headless `claude -p` | Scheduled runs: `claude -p --agent financial-advisor "/advisor-eod" --permission-mode dontAsk --allowedTools … --max-budget-usd N --output-format json` | No `--max-turns` flag in 2.1.337. We use a budget cap plus a timeout. |
| Scheduling | **systemd user timers** call the headless command (§7) | `/loop` and `CronCreate` are session-scoped and expire after 30 days. Cloud `/schedule` has no access to the local DB and a 1 h minimum. Desktop tasks need the app open. |

## 3. Agents

```
                       ┌──────────────── financial-advisor (orchestrator, main session) ───────────────┐
                       │ persona: 50-year market veteran · runs flow · merges · resolves · writes recs │
                       └───────┬───────────────────────────────────────────────────────────┬──────────┘
        parallel fan-out (one level only)                                                   │ sequential gates
 ┌──────────┬───────────┬──────────┬──────────┬───────────┬────────────┬──────────┐        ▼
 global-    commodity-  news-      money-     technical-  fundamental- options-          risk-manager (veto)
 markets    fx          events     flows      analyst     analyst      analyst                │
 └──────────┴───────────┴──────────┴──────────┴───────────┴────────────┴──────────┘           ▼
            each: runs Python CLI → reads knowledge → returns AgentReport JSON          advisor rec submit
                                                                                              │
                         performance-reviewer (EOD / weekly / monthly) ◄── outcomes ◄── paper tracker
```

| Agent | One job | Skills | Python tools (CLI, JSON out) | Model* |
|---|---|---|---|---|
| **financial-advisor** | Runs the flow, builds the regime view, merges reports, resolves conflicts (§4), writes recommendations | recommendation-report, regime-check, news-check | `advisor run`, `advisor rec submit/list` | opus |
| global-markets | US/Europe/Asia close, US futures, GIFT Nifty, global risk tone → India open bias | global-cues | `advisor data global` | sonnet |
| commodity-fx | Crude, gold/silver, base metals, USD/INR, DXY, US 10Y / India 10Y → sector effects | commodity-fx-check | `advisor data macro` | sonnet |
| news-events | Overnight and live high-impact news, today's and this week's calendar, corporate announcements, RBI/government | news-check | **existing** `retcom_market.news` query/CLI | sonnet |
| money-flows | FII/DII cash, participant-wise OI, bulk/block deals, insider (PIT) and promoter disclosures | flow-analysis | `advisor data flows` | sonnet |
| technical-analyst | Universe filters, regime inputs, setups per playbook, entry/stop/targets | technical-scan | `advisor scan --style …` | sonnet |
| fundamental-analyst | Scorecard for swing/long-term candidates; red flags | fundamental-scorecard | `advisor fundamentals` | sonnet |
| options-analyst | Chain, OI build-up, PCR, IV rank, max pain, liquidity filter, defined-risk weekly setups | options-chain-analysis | `advisor data options` | sonnet |
| **risk-manager** | Position size, stop check, per-trade/day/heat/sector limits, drawdown state, event filter. **Veto power.** | risk-sizing | `advisor risk check` (hard rules in code) | sonnet |
| performance-reviewer | Outcomes, metrics per strategy and per agent, improvement proposals, backtest/paper requests | daily-review | `advisor perf …`, `advisor backtest …` | opus |

\*Model is a cost choice, not a rule (see PLAN decisions). Specialists get only `Bash(python -m retcom_market.advisor *)`,
`Read`, `Grep`, and `Glob`. They don't get `Write` or `Edit`, and they can't change the knowledge base or code.

**AgentReport (every specialist returns this JSON, validated by `advisor report validate`):**
`agent, run_id, as_of, data_freshness{input: age, ok}, views[{instrument, bias: bull|bear|neutral, strength 0–1,
horizon, evidence[], snapshot_ids[]}], risks[], knowledge_used[file#section], missing_data[], notes`.
Per-agent `views` are stored and scored later (§9). That is how "accuracy per sub-agent" is measured.

## 4. Orchestrator logic (per run)
1. **News check first** (NEWS-CHECK-WORKFLOW steps 0–5): high-impact events in the window decide "event mode" (size × 0.5 or no new trades).
2. **Regime** (framework §2): trend, volatility (India VIX percentile), breadth, macro. This decides which styles are allowed.
3. **Fan out** to the specialists the run needs, in parallel (pre-market: global, commodity-fx, news, flows. Scans: technical, options, fundamental for swing/long-term).
4. **Candidates** come only from `advisor scan` (playbook rules). Agents cannot invent setups. Each candidate gets a **confluence table** of views from all agents.
5. **Conflict rules** (written into the agent prompt, [Strategy]):
   - The risk-manager veto and a high-impact event block always win.
   - Technical setup against the regime → drop (framework table).
   - Flows or news against the trade direction with strength ≥ 0.6 → drop, or downgrade confidence by one band.
   - Fundamentals matter for long-term (red flag = drop) and less for intraday (ignored unless there is a red flag such as fraud or a pledge spike).
   - Agents disagree with no rule to settle it → no trade. "No recommendation today" is a valid output.
6. **Confidence** = framework §4 formula (evidence 40, regime fit 25, confluence 20, liquidity 15) × the learned agent weights (§9). Low (< 50) is not published.
7. `advisor rec submit` → the risk engine → stored → report written.

## 5. Recommendation record
This extends framework §3. It is a Pydantic model with `extra="forbid"`, money in `Decimal` INR, and times in UTC (shown in IST).

| Field | Notes |
|---|---|
| id, created_at (UTC), run_id, strategy_id + version | |
| instrument | exchange, symbol, segment, expiry/strike/type, lot size (from dated rules) |
| side | buy / sell (+ structure legs for spreads) |
| entry | type, price, valid_until |
| stop_loss | **required**, type hard/closing-basis. Must be on the correct side and 0.5–3×ATR from entry. |
| targets | list (price, % qty) or trail rule |
| timeframe | intraday / swing (default 15–20 days, adjustable by setup) / long_term / weekly_expiry |
| quantity, risk_inr, risk_pct | from the risk engine, never from the LLM |
| reward_risk | ≥ minimum per style (intraday 1.5, swing 2, positional 2.5) |
| costs_inr | round-trip statutory charges + brokerage + slippage estimate |
| confidence | band + score, plus "not a probability" text |
| reasons | technical / fundamental / news / flows (≤ 3 bullets each, plain English) |
| knowledge_used | file#section list, mandatory |
| invalidation | text + machine rule (e.g. `CLOSE_BELOW(1420)`) |
| data_snapshots | snapshot_ids + as_of per input; stale inputs listed |
| events_in_window, regime | snapshots |
| status | proposed → open → partial → closed / stopped / expired / invalidated / vetoed |

## 6. Data sources (legal access only)

Rule: official site, API, or broker API within its terms and rate limits. If a site blocks automated clients (403 or timeout), **we don't evade it**. We use the fallback instead: a broker API, or **manual import** (you download the file in a browser and drop it into `data/raw/inbox/`, and the advisor validates and loads it).
"Probe" means we test access politely in step 3 before we depend on the source.

| Need | Primary (legal) | Fallback | Key / paid? | Freshness limit |
|---|---|---|---|---|
| Live prices, intraday bars | **Broker API** (Upstox / Angel SmartAPI / Kite Connect data plan) | yfinance (unofficial, ~15 min delay → **intraday recs disabled**) | Upstox and SmartAPI free with key **[verify]**. Kite live data ₹500/month (personal tier has no data) | 1 min (intraday) |
| Option chain (OI, IV, bid/ask) | Broker API option chain + Greeks | NSE F&O bhavcopy (EOD only) | Broker key | 3 min intraday / EOD |
| EOD OHLCV, delivery, F&O bhavcopy | NSE/BSE archive files (probe `nsearchives`) | Broker historical API / manual import | Free | Same evening |
| FII/DII cash (provisional) | NSE report (probe) | NSDL FPI daily (FPI only) / manual import | Free | Same evening |
| Participant-wise OI | NSE archive CSV (probe) | Manual import | Free | Same evening |
| Bulk / block deals | NSE/BSE archive files (probe) | Manual import | Free | Same evening |
| Insider (PIT), SAST, pledges, announcements | NSE/BSE filings. **NSE/BSE announcement feeds were blocked in the news-sync probe** | Manual import; company news via the existing news RSS (ET/Mint/BusinessLine) | Free | Event |
| Fundamentals | Exchange XBRL results (probe) | Manual CSV import of quarterly data / paid vendor later | Free (manual) or paid | Quarterly |
| News, RBI, SEBI, Fed, macro calendar | **Existing news sync** (20 RSS/ICS/API sources) | — | BLS key optional | 2–15 min |
| Global indices, US futures, commodities, DXY | yfinance (unofficial, delayed; personal research only) | Broker API (MCX), FRED API | FRED free key | Previous close / 15 min |
| US 10Y, broad dollar index | FRED API | — | Free key | Daily |
| USD/INR | RBI reference rate (probe) / broker currency feed | yfinance | Free | Daily / live |
| India 10Y G-sec, repo, liquidity | RBI DBIE / press releases (news sync) | — | Free | Daily |
| GIFT Nifty | NSE IX site (probe) / broker if offered | Manual note in pre-market | **[Uncertain]** no confirmed free API | 15 min |
| India VIX, ban list, ASM/GSM, price bands | NSE (probe) / broker API | Manual import | Free | Before open |
| Statutory charges, lot sizes, expiry days | `knowledge/01…/taxes-and-costs.md` + `fo-rules.md` → **dated rules table** (`rules-data-spec.md`) | — | — | [Changes often]: re-check monthly |

Licensing **[Fact, data-engineering.md]**: broker data is for the account holder's own use. That fits personal use. Showing it to other users needs a licence. Every stored row keeps `source`, `as_of`, and `available_at` (point-in-time rules).

## 7. Daily schedule (IST, trading days only, from the NSE holiday list in the rules table)

| Time | Job | Kind |
|---|---|---|
| Always (08:00–17:00 fast, overnight slow) | News sync (existing service) | Python service |
| 07:45 | `advisor data refresh --premarket` (global close, commodities, FX, yields, calendar) | Python timer |
| 08:15 | **/advisor-premarket**: news check, global cues, commodity-FX, flows (from last EOD), regime, event mode, day plan + watchlist, swing entries still valid | `claude -p` timer |
| 09:15–15:30 | **Watcher** (Python, every 60 s): paper-trade stop/target/invalidation hits, price feed health. Every 2 min: new **high-impact** news that matches open positions or the watchlist → alert + triggers an event run | Python service |
| 09:35, then every 30 min to 14:35 | **/advisor-intraday**: intraday scan (playbook windows), option setups, news-triggered review. No new intraday entries after 14:45. | `claude -p` timer |
| On high-impact news (max 4/day, 15 min cool-down) | `/advisor-intraday --event <news_id>`: re-check affected positions and ideas | Watcher → `claude -p` |
| 15:15 | Paper tracker: close all intraday positions | Python |
| 19:30 | `advisor data refresh --eod` (bhavcopy, FII/DII, participant OI, deals), then **/advisor-eod**: outcomes, swing/long-term scans and updates, next-day watchlist, daily review | Python + `claude -p` |
| Day before weekly expiry, 20:00 (NSE Nifty: Mon for Tue expiry [Changes often]) | **/advisor-weekly --expiry**: weekly-expiry options plan (defined-risk only) | `claude -p` |
| Sat 10:00 | **/advisor-weekly**: weekly report, per-strategy and per-agent metrics | `claude -p` |
| 1st Sat of month 11:00 | **/advisor-review**: improvement proposals → backtest/paper checks (§9) | `claude -p` |

"Every second" (from your brief) is replaced by 60 s price checks and 2 min news polling. LLM scans run every 30 min to control cost. The watcher is deterministic and cheap, so it runs all the time.
Alerts go to `reports/YYYY-MM-DD/*.md` and to a desktop notification (`notify-send`). Telegram is optional later (needs a bot token).

## 8. Storage (PostgreSQL, schema `advisor`, SQLAlchemy 2 ORM, migration `0002` in the existing stock-market Alembic env)
`runs` (type, started/finished, cost_usd, status) · `data_snapshots` (source, as_of, available_at, payload jsonb,
checksum) · `agent_reports` (run, agent, report jsonb) · `agent_views` (instrument, bias, strength, horizon, scored_at,
outcome) · `recommendations` (§5) · `rec_events` (state transitions with price + time) · `paper_trades` (simulated
fills, qty, charges breakdown, gross/net P&L, R, MAE/MFE) · `vetoes` (rec candidate, rule, values) · `strategy_versions`
(id, params toml, status active/paused/retired, metrics) · `agent_weights` (version, weights, metrics) · `changes`
(before/after version + metrics + evidence + rollback_of). Reports: `stock-market/reports/` (git-ignored).

## 9. Paper trading and self-improvement
**Paper fills** (real prices, conservative):
- Entry fills when the price trades through the entry (limit/stop) within `valid_until`.
- A stop that gaps fills at the open (worse price).
- If the stop and the target are both touched in the same bar, the stop counts first.
- Slippage: + impact-cost estimate from `liquidity-spread-slippage.md`.
- **Charges** come from the dated rules table (STT, stamp, exchange, SEBI, GST, DP, broker). Tax (STCG/LTCG, business income for F&O/intraday) is reported separately as an estimate.

**Metrics** (strategy-evaluation-metrics.md): win rate, expectancy (R and ₹ net), profit factor, max drawdown,
average R, hit rate per confidence band (calibration), per strategy, per style, and **per agent**. Agent scores use
directional accuracy and Brier score of `views` at their horizon.

**Change loop** (nothing changes silently):
1. The performance-reviewer proposes a change (parameter, weight, or rule) with its reasoning and knowledge refs.
2. `advisor backtest` runs it against the current version on the same data (walk-forward, costs included). Gates come from `strategy-evaluation-metrics.md` §4.
3. Passing changes run as a **shadow** next to the live version (paper, ≥ 30 trades or 4 weeks).
4. If shadow metrics beat the live version (expectancy higher and drawdown not worse, outside noise), the change is **auto-applied** as a new version. You get a notification.
5. Every change is written to `CHANGELOG-advisor.md` and the `changes` table with before/after metrics. Rollback: `advisor version rollback <id>`.
6. Auto-pause: rolling 30-trade expectancy < 0, or drawdown > 1.5 × backtest maximum (framework §5).

Agent weight changes are bounded (each weight 0.05–0.40, step ≤ 0.05 per month) so the system can't overfit fast.

## 10. Risk engine (hard-coded rules, values in `advisor/config/risk.toml`, [Strategy] defaults from knowledge)
Risk per trade 0.5% (configurable). Total open risk ≤ 5%. Daily loss stop −2% (intraday −1.5%). Sector open risk ≤ 3%.
Max position 15% (small cap 5%). Count ρ > 0.7 positions as one. 5 losses in a row → 1-day cool-off. India VIX > 25 → half
size, no naked short options. DD ≥ 10% → risk × 0.5; ≥ 20% → × 0.25 and pause. Options: **defined-risk only**, with the
liquidity filter (oi-and-option-chain §8). No new trades in the last hour of expiry day. Universe filters: ASM/GSM stage ≥ 2,
F&O ban, T2T for intraday.

## 11. Phases
| Phase | Money | Exit criteria (all must hold) |
|---|---|---|
| **1 Paper** | none | Per style: ≥ 3 months **and** ≥ 30 closed recs. Net expectancy > 0 with the 90% CI lower bound > −0.05R. PF ≥ 1.2. Max DD within the risk config. 0 risk-rule breaches. Confidence bands calibrated (high-band win rate > low-band). |
| 2 Small live (you place trades) | 0.25% risk per trade | 3 more months. Live results inside the paper 90% CI. |
| 3 Normal | configured risk | Ongoing monitoring + auto-pause |
A style that hasn't passed stays paper-only, even if other styles have moved on.

## 12. Security
Validated inputs (Pydantic `extra="forbid"`, ranges, timestamps) for every source and manual file. ORM only. Secrets in
`.env` (broker key/secret, FRED key). Broker tokens are encrypted at rest. Data and order scopes stay separate. No PII in logs.
Timeouts, size caps, and per-host rate limits reuse the news-sync `http.py`. Each headless run has a budget cap.
