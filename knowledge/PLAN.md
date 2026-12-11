# Knowledge Base Plan (checkpoint file)

Goal: build `stock-market/knowledge/` — a Markdown knowledge base on the Indian stock
market (NSE, BSE, SEBI), equity and F&O, fundamentals, technicals and crises. It is the
foundation for future AI-based suggestions (buy/sell, stop loss, target). Markdown only.

Rules: own words; "Sources" section in every file; structure = summary → detail →
formulas/examples (INR) → how to use → common mistakes → sources; formulas precise enough
to code; facts vs opinions clearly marked; commit only when asked.

If context is compacted: re-read this file and `../NOTES.md`, continue from the first
unchecked task.

## Tasks
- [x] 1. Create folder structure (one subfolder per section) + `README.md` index linking every file
- [x] 2. History & market basics (global history, Indian history, infrastructure, equity vs F&O, segments/indices, order types)
- [x] 3. Official sources (NSE/BSE/SEBI/RBI: rules, circulars, timings, circuit limits, margin/F&O rules, investor education)
- [x] 4. Fundamental analysis (statements, quarterly results, ratios, valuation, break-even, moat, management, sector analysis)
- [x] 5. Legendary investors (Jhunjhunwala, Kedia, R. Damani, Ramesh Damani, Porinju, others; Graham, Buffett, Lynch)
- [x] 6. Technical analysis (charts, S/R, trend, volume, patterns, candles, indicators, SMC, order flow, setups, SL/targets, risk)
- [x] 7. Crises & market cycles (1929, 1992, 2001, 2008, 2009, 2016, 2018, 2020, cycles, lessons)
- [x] 8. Update `stock-market/NOTES.md` (done / next)
- [x] Final review pass: gaps, broken links, missing sources, README index complete

## Phase 2 — close the gaps (requested 2026-12-04)
- [x] 9. Verify NSE rules from NSE's own documents: MWCB 15% halt table, F&O dynamic price band flex steps, ASM/GSM stage actions → update `02-official-sources/circuit-limits-and-surveillance.md`
- [x] 10. RBI MPC decisions after Aug 2026 → update `02-official-sources/rbi-and-macro.md`
- [x] 11. Re-verify [Uncertain] items in investor profiles with better sources
- [x] 12. Evidence on technical analysis (published studies, incl. India) + our backtest methodology → new `05-technical-analysis/evidence-and-backtesting.md`
- [x] 13. New topics: mutual funds & ETFs, IPO analysis, bonds & G-secs, commodity derivatives, currency derivatives (`07-other-instruments/`), option strategies (`01-history-and-basics/option-strategies.md`), behavioural finance (`08-behaviour-and-compliance/`)
- [x] 14. Legal/compliance: SEBI Research Analyst / Investment Adviser rules for a suggestion app (`08-behaviour-and-compliance/`)
- [x] 15. Rules-snapshot spec: changing numbers (lot size, margin, STT, expiry, bands) as data with effective dates (`02-official-sources/rules-data-spec.md`)
- [x] 16. Update README index, gaps section, NOTES.md; final review (links, sources, structure)

