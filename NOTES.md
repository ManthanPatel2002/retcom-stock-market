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
## Next
- (Public launch only — personal use for now) Decide legal model before public suggestions: RA registration / partner RA / education-only
  (see `knowledge/08-behaviour-and-compliance/sebi-ra-ia-compliance.md`); confirm with counsel.
- Implement rules table per `knowledge/02-official-sources/rules-data-spec.md` (Decimal, effective dates, Pydantic).
- Historical OHLC fetch, indicators (SMA/EMA/RSI) per formulas in `knowledge/05-technical-analysis/`,
  then backtest harness per `evidence-and-backtesting.md`.
- Open knowledge gaps: `knowledge/README.md` → "Still open" and `knowledge/GAP-ANALYSIS.md` section F
  (own Indian backtests, MF selection depth, seasonality, ESG/BRSR, [Uncertain] CAS/tax-section/F&O-dividend facts).
- Engine build order: data ingestion per `knowledge/20-recommendation-playbooks/data-inputs-catalogue.md`,
  then framework + regime classifier (`recommendation-framework.md`).
