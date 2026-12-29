# Notes
## Done
- 2026-12-29 daily paper testing (branch feat/manual-research; no migration): jobs `paper_scan` (09:46 and 21:20/22:20/23:40 IST, rules only,
  no AI), `improve_week` (Sat 20:00, `agents/improve.py`), `version_test` (night backtests); `agents/scoreboard.py`. New user-only move
  candidate -> paper (stays unvalidated); two paper versions per strategy, scanned first on alternate days. `md repair` + `md/adjust.py`:
  full re-download after a split or bonus, ledger `<data>/hist/.adjust.json`. retcom-md records NIFTY/BANKNIFTY chains every minute.
  `strategies/wide.py`: point-in-time top-300 universe from hist.candles_1d (`strategy backtest --universe wide`), a robustness check that
  never passes or fails a gate. LLM roles: no `openrouter/free`, max_tokens 12000. 2027 holidays from NSE/CMTR/78111.
  Knowledge: 17-quant (evaluation-metrics, survivorship-bias, robustness-testing), 23-financial-data/data-engineering.
  Found in the live rehearsal and fixed: busy broker (`md/patient.py` waits and asks again), empty downloads were cached 4 h and
  made the regime unknown (`datasvc.histories`: second source, never keeps a failed download), paper trades had no prices for
  intraday, options and most stocks (`advisor/paperbars.py`), options now close on expiry day.
  Live since 2026-12-29: 10 candidates v1 on paper (user-approved, unproven). Wide check, out-of-sample: tech_trend_hold +0.48R/48,
  tech_52wk_breakout +0.24R/60 (in-sample negative), tech_pullback -0.03R/249 (does not hold up).
- 2026-12-29 option history (docs/data/OPTION-HISTORY.md): `md options fetch|check|import-nse`; 321 of 329 files passed (101 M rows,
  2021-05 to 2026-05, unofficial, personal use). `strategies/realopt.py` + `strategy backtest --universe real_options`: second test on
  real premiums, never a gate. NSE files only by hand (NSE terms; knowledge/news/sources-india.md 3a).
- 2026-12-29 backtest fix: `engine.valid_until` counts weekdays like live paper trading. Before, Friday's ideas expired on Sunday
  (options_weekly lost 154 of 167 signals). All daily versions retested; results from before this date are not comparable.
  Out-of-sample now: tech_trend_hold +0.62R/52, tech_pullback v2 +0.25R/231, options_weekly on real prices -0.11R/93 then +0.16R/62.
  Next: try `import-nse` on one real NSE file; walk-forward (PBO) for the retested versions.