## Part 3 — global investors, traders, markets, commodities, company analysis (requested 2026-12-04)
- [x] 17. Top global investors (~10): extend `04-legendary-investors/global-greats.md` (Graham, Buffett, Munger, Fisher, Lynch) + new `04-legendary-investors/global-macro-contrarian-index.md` (Soros, Dalio, Druckenmiller, Templeton, Bogle)
- [x] 18. Top global traders (~10) → new `09-global-traders/` (trend followers: Livermore, Dennis & Turtles, Seykota, Tudor Jones; growth/momentum: O'Neil, Minervini, Weinstein; short-term & quant: Larry Williams, Jim Simons)
- [x] 19. Strategies that work — comparison with rules + evidence → `05-technical-analysis/strategy-comparison.md`
- [x] 20. Global markets → new `10-global-markets/` (US, UK & Europe, Japan, South Korea, China & Hong Kong, Russia, other Asia)
- [x] 21. How global factors move Indian markets → `10-global-markets/global-factors-india.md`
- [x] 22. Commodities → new `11-commodities/` (gold & silver, crude oil & natural gas, base metals, commodity traders' strategies); extend `07-other-instruments/commodity-derivatives.md` with COMEX/LME specs links
- [x] 23. Commodity ↔ market linkages → `11-commodities/commodity-market-linkages.md`
- [x] 24. Company analysis method → new `12-company-analysis/analysis-method.md`
- [x] 25. Case studies: ~10 Indian + ~10 global companies → `12-company-analysis/case-studies-india.md`, `case-studies-global.md`
- [x] 26. Update README index, PLAN.md, NOTES.md; final review (links, sources, structure) + summary

## Phase 4 — close Part 3 gaps (requested 2026-12-04)
- [x] 27. Re-verify investor/trader/hedge-fund return claims (Graham-Newman, Munger, Soros Quantum, Druckenmiller, Medallion, Dennis/Turtles, Seykota, Livermore, Templeton, Lynch, Minervini) → update files with best sources; keep [Uncertain] only where nothing better exists
- [x] 28. Case studies: verify FY15/FY25 figures (FY20 mid-point deferred to API fetch per spec) from results releases/annual reports; add a case-study data spec for API fetching → `12-company-analysis/`
- [x] 29. Market and commodity levels after Feb 2026 (gold, silver, copper, crude, natural gas; Nifty, Sensex, S&P 500, Nikkei, KOSPI, Hang Seng etc.) → new `10-global-markets/market-snapshot-2026.md` + update affected files
- [x] 30. Verify GIFT Nifty hours from Nov 2026 and Korea Nextrade hours → update `other-asia-markets.md`, `south-korea-market.md`, `global-factors-india.md`
- [x] 31. Agricultural commodities in depth → new `11-commodities/agricultural-commodities.md` (grains, edible oils, sugar, cotton, pulses, spices, coffee/cocoa; NCDEX; SEBI agri futures suspension; MSP/export policy; linkages)
- [x] 32. New markets: Brazil, Middle East (Saudi, UAE, Qatar, Israel), Africa (South Africa, Nigeria, Egypt, Kenya) → `10-global-markets/brazil-latam-market.md`, `middle-east-markets.md`, `africa-markets.md`
- [x] 33. Update README index + gaps, NOTES.md; final review (links, sources, structure) + summary

## Part 4 — deep audit and gap fill (requested 2026-12-04)
Source of tasks: [GAP-ANALYSIS.md](GAP-ANALYSIS.md). Order = importance for trading/investing.
Each concept: definition → formula → INR example → how to use → limits/mistakes → sources.
- [x] 34. Audit every file → `GAP-ANALYSIS.md` (shallow, missing, errors)
- [x] 35. Self-improvement check per recommendation type → GAP-ANALYSIS.md section D
- [x] 36. Turn gap analysis into this task list
- [x] 37. Fix errors C1–C4: closing auction session (trading-hours), buyback tax (corporate-actions), CPI/GDP base + FIT renewal (rbi-and-macro), delta-OI note
- [x] 38. Recommendation framework + regime classifier + output schema → `20-recommendation-playbooks/recommendation-framework.md` (D1, D2, D7)
- [x] 39. Derivatives in depth → `14-derivatives/` (futures pricing/basis/rollover, option pricing models, Greeks, IV, OI & option chain, option-trading playbook) (A7, A8, B3)
- [x] 40. Risk & portfolio → `16-risk-and-portfolio/` (portfolio allocation, trade management, risk of ruin & drawdown control) (A12)
- [x] 41. Technical analysis depth → price action, multi-timeframe, volume & market profile, Fibonacci/pivots/Ichimoku/Elliott, breadth & relative strength, indicator failure cases (A9–A11, B11–B13)
- [x] 42. Fundamentals depth → accounting basics, earnings quality & red flags; extend financial statements (line by line), key ratios, valuation (WACC/CAPM India) (A1–A5)
- [x] 43. Economics & macro → `13-economics-macro/` (growth & inflation, monetary policy & rates, fiscal policy & Budget, cycles & external sector, macro→sector matrix) (B1, B2)
- [x] 44. Market microstructure → `18-market-microstructure/` (liquidity/spread/slippage, auctions & closing price, block/bulk & special windows) (A14, B5)
- [x] 45. Taxes & costs depth → `01/trading-income-tax.md` + cost-by-style in taxes-and-costs (A15, B10)
- [x] 46. Events → `19-events/` (event calendar, results-season playbook, corporate-action adjustments) (A16, A17, B6)
- [x] 47. Sector guides → `15-sectors/` (8 files) (A6, B4)
- [x] 48. Quant basics → `17-quant/` (statistics, evaluation metrics, robustness, factor investing India) (A19, B7)
- [x] 49. Style playbooks → `20-recommendation-playbooks/` (intraday, swing/positional, long-term investing, options, commodities) (B8, B15, A20, D3–D9)
- [x] 50. Trading psychology → `08-behaviour-and-compliance/trading-psychology.md` (A13, B9)
- [x] 51. Re-audit loop 1 (and loop 2 if important gaps remain) → log in GAP-ANALYSIS.md section F
- [x] 52. Update README index (description + keywords for every file), PLAN.md, NOTES.md; link check; final summary

## Part 4b — Close remaining gaps (from GAP-ANALYSIS section F)
- [x] 53. Verify [Uncertain] facts on the web (CAS reference price/fallback, F&O extraordinary-dividend threshold, CERC 2024–29 ROE, Income-tax Act 2025 section mapping, latest USD/INR, 10Y G-sec, forex reserves) → fix files
- [x] 54. Mutual-fund selection in depth → `07-other-instruments/mutual-fund-selection.md`
- [x] 55. Calendar anomalies / seasonality in India → `17-quant/calendar-anomalies-india.md`
- [x] 56. ESG and BRSR → `03-fundamental-analysis/esg-and-brsr.md`
- [x] 57. README index, GAP-ANALYSIS section F, NOTES, link check

## Part 5 — How Indian broker platforms work (requested 2026-12-05) → `brokers/`
- [x] 58. Add Part 5 tasks; create `brokers/`
- [x] 59. Market ecosystem (all parties, order path) → `brokers/market-ecosystem.md`
- [x] 60. Account opening (eKYC, KRA/CKYC, IPV, bank, nominee, segments, DDPI, demat creation) → `brokers/account-opening.md`
- [x] 61. Adding/withdrawing money (ledger, UPI/PG, segregation, upfront margin, running-account settlement, payouts) → `brokers/funds-and-ledger.md`
- [x] 62. Order lifecycle (app → OMS/RMS → exchange → contract note → T+1; order types, MTF, IPO) → `brokers/order-lifecycle.md`
- [x] 63. F&O on brokers (weekly/monthly, lots, SPAN+exposure, peak margin, square-off, physical settlement, SEBI changes) → `brokers/fno-on-brokers.md`
- [x] 64. Market data, charts, fundamentals sourcing → `brokers/market-data-and-charts.md`
- [x] 65. Technology architecture (apps, OMS, RMS, connectivity, WebSockets, back office, APIs, scale) → `brokers/technology-architecture.md`
- [x] 66. Revenue models + 5-broker comparison → `brokers/revenue-models.md`
- [x] 67. Regulation and compliance (stock broker regs, KYC/AML, cyber, audits, SCORES, prohibitions) → `brokers/regulation-and-compliance.md`
- [x] 68. `brokers/END-TO-END-REPORT.md` (one user journey, Mermaid per stage)
- [x] 69. README index, PLAN, NOTES; link check; final summary

## Part 6 — News knowledge (requested 2026-12-05) → `news/`
- [x] 70. Add Part 6 tasks; create `news/` and `news/snapshots/`
- [x] 71. Source guides → `news/sources-us-global.md`, `news/sources-india.md`
- [x] 72. Official primary sources → `news/primary-sources.md`
- [x] 73. Economic calendar with impacts and history → `news/economic-calendar.md`
- [x] 74. News impact playbook → `news/news-impact-playbook.md`
- [x] 75. `news/NEWS-CHECK-WORKFLOW.md`
- [x] 76. First snapshot → `news/snapshots/2026-12-05.md`
- [x] 77. README index, PLAN, NOTES; link check; CLAUDE.md suggestion (show only)

## Part 7 — Complete against the 30-part ChatGPT syllabus (requested 2026-12-05)
Prompt: [PROMPT-PART7.md](PROMPT-PART7.md). Keyword audit found most topics covered; tasks below are the gaps.
### A. Extend existing files (shallow topics)
- [x] 78. Indices: full NSE/BSE list incl. sectoral (PSU Bank, Pvt Bank, Realty, Media, Fin Services), methodology, rebalancing → `01/segments-and-indices.md`; SLBM + short selling → `01/order-types.md`
- [x] 79. Fundamentals: price-to-cash-flow, payables turnover, CCC, FCF yield → `03/key-ratios.md`; SWOT/PESTLE/Porter → `03/moat.md`; earnings revisions/surprises → `03/quarterly-results.md`; related-party checks → `03/management-quality.md`
- [x] 80. Technicals: cup & handle, point & figure, VSA, closing-range setup → `05/` files
- [x] 81. Derivatives: long/short build-up naming, zomma/speed, ratio backspreads, synthetics, jade lizard, box spread, dispersion → `14-derivatives/` + `01/option-strategies.md`
- [x] 82. Risk: fractional Kelly, recovery factor, daily/weekly loss limits, risk scenarios (broker failure, exchange outage, margin shortfall) → `16/`, `17/strategy-evaluation-metrics.md`
- [x] 83. Portfolio: MPT, efficient frontier, CAPM, Black-Litterman, risk parity, IPS, performance attribution, portfolio beta → `16/portfolio-allocation.md`
- [x] 84. MF/ETF: IDCW, interval funds, BAF, overnight/gilt, tracking difference, creation/redemption, overlap → `07/mutual-funds-etfs.md`; FPO/QIP → `07/ipo-analysis.md`; YTM, current yield, accrued interest, CP/CD → `07/bonds-and-gsecs.md`
- [x] 85. Macro/global: MSF, US Treasury yields, MSCI EM/India weights, interest-rate parity → `13/`, `10/global-factors-india.md`, `07/currency-derivatives.md`
- [x] 86. Quant: VaR/CVaR, PCA, Bayesian basics, scenario/stress tests; quality/size/investment/profitability factors → `17/`
- [x] 87. Corporate actions: interim/special dividends, spin-offs, pledge release, rating changes → `01/corporate-actions.md`
- [x] 88. Regulations: full SEBI regulation map (Act, SCRA, Depositories Act, LODR, ICDR, PIT, PFUTP, SAST, MF, AIF, RA/IA), front running, pump & dump → `02/sebi-overview.md`
- [x] 89. Tax: AIS/TIS/26AS, ITR-2/3/4 choice, debt-MF sec 50AA, unlisted shares → `01/trading-income-tax.md`, `01/taxes-and-costs.md`
- [x] 90. News/breadth: A/D line, rumour & source-credibility rules, freshness, analyst rating changes → `05/breadth-and-relative-strength.md`, `news/news-impact-playbook.md`
### B. New files
- [x] 91. `21-investing/` — investment-styles-and-strategies.md, return-calculations.md (abs, CAGR, XIRR, IRR, TWR vs MWR, total/real/benchmark-relative), investment-risks.md
- [x] 92. `15-sectors/` — defence-railways-shipbuilding.md, ems-semiconductors-renewable-manufacturing.md, agri-inputs-sugar-textiles-paper.md, consumer-internet-and-services.md; SFB/payments banks/MFI/HFC/gold loans added to banks-nbfc-insurance.md (AMCs/brokers/exchanges already covered)
- [x] 93. `22-equity-research/research-report-templates.md`; precedent transactions added to `03/valuation-methods.md` (residual income already there)
- [x] 94. `23-financial-data/` — data-engineering.md (OHLCV, adjusted close, delivery %, CA adjustment, survivorship/look-ahead, calendars, timezone, provenance, versioning, licensing, freshness)
- [x] 95. `24-algo-trading/` — sebi-retail-algo-framework.md, execution-and-backtest-infrastructure.md
- [x] 96. `25-ai-ml/` — ml-for-markets.md (models, features, leakage-safe validation, metrics, drift), rag-for-financial-knowledge.md (chunking, metadata, pgvector hybrid search, citations, freshness, hallucination guards)
- [x] 97. `26-advanced-concepts/` — market-efficiency-and-smart-beta.md, tail-and-systemic-risk.md (black swan, contagion, regime switching, yield-curve inversion, risk budgeting)
- [x] 98. `27-platforms/` — research-platforms.md (official vs third-party, what each is good for, data reliability)
- [x] 99. `GLOSSARY.md` — A–Z terms with one-line definition + link to the file that explains it
- [x] 100. Case studies: `06/ipo-cycles-and-sector-rotations.md`, `12/trading-case-studies.md` (breakout fail, short squeeze, IV crush, gap risk, stop slippage)
- [x] 101. README index, PLAN, NOTES, GAP-ANALYSIS log; link check; final summary

## Part 8 — Remaining topics from DeepSeek outline (requested 2026-12-05)
Only gaps added; nothing rewritten. The outline's "93% of traders are option buyers" was a misreading — SEBI's figure is 93% of individual F&O traders lost money (already in the KB).
- [x] 102. `21-investing/personal-financial-planning.md` (emergency fund, insurance first, goals, glide path, risk profiling)
- [x] 103. Securities Markets Code 2025 status → `02/sebi-overview.md`; merchant bankers, CRAs, other regulators → `01/market-infrastructure.md`
- [x] 104. Shareholder rights + IEPF → `02/investor-education.md`; Coppock Curve → `05/indicators-momentum.md`
- [x] 105. README, PLAN, NOTES, GAP-ANALYSIS; link check

## Part 9 — Close open items and publish (requested 2026-12-05)
- [x] 106. Algo threshold, US tariffs, QIP/preferential pricing re-checked on the web and updated
- [x] 107. Essar Steel IBC case study → `12-company-analysis/trading-case-studies.md` §11
- [x] 108. Gap log, NOTES; commit and push stock-market repo

## Part 10 — US market knowledge base (requested 2026-12-06 as "Part 8: US market"; renumbered because Part 8/9 already exist)
Folder: `us/`. Checklist: [us/US-PARITY-MAP.md](us/US-PARITY-MAP.md). Structure per file: definition → formula →
worked example in USD → how to use → limitations and common mistakes → sources. Markers as in README.
If context is compacted: re-read this section, `../NOTES.md` and `us/US-PARITY-MAP.md`; continue at the first unchecked task.
- [x] 109. Parity map India → US (exists/partial/missing) → `us/US-PARITY-MAP.md`; tasks below
- [x] 110. Self-improvement check: US-only topics (PDT, 0DTE, PFOF, OPEX/gamma, LULD, estate tax, overnight session…) → parity map §B
- [x] 111. Market structure and regulation (exchanges, SEC/FINRA/CFTC, DTCC/NSCC/OCC, NBBO/Reg NMS/PFOF/dark pools, auctions, order types, costs) → `us/market-structure-and-regulation.md`; accounts, Reg T, PDT/intraday margin, short selling, T+1 → `us/accounts-margin-shorting-settlement.md`
- [x] 112. Hours, holidays, calendar (sessions ET/IST, DST, 2026–2027 holidays/early closes, earnings season, OPEX) → `us/hours-holidays-calendar.md`; MWCB, LULD, halts, SSR → `us/circuit-breakers-and-halts.md`
- [x] 113. Indices and ETFs (S&P 500, Dow, Nasdaq Composite/100, Russell 2000, VIX, GICS sectors; SPY/QQQ/IWM/sector SPDRs, leveraged ETFs) → `us/indices-and-etfs.md`
- [x] 114. History and crashes 1929 → 2026 with India reaction → `us/history-and-crashes.md`
- [x] 115. Derivatives: US options vs Indian F&O → `us/options-us.md`; ES/NQ futures, options flow, gamma exposure, OPEX → `us/futures-flow-and-gamma.md`
- [x] 116. Fundamentals in the US context (10-K/10-Q/8-K/proxy, GAAP vs Ind AS, earnings season, consensus, buybacks, Form 4, 13F, IPOs) → `us/filings-and-fundamentals.md`
- [x] 117. Technical analysis in the US context (gaps, volume, OPEX, sector rotation, seasonality, India differences) → `us/technical-analysis-us.md`
- [x] 118. Company case studies: 13 more US companies (19 US total with the 6 in case-studies-global) → `us/case-studies-us.md`
- [x] 119. Investing in the US from India (LRS, TCS, platforms, GIFT IFSC, tax, DTAA, Schedule FA, estate tax, FX risk) → `us/investing-from-india.md`
- [x] 120. Free data sources (EDGAR APIs, FRED, calendars, free-tier APIs; limits, terms, how our code can use them) → `us/free-data-sources.md`
- [x] 121. India vs US comparison + transmission → `us/INDIA-VS-US.md`
- [x] 122. README index (description + keywords), PLAN, NOTES; link check; link `10-global-markets/us-market.md` to `us/`; final summary
