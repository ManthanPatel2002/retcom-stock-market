# Notes
## Done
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
## Next
- Strategy library: `strategies/DATA-AUDIT.md` + `strategies/PLAN.md` written 2026-12-05, WAITING FOR APPROVAL
  (decisions A1–A7 + data decisions in DATA-AUDIT §8). First task after approval: Task 0 (backtest engine = paper Phase 5).
- Paper trading next: Phase 2 backend (paper schema + engine service), then Phases 3–6 + dry run.
  Needs from you: stock-market/.env with ANGEL_API_KEY, ANGEL_CLIENT_CODE, ANGEL_PIN, ANGEL_TOTP_SECRET,
  ANGEL_CLIENT_PUBLIC_IP, DATABASE_URL, REDIS_URL; then `alembic upgrade head` and
  `python -m retcom_market.md check` (live [Verify] items). Gaps: PLAN.md 'Status notes'.
- Advisor: (1) `.env`: DATABASE_URL (+ `alembic upgrade head`), UPSTOX_ACCESS_TOKEN (intraday/options; daily token).
  (2) Fill NSE holiday list in `advisor/defaults/rules.toml`. (3) Load Nifty 200 CSV (universe is the 51-name seed).
  (4) Install timers (how-to §1.3). (5) Evening manual imports (FII/DII, participant OI, deals, fundamentals).
  (6) S1 pullback is negative OOS: review rules via `change propose` + backtest before relying on it.
  (7) Not built yet: 60 s intraday watcher service (paper exits are checked at each scheduled run), SubagentStop
  validation hook (CLI validates reports instead), `perf --by style`, snapshot ids on perf output, intraday I1–I5
  scanner (needs broker bars). Calendar: US CPI (Dec) date missing from `news/defaults/calendar.toml`.
- News sync: create `.env` with DATABASE_URL, `alembic upgrade head`, install `deploy/retcom-news.service` (not done:
  needs your DB credentials). Monthly: review `news/defaults/calendar.toml` (tentative dates, FY28 RBI MPC dates,
  next Union Budget). Load full NSE symbol list into a CSV for wider symbol tagging. NSE/BSE announcements stay off until
  an allowed access method exists. Calibrate impact rules on stored data (playbook §2/§7).
- (Public launch only — personal use for now) Decide legal model before public suggestions: RA registration / partner RA / education-only
  (see `knowledge/08-behaviour-and-compliance/sebi-ra-ia-compliance.md`); confirm with counsel.
- Open knowledge gaps: `knowledge/README.md` → "Still open" and `knowledge/GAP-ANALYSIS.md` section F
  (own Indian backtests, MF selection depth, seasonality, ESG/BRSR, [Uncertain] CAS/tax-section/F&O-dividend facts).
- Holdings field names [Uncertain] (docs page client-rendered): confirm on the first live poll (`skipped` count).