- 2026-12-18 market-intelligence: merged (PR #7) and deployed. Live DB at SM 0013 / BE 0012 (0007 moved options_weekly, longterm_ft, intraday_news v1 to paper; backup ~/retcom-backups/pre_mi_2026-12-18.dump). retcom-worker enabled. Follow-up fix/mi-live-followups: coverage refresh merges a symbol's security rows (42 symbols have two tokens), provider_health summary counts ok/failed. Live gap: full-market daily bars end 2026-12-09 (only 224 symbols after), so the universe marks most symbols stale. Gateway: gateway/, scanner/ (bin/scanner), jobs/ (bin/jobs), advisor/calibration.py. Then SM #9: longterm_ft forming stage, walk-forward checkpoints (backtest --resume). Intraday scanner not built: local 1m bars are thin/stale and a second SmartAPI login kicks the feed. Details: workspace docs/implementation/FINAL_REPORT.md.
- 2026-12-04: Quote model + Yahoo provider (NSE/BSE), 18 tests.
- 2026-12-04: Knowledge base `knowledge/` complete (58 topic files + README index + PLAN.md):
  01 history & basics (10), 02 official sources (8), 03 fundamentals (9), 04 investors (8),
  05 technical analysis (12), 06 crises & cycles (11). Final review done (links, sources, index).
- 2026-12-04: Knowledge base phase 2 (PLAN.md tasks 9–16): NSE MWCB/price-band/ASM/GSM rules
  verified from NSE PDFs; RBI Oct/Dec 2026 hikes (repo 6.00%); investor [Uncertain] items re-checked;
  +10 files (now 68): evidence-and-backtesting, option-strategies, rules-data-spec,
  07-other-instruments (5), 08-behaviour-and-compliance (2). README index + gaps updated; check passed.
- 2026-12-04: Knowledge base Part 3 (PLAN.md tasks 17–26): +21 files (now 89): global investors
  (value/quality + macro/contrarian/index), 09-global-traders (3), strategy-comparison,
  10-global-markets (8 incl. global-factors-india), 11-commodities (5), 12-company-analysis
  (method + 10 Indian + 10 global case studies). README index/gaps updated; link+structure check passed.
- 2026-12-04: Knowledge base Phase 4 (PLAN.md tasks 27–33): +6 files (now 95): return claims
  re-sourced, FY25 case-study checks + case-study data spec, market snapshot 2026, GIFT Nifty and
  Nextrade hours verified, agricultural commodities, Brazil/LatAm, Middle East, Africa. Check: 0 problems.
- Part 3 checkpoint: Phase 4: tasks 27-33 done (see knowledge/PLAN.md)
- 2026-12-04: Knowledge base Part 4 (PLAN.md tasks 34–52) complete: deep audit → GAP-ANALYSIS.md; errors fixed
  (closing auction session from 3 Aug/7 Dec 2026, buyback = capital gains from 1 Apr 2026, CPI 2024 / GDP 2022-23
  base years, inflation target renewed to 2031); +50 files (now 145): 13-economics-macro (5), 14-derivatives (6),
  15-sectors (8), 16-risk-and-portfolio (3), 17-quant (5), 18-market-microstructure (3), 19-events (3),
  20-recommendation-playbooks (7: framework, 5 style playbooks, data-inputs catalogue), + accounting basics,
  earnings quality, 6 TA files, trading-income tax, trading psychology; financial statements, ratios, valuation,
  taxes extended. 2 re-audit loops; README index with description + keywords for every file; 0 broken links.
- 2026-12-05: Part 4b (PLAN 53–57) done: [Uncertain] facts re-checked (F&O dividend threshold fixed 5%→2%; expiry FSP, rupee,
  reserves, 10Y, tax sections updated); added MF selection, calendar anomalies, ESG/BRSR (148 files). Open: GAP-ANALYSIS section F.
- 2026-12-05: Part 5 (brokers, PLAN 58–69) done → knowledge/brokers/: 9 topic files + END-TO-END-REPORT.md (Mermaid
  per stage); README index 158 files, 0 broken links. Open questions at end of the report (broker pricing conflicts,
  OMS/data vendors not public, nominee cap, 24 Dec 2026 KYC details, weekly-expiry review).
- 2026-12-05: Part 6 (news, PLAN 70–77) done → knowledge/news/: US/global + India source guides (all sources added by
  Claude — user's list was a placeholder), primary sources, economic calendar, impact playbook, NEWS-CHECK-WORKFLOW.md,
  snapshot news/snapshots/2026-12-05.md (never edit; next snapshot = new file, refresh after 12 Dec 2026).
  Fixed FOMC time typo in 19-events/event-calendar.md. README index 165 files, 0 broken links.
  Pending user decision: add news-check line to workspace CLAUDE.md (suggested, not applied).
- 2026-12-05: Part 7 (PLAN 78–101) done: knowledge base checked against a 30-part topic syllabus (ChatGPT share; topic list
  only) → prompt saved as knowledge/PROMPT-PART7.md. +20 files (188 .md total, incl. glossary + prompt): 21-investing (3), 22-equity-research,
  23-financial-data, 24-algo-trading (2), 25-ai-ml (2), 26-advanced-concepts (2), 27-platforms, GLOSSARY.md, 4 sector guides,
  IPO cycles/sector rotations, trading case studies; ~25 files extended. SEBI overview aligned with SB Regs 2026 / MF Regs 2026.
  README index complete, 0 broken links. Open items: GAP-ANALYSIS section F (Part 7). YAML front matter deferred (user choice).
- 2026-12-05: Part 8 (PLAN 102–105): remaining topics from DeepSeek outline added — personal financial planning file,
  Securities Markets Code status, intermediaries, shareholder rights/IEPF, Coppock Curve. 189 .md files, 0 broken links.
- 2026-12-05: Part 9 (PLAN 106–108): open items closed (algo 10 OPS rule, US tariffs, QIP/preferential pricing,
  Essar Steel IBC case). Remaining [Uncertain] items listed in GAP-ANALYSIS section F.
- 2026-12-05: News sync built (PLAN.md, approved): `src/retcom_market/news/` — 20 live sources (RBI×2, SEBI, Fed, BLS×4,
  BEA, ECB, EIA, ET×3, Mint×2, BusinessLine×2, CNBC×2), calendar (BLS ICS + calendar.toml + BLS API actuals), tagging,
  dedup, Postgres schema `news` (migration 0001), scheduler 08:00–17:00 IST + overnight, query API + CLI, systemd unit.
  184 tests incl. 14 DB tests (need TEST_DATABASE_URL), ruff + mypy strict clean. Live run: all 20 sources OK, US NFP actual auto-filled.
- 2026-12-05: Financial Advisor system built (ARCHITECTURE.md, PLAN.md approved, all 7 defaults; how-to:
  docs/ADVISOR-HOW-TO.md). Workspace `.claude/`: 10 agents, 11 skills, 6 /advisor-* commands, guard hook (blocks
  order calls everywhere; specialists: read-only, single advisor/news CLI call, fail-closed, 11 regression tests).
  `src/retcom_market/advisor/`: rules (dated charges, lots, expiry, repo), costs, indicators, regime, scanners (S1/S2
  swing, long-term P3), options analytics, fundamentals scorecard, risk engine (veto), confidence, paper simulator,
  perf + agent scores, walk-forward backtest (`advisor backtest`), change log + rollback, schema `advisor`
  (migration 0002; SQLite dev fallback), report, CLI `bin/advisor`. systemd timers in `deploy/` (not installed).
  Paths/.env anchored to stock-market/ (runs from workspace root). 284 tests, ruff + mypy strict clean, pip-audit clean.
  NSE: ToU forbids automated collection; 23 NSE RSS feeds added disabled + `news probe`; NSE reports via manual import.
  Dry run 5 Dec (Fri close data): premarket $0.57, intraday $0.29, EOD $0.66 — all "no recommendation" (honest:
  0 swing setups, no fundamentals/flows imported, caution mode for FOMC 10 Dec). Reports in reports/2026-12-05/.
  Backtest (seed 51 names, ~1y): S1 pullback OOS 16 trades exp −0.53R, S2 breakout 1 trade → both unproven.
- 2026-12-05: Paper trading (backend/docs/paper-trading/PLAN.md): Phase 0 infra (TimescaleDB, Redis),
  `retcom_market.sim` core (rules TOML, charges, fills, margin, pricing, account ledger, engine with
  exits/GTT/baskets/AMO/RMS, settlement + corporate actions, payoff) and Phase 1 `retcom_market.md`
  (SmartAPI REST client, Redis/memory rate limiter, master parser, WS 2.0 decoder + reconnecting feed,
  priority subscription planner, 1m candles, backfill + Parquet, F&O recorder, Redis bus, tick tee/replay,
  CLI, migration 0003 md schema with hypertables). 376 tests + 3 Timescale DB tests; ruff + mypy clean.
  Real-order guard test in tests/sim/test_sim_no_real_orders.py.

- 2026-12-05: Read-only holdings poller (`md serve --holdings` → Redis md:holdings, GET portfolio route only) + guard
  test; `advisor backtest --dry-run`; replay writes feed status every 5 s.
- 2026-12-06: strategy engine core `retcom_market.backtest` (stats, walk-forward + holdout lock, robustness gates);
  swing gates now include Gate 4/5 + anti-fake; `advisor change accept|reject`; CHANGELOG path absolute;
  advisor systemd timers enabled (PATH set); advisor holiday list 2026. 432 tests.
- 2026-12-06: Part 10 (US market, PLAN 109–122; requested as "Part 8") done → knowledge/us/: 14 files (US-PARITY-MAP,
  INDIA-VS-US, market structure/regulation, accounts/margin/PDT/shorting/T+1, hours/holidays (ET/IST, DST, 2026–27),
  circuit breakers/LULD, indices/ETFs, history & crashes 1929–2026, options vs Indian F&O, futures/flow/GEX, filings &
  US GAAP vs Ind AS, US technicals, 13 US case studies (19 US total), investing from India (LRS/TCS/GIFT/tax/estate tax),
  free data sources). us-market.md + case-studies-global.md linked; README index (204 .md), 0 broken links.
- 2026-12-07: Historical-data research + plan → `docs/data/HISTORICAL-DATA-REPORT.md` (no downloads/code/migrations). SmartAPI probe
  (24 calls): 1D from 2000, 1m from Jan 2015 (indices) / Jan 2017 (stocks), prices back-adjusted, delisted tokens still served
  (HDFC 1330), **responses capped at 8,000 rows → `backfill.py` 1m 30-day windows silently drop early bars (fix before backfill)**.
  NSE ToU re-verified (no automated collection); NSE paid tariff 2026 recorded. Recommended: Parquet lake local + Timescale recent;
  ~16 GB Parquet for the recommended scope.
- 2026-12-07: PLAN-5-STYLES (5 strategies, user-approved) P1+P2: Angel One replaces Upstox (advisor daily stock/index
  bars `advisor/data/angel.py`, option chain + IV `angel_options.py`, Angel fees default, broker_token = ANGEL_*);
  Yahoo fundamentals → scorecard (`advisor data fundamentals`, weekly timer; pledge/auditor = unknown); candle parser
  drops isolated bad rows; 1m windows 20 days + split on the 8,000-row cap; `md bulk` → Parquet (resumable `pq:` keys,
  per-kind 1m start, stop 08:00) + nightly `retcom-md-bulk.timer` 20:45 IST. 455 tests.
- 2026-12-07: PLAN-5-STYLES P3–P6: `retcom_market.strategies` (engine, synth options, walk-forward, 5 templates,
  live scan → recommendations, CLI backtest/scan/fundamentals-history), migration 0004 `advisor.strategy_backtests`,
  timers: intraday scan 09:46, eod scan inside retcom-md-bulk, weekly research Sat 10:00. 480 tests.
- 2026-12-11: multi-agent advisor merged to main (commit 7c62f93): `retcom_market.agents`, 10 new templates, migration 0006 (needs 0005 committed), `claude/` agents+skills+guard hook, timers `deploy/retcom-agents-*`. Docs: ../docs/agents/.
- 2026-12-12: AI engineering knowledge (Part 11) → `knowledge/ai/`: 66 docs with strict front matter in 17 folders (math, ML,
  DL, time series, quant, RL [experimental], NLP, RAG, LLM APIs verified 2026-12-12, agents, LangChain/LangGraph, MLOps,
  backtesting, options, governance, architecture, libraries) + AGENT-INSTRUCTIONS, METADATA-SCHEMA, source registry
  (188 sources, honest verification status). Older 204 files untouched. New `retcom_market.kb` + `bin/kb check|catalog`
  → `knowledge/catalog.json` (272 records); 64 tests; ruff + mypy clean. README Part 11 section added.
- 2026-12-12: PR #2 merged (ea03a27): hist + migration 0005, US knowledge Part 10, AI knowledge Part 11 + kb tool,
  0006 format fix, advisor change log. Fresh clones can now run all migrations.
- 2026-12-12: fixed 2 strategy bugs found by the live backtests: `options_intraday` never fired (index bars have no volume → VWAP None; now falls back to mean typical price, as its rule says); `fund_results_day` skipped filings made on weekends/holidays (now: first session after the filing). Regression tests added.
- 2026-12-12 (M1, branch feat/m1-baseline, uncommitted): one execution model (advisor paper/backtest use sim fills + charges,
  advisor/costs.py = adapter, advisor charges TOML removed, provenance sim_version + rules_version on every result); lifecycle:
  bootstrap = paper (unvalidated), approval needs backtest gates + Gate 6 + OOS evidence, store.submit lifecycle gate +
  gates.toml [paper_unvalidated]; daily loss: engine breach blocks entries / cancels pending entries / alerts / no square-off
  ([risk] in paper_rules.toml), advisor day loss = realized + open MTM loss incl. charges; migrations 0007 (approved without
  evidence -> paper) and 0008 (paper_trades.mark_*); tests/conftest.py gives DB tests a throwaway database. 730 tests pass.
- 2026-12-12 (Milestone B, branch feat/milestone-b-core-integrity, committed 0dfc4a9): one writer and one publication policy
  (store.submit: the leader book only via a consensus decision on an approved version; strategies scan / `advisor rec submit`
  store unpublished); rec.v1 provenance (source, pipeline, run, decision, idempotency key, instrument_id, data_as_of,
  sim/rules version); per-timeframe freshness (risk.toml [max_data_age_hours]); one fundamentals engine `fundamentals/`
  (factor_v1 authoritative, scorecard_v1 deprecated, adapters proven identical); exchange-charge note + pin test (F-17);
  migration integrity tests; trading-safety invariant tests. 783 tests pass. Docs: workspace docs/RECOMMENDATION_PIPELINE.md,
  FUNDAMENTALS.md, MIGRATIONS.md, CONTRACTS.md.
- 2026-12-12 (Milestone C, branch feat/milestone-c-data-integrity): FD-3: Yahoo loader writes None + field_status
  (missing/unavailable/invalid) instead of 0; engine reads unusable values as absent (score complete=False, unchecked
  flags); financial flags with absent inputs block (fail closed); history file v2 with schema_version, old file kept by
  hash; v1 zeros read as_reported (backtests) or missing (live scans, replays); `python -m retcom_market.strategies fundamentals-audit`
  (read-only; 8/849 rows, 5 companies); opt-in staleness cut-off. P-7: store.select_regime (same run first, age per
  timeframe in risk.toml, future/incomplete/no-data refused, intraday same session), used by submit, consensus and agent
  context; VIX from the chosen regime; regime_provenance stored. ui-event.v1 contract (notify.UiEventV1, validated on
  publish, golden fixture tests/contracts/ui_event.v1.json). Lineage: config hashes + snapshot checksums on records,
  backtest `lineage` + `cost_basis`. 821 tests pass, ruff/format/mypy clean. Docs: workspace docs/FUNDAMENTALS.md §5,
  REGIME_FRESHNESS.md, DATA_LINEAGE.md, HISTORICAL_COSTS.md, CONTRACTS.md §4-6.
- 2026-12-12 (Milestone D, branch feat/milestone-d-historical-integrity): lineage.py (canonical-json.v1, bars-lines.v1
  hash, file hashes, git revision, environment); backtest-lineage.v2 (bars per series, minute files, universe members +
  sha256, calendar, code, env, outputs, reproducibility complete/missing/caveats; `backtest --universe-file`; skipped
  bars counted); md/quality.py + `strategies data-audit` (read-only bar quality report, 0 fail on the store);
  fundamentals/freshness.py + defaults/freshness.toml (PROPOSED, only the read-only fundamentals-audit uses it);
  sim/events.py paper-event.v1 (fixture tests/contracts/paper_event.v1.json, mirrored to the frontend);
  agents/lineage.py agent-lineage.v1 in recommendation provenance (prompt-file hashes, declared model). Bias guard
  tests. 876 tests pass, ruff/format/mypy clean. Docs: workspace docs/MILESTONE_D_REPORT.md, BACKTEST_BIAS_AUDIT.md,
  HISTORICAL_DATA_QUALITY.md, DATA_LINEAGE.md §5-7, FUNDAMENTALS.md §6, CONTRACTS.md §7.
- 2026-12-12 (Milestone E, branch feat/milestone-e-platform-completion): md/registry.py dataset registry (snapshots,
  preserved versions, changes.jsonl, verify/checkout/view, validated derivatives; `md dataset ...`; manifest paths and
  hashes checked on load); md/bulk.py no unfinished bars (daily before 16:00 IST, forming minute) + 5-day daily refetch
  (`--refetch-days`), summary shows unfinished_bars_skipped; md/adjustment.py adjustment status + vintage comparison
  (`md adjustment`; found DQ-3 part-day bars on 2026-12-07); strategies/universe.py PIT universe (universe-history.v1,
  CSV import, hist.index_membership adapter, per-day selection, coverage in lineage; `strategies universe ...`,
  `backtest --universe-history/--snapshot/--offline`); advisor/paper.LiquidityCap + engine.Execution (optional volume
  cap, rupee sizing, `--liquidity-sensitivity`; legacy trade lists identical on real data); fund_results_day timing fix
  (first usable session; test first); fundamentals/refresh.py (stage/compare/promote; `fundamentals-history --stage`,
  `fundamentals-refresh`); options_capability.py (in option manifests); ml/ research-only foundation; synthetic E2E
  lifecycle test with a no-network guard; 8 knowledge topics with metadata. 934 tests pass (904 + 30 skipped without a
  test DB), ruff/format/mypy clean, pip-audit clean. Docs: workspace docs/FINAL_PLATFORM_COMPLETION_REPORT.md.
- 2026-12-13: Advisor chat M2 (branch feat/advisor-chat): knowledge search `retcom_market/rag/` on Qdrant (local
  container, `backend/deploy/qdrant.compose.yml`): heading-aware chunks, fastembed dense bge-small + BM25 sparse,
  RRF hybrid, allow-listed filters, rerank, citations, freshness; manifest `advisor.kb_documents/kb_ingest_runs`
  (migration 0009, test DB only); `bin/kb index|search|eval|status`. Golden set 163 Qs: hybrid R@5 0.976 / MRR
  0.894 vs grep 0.957 / 0.854. First full index: 2,370 chunks, 16 min, 1.2 GB RAM. catalog.json regenerated
  (8 files were missing). Docs: workspace docs/advisor-chat/.
- 2026-12-13: Advisor chat M3: `retcom_market/specialists/` — specialist-result.v1 contract (facts with sources,
  levels only from calculations, failures carry no analysis), pure adapters: technical (indicators, trend, fractal
  swing levels, ATR/structure stops), fundamental (PIT row, factor_v1, red flags), news (items + event risk, never
  directional), options (PCR, max pain, OI walls, IV rank, debit spreads), fund+tech (F+T thresholds, disagreement);
  async runner (timeout, cancel, concurrency, safe error codes); capabilities from the agent registry. 28 tests.
- 2026-12-13: Advisor chat M4 (SM part): `retcom_market/validation/calc.py` — risk_reward (tick-rounded R
  multiples), position_size (same rule as advisor.risk: risk% budget covers loss to stop + round-trip costs,
  max position cap), option_payoff (1-4 legs, exact breakevens, unlimited detection). 15 tests.
- 2026-12-13: Advisor chat M5: validation engine `retcom_market/validation/` (validation-result.v1). Verdicts
  ok < conditional < no_suitable_setup < conflicting_evidence < insufficient_data < rejected (worst wins; a
  warning never upgrades). Checks: provenance and future timestamps, price freshness/consistency, recomputed
  R:R vs risk.toml minimums, stop ATR band, entry vs price, ADV floor/impact/order % of ADV, size vs budget,
  regime fit and freshness, lifecycle eligibility, news events (newscheck windows), stated preferences,
  contradictions. Ad-hoc ideas are at best "conditional". Post-LLM guards: text_guard (no promises,
  certainty, probability claims, directives) and grounding (every number must come from tool data).
  66 new tests.
- 2026-12-13: Advisor chat M6: `retcom_market/analysis/` — entry_plan (long only; zone/stop/R targets from the
  technical calculations; config target_r), options_plan (defined-risk debit spreads within the risk budget,
  liquid legs only), compare (same-session check), portfolio (weights, HHI, open risk, risk.toml caps),
  attribution (paper vs backtest expectancy interval, Wilson win-rate CI, cost drag, streaks, by regime),
  screen (knowledge screening checklist; unknown inputs lower coverage, never scored). 10 tests.
- 2026-12-13: Advisor chat M12: validation fails `technical_usable` when there is neither a plan nor usable price
  analysis (was labelled conditional). `analysis/replay.py`: point-in-time replay of the chat's entry plan through the
  strategy engine (full costs, slippage ×0.5/1/2, Wilson CI, by regime, by verdict, gates); research windows only,
  the holdout raises. CLI `python -m retcom_market.analysis.replay`. Results: docs/advisor-chat/EVALUATION.md.
- 2026-12-14: `analysis/screen_replay.py`: point-in-time replay of the long-term screen (quarterly rebalance, top
  picks held N sessions inside the window, delivery charges + slippage, vs NIFTY and vs the screened universe,
  score-band calibration, coverage per rebalance). Both replay CLIs take `--final --ledger` for the one recorded
  holdout read (checked before any bar is loaded).
- 2026-12-28: Manual research sessions (`research/`, `llm/`, SM migration 0014; docs/implementation/manual-research-*.md in
  the workspace). One button → readiness → prices → scan + evidence → 5 agents (OpenRouter, checked JSON) → consensus/risk →
  ideas → candidate versions → real backtests → gates. `RESEARCH_TRIGGER_MODE=manual` (default) makes the research timers
  skip. Paper update and drawdown guard are now worker jobs; one worker slot is reserved for them. Backtest metrics extended
  (Sortino, exposure, regimes, NIFTY). Fixed: queue backtests aborted on 12 cores (Polars threads vs the 2 GB cap).
  Walk-forward ~15x faster (`factors.memo` remembers indicators per stock and day; same trades).
- 2026-12-29: Worker fixes found at go-live: `provider_health` and the agent scan left DB connections open (57 idle, cause of
  "too many clients"); `queue.enqueue` failed after ~10 inserts on one connection (bound values in the ON CONFLICT condition).
## Next
- Manual research is live locally since 2026-12-29 (not pushed). Open: (a) `md bulk` refetches 5 days only, so a split leaves
  half-adjusted history (BOSCHLTD, TECHM daily repaired by hand; their 1-minute files not); (b) free fallback model is too weak
  (invalid answers); (c) nothing forward-tests daily in manual mode.
- Screen replay (`analysis/screen_replay.py`) cannot measure anything on today's fundamentals file: the screen needs
  4 filed annual results and no company has them before 2025-11-15. Re-run it after a deeper fundamentals-history
  fetch (FD-3) or once 2026 results mature.
- Advisor chat: apply SM 0009 to the live DB (after the M1–E deploy, needs approval), then `bin/kb index` without
  `--dry-run`; schedule an index refresh after knowledge commits.
- Milestone E decisions (docs/FINAL_PLATFORM_COMPLETION_REPORT.md): re-backtest fund_results_day versions (timing fix);
  supply corporate-action and index/F&O membership files (manual, official); make `fundamentals-history --stage` the
  default; run `md dataset snapshot` before the first bulk run on E code (the 5-day refetch replaces part-day bars).
- Milestones M1/B/C/D: merge/deploy (user decision). After a deliberate event change:
  `UPDATE_CONTRACTS=1 pytest tests/advisor/test_ui_events.py tests/sim/test_paper_events.py` and copy the fixtures to the frontend.
- D decisions pending (docs/MILESTONE_D_REPORT.md §11): freshness policy on/off, fund_results_day lag (FD-6, lifecycle),
  check the 18 tiny daily series and 4 suspected corporate actions, universe export for replay, bar vintages.
- FD-3 repair (needs approval): re-fetch fundamentals-history, re-audit, re-backtest the fundamental strategies.
- FD-4: decide whether to turn the 550-day fundamentals staleness cut-off on by default (changes backtests).
- F-17: confirm against NSE circular FA73061 or a contract note (docs/HISTORICAL_COSTS.md §5).
- M1: after merge run `alembic upgrade head` (0007, 0008); F-17 exchange-rate check against a contract note.
- Knowledge task: dated Indian charges before 2020-07 (longer backtests, long-term Gate 4).
- Let the nightly bulk finish (daily, then 1m); then check Saturday's research reports in Paper Trading.
- Daily bulk run of 2026-12-07 was stopped by low memory (machine 6.7 GB); it resumes nightly.
- Historical data (report §8): user decisions pending — Fyers Prime for expired F&O (≈₹589/mo), Screener Premium for fundamentals,
  manual NSE exports, 1m universe (Nifty 500 vs all), production copy. Then Phase 0 (fix 1m window ≤21 sessions + 8000-row split,
  `hist` schema, lake writer, daily master snapshots, `data/lake/` in .gitignore) → Phase 1 SmartAPI backfill. Update DATA-AUDIT §2 [Verify] items from the probe.
- US knowledge gaps (knowledge/us/US-PARITY-MAP.md §C): US macro/Fed/Treasury file, GICS sector guides, US playbooks
  (after US backtests), fetch case-study series from EDGAR; re-check [Uncertain] US items (Rule 610/612 after Nov 2026,
  overnight-session launch, LULD close doubling, FINRA Notice 26-10, LRS + options). US data-sync = future feature.
- Status check 2026-12-07: .env complete (stock-market + backend); services running (api, paper, ui, md, news);
  advisor + md-master timers enabled; tests 432 pass / 18 skipped (DB tests), backend 146, frontend tsc + 23 tests; ruff + mypy clean.
- Strategy library (strategies/PLAN.md, APPROVED 2026-12-05, all defaults): Task 0 partly done (`retcom_market.backtest`:
  stats, walk-forward + holdout lock, gates). Still to build: Strategy protocol/Intent/templates (`strategy/`), event-driven
  backtester on `sim` + Parquet, batch runner, Stage A screen, random-entry benchmark, 1m roll-ups (3m/10m/30m/1h),
  point-in-time stores (membership, corp actions, fundamentals, VIX). Then Task 0.3 live probes → update DATA-AUDIT.md,
  Task 3 history download (DB today: 1m only since 30 Nov 2026, 1D ~1 year for ~16 symbols), Tasks 4–9.
  Data decisions in DATA-AUDIT §8 still open (paid F&O history, NSE bhavcopy, fundamentals source, membership files).
- Advisor: intraday runs skip ("no broker token") because the gate checks UPSTOX_ACCESS_TOKEN — switch it to the
  Angel md feed now that SmartAPI is live. Premarket timer missed 7 Dec (machine off at 08:15; check Persistent=).
  Still open: Nifty 200 CSV (universe = 51-name seed), evening manual imports (FII/DII, participant OI, deals,
  fundamentals), S1 pullback negative OOS, `perf --by style`, intraday I1–I5 scanner, US CPI (Dec) date in calendar.toml.
- Paper trading (backend/docs/paper-trading/PLAN.md): [Verify] items in SMARTAPI-NOTES (10 left) not run; margin
  calibration job; tax-estimate report; Timescale continuous aggregates + EOD reconcile; Phase 6 deployments/promotion;
  full market-hours E2E + HOW-TO-RUN. PLAN.md boxes for Phase 5 are stale (engine core exists).
- News: retcom-news fails once at boot when the DB is not up yet (restarts fine) — add After/Wants on docker or a retry.
  Monthly: review `news/defaults/calendar.toml`. Load full NSE symbol list for tagging. NSE/BSE announcements stay off.
- (Public launch only — personal use for now) Decide legal model before public suggestions: RA registration / partner RA / education-only
  (see `knowledge/08-behaviour-and-compliance/sebi-ra-ia-compliance.md`); confirm with counsel.
- Open knowledge gaps: `knowledge/README.md` → "Still open" and `knowledge/GAP-ANALYSIS.md` section F
  (own Indian backtests, MF selection depth, seasonality, ESG/BRSR, [Uncertain] CAS/tax-section/F&O-dividend facts).
- Holdings field names [Uncertain] (docs page client-rendered): confirm on the first live poll (`skipped` count).
- 2026-12-07: 15-year backfill plan written → docs/data/BACKFILL-15Y-PLAN.md (checked DeepSeek + Claude-doc reports;
  probe: no SmartAPI intraday before 2017 stocks / 2015 indices at any timeframe). Approved (all defaults D1–D7).
- 2026-12-08: Day 0 built → `src/retcom_market/hist/` (schema `hist`, migration 0005 applied; resumable night runner,
  15-night schedule, COPY-based writes, 5m/15m/1h roll-up tables + 3m/10m/30m/1w/1mo views, importers for NSE corp
  actions / niftyindices list / Screener xlsx, daily top-up after night 15, morning report reports/backfill/).
  Timer `retcom-hist-backfill` (20:50 IST) installed + enabled. `md bulk` now uses the shared Redis limiter.
  Continuous aggregates rejected (refresh ~18 s/year on tiny data). openpyxl 3.1.5 added (pip-audit clean).
  36 hist tests; full suite 533+ pass; ruff + mypy strict clean. Runbook: docs/data/BACKFILL-15Y-PLAN.md §8.
  Next: daily session "backfill day N" (read report, fix failures, import inbox files).
- 2026-12-09: Nights 1-2 cut by PC shutdowns (16 min + 3 min; 84/3,444 night-1 jobs done). Timer now also runs
  weekdays 16:10-19:20, weekends from 08:05, and 5 min after boot; clean SIGTERM stop + report; jobs interrupted 4x
  → failed (no blocking). Reports: reports/backfill/<date>_<HHMM>.md. 37 hist tests. Advisor still uses a per-process
  SmartAPI limiter (quiet window 19:20-20:30 avoids overlap). Next: user drops inbox files; daily review.
- 2026-12-09: User decision: no timer. Backfill = 15 manual chunks (`python -m retcom_market.hist chunk --expect N`),
  one per user "continue". Timer + unit files removed. Chunk 1 (old night 1) resumes at 84/3,444 jobs.
- 2026-12-09: FYERS compatibility check → docs/data/FYERS-COMPATIBILITY.md (analysis only, no code/schema/backfill changes).
  Verdict: technically fits (adapter + source/provenance columns), but FYERS API terms §11/§12 restrict charting/paper
  trading/building databases → need FYERS written consent. FYERS adds only expired F&O (Oct 2018+, OI/Greeks); Angel is
  deeper for equity/index candles; neither has fundamentals. Prime ₹499+GST/month, waitlist-only. Sample test skipped
  (no FYERS account; .env not readable). Next (user): decide; if yes → FYERS account + API app + keys in .env → free overlap
  test (§3) → email FYERS for consent → then design approval for schema additions (§4.3). Independent: backtest reader
  still reads md-bulk Parquet, not `hist` (issue #11).
- 2026-12-09: Free sources for the 3 gaps → docs/data/FREE-GAP-SOURCES.md. Probe (8 read-only calls): **SmartAPI stock 1m
  starts 3 Oct 2016** (Aug/Sep 2016 empty) but `INTRADAY_START["EQ"]` = 2017-01-01 → Oct–Dec 2016 free and unplanned.
  Jan–Sep 2016 stock 1m: only a Kaggle copy of unclear origin (default: don't use). Expired F&O 2016–Oct 2018 intraday: no
  free source → option: bhavcopy-calibrated synthetic minutes. Fundamentals: annual via Screener manual; quarterly via
  Upstox Fundamentals API (free, ~4–5 y, unverified); 2016–2021 quarterly only by hand. Next (user decisions, report §4):
  add Oct–Dec 2016 after chunk 15; Upstox account + depth test; first Screener file; synthetic F&O yes/no; Kaggle yes/no.
- AI knowledge (`knowledge/ai/`, all `status: draft`): human review, then set `status: reviewed`. Read in full before relying on:
  SEBI Reg. 16C text, NSE circular 85/2026, SEBI AI cyber advisory; SEBI final AI/ML guidelines still pending (re-check by
  2027-03). Unverified: Gemini generateContent config keys, DeepSeek JSON/tool-calling docs. LLM/framework docs review_by
  2027-03-12. Run `bin/kb check` after every knowledge edit and `bin/kb catalog` before RAG ingestion.
- RAG plan (`knowledge/ai/architecture/rag-integration-plan.md`): Phase 1 golden set → Phase 2 pgvector index (check the
  extension on the deployed Postgres) → `kb search` → evaluate vs grep before agents use it. Not started.
