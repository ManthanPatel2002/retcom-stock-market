# Gap Analysis — Part 4 deep audit (2026-12-04)

Audit of all 95 topic files (9,297 lines) against one question: **does the knowledge base
contain everything a future AI needs to recommend a trade or an investment — entry, exit,
stop loss, target, position size, risk — for equity, F&O and commodities?**

Method: every file's headings and key sections were reviewed; a 90-term concept checklist
was searched across the base (term → number of files that cover it); facts most likely to
be outdated were re-checked on the web (SEBI, NSE, RBI, MoSPI, Budget 2026 coverage).

Verdict: the base is **broad but shallow**. Most files are ~80–130 lines: a summary, a few
formulas and one example. That is enough to explain a concept, but not enough to drive
code. Fundamentals, technicals, options and risk have a good core. Macro, sectors,
microstructure, events, quant statistics, psychology and the per-style recommendation logic
are thin or missing.

Legend: **P1** = needed before any recommendation engine works; **P2** = needed for
good-quality recommendations; **P3** = useful context.

---

## A. Shallow topics (exist, but missing concepts, formulas or examples)

| # | File(s) | What is missing | Priority |
|---|---|---|---|
| A1 | `03/financial-statements.md` | Line-by-line meaning of each P&L, balance-sheet and cash-flow line (what it is, what "good" and "bad" look like, Indian traps like other income, CWIP, capitalised interest, contingent liabilities); Ind AS specifics (115 revenue, 116 leases, deferred tax); standalone vs consolidated reconciliation | P1 |
| A2 | — (no file) | **Accounting basics**: accrual vs cash, double entry, the accounting equation, matching, depreciation methods, inventory valuation, provisions, EPS dilution, goodwill/impairment | P1 |
| A3 | `03/key-ratios.md` | 5-step DuPont, ROIC and incremental ROIC, cash conversion cycle (CCC), CFO/EBITDA, FCF conversion, capex intensity, fixed-asset turnover, Altman/Piotroski scores, growth-quality ratios | P1 |
| A4 | `03/valuation-methods.md` | CAPM and WACC with Indian inputs (risk-free = 10Y G-sec, ERP ranges, beta, cost of debt after tax), terminal-value checks, EV/EBITDA bridge to equity value, sensitivity tables, valuation by sector (P/B for banks, EV/EBITDA for cyclicals, P/E for consumer, SOTP for conglomerates), mean-reversion of multiples | P1 |
| A5 | — (only a few lines in `analysis-method.md`) | **Earnings quality and red flags**: accruals ratio, CFO/PAT, Beneish M-score, Altman Z-score, Piotroski F-score, receivable/inventory build-up, auditor issues, related-party flows, pledges — as code-ready checks | P1 |
| A6 | `03/sector-analysis.md` | Only one KPI table. Needs per-sector guides: drivers, KPIs with formulas, valuation method, cycle, red flags, macro sensitivities (banks, NBFC, insurance, IT, FMCG, auto, pharma, metals, oil & gas, cement, capital goods, realty, power, telecom, chemicals, consumer, capital-market firms) | P1 |
| A7 | `01/options.md`, `option-strategies.md` | Pricing intuition and put-call parity arbitrage, binomial model, Greek behaviour by moneyness and time, portfolio Greeks and hedging, IV rank/percentile, skew and term structure, vol crush, expected-move use, OI build-up classification, PCR variants, max-pain limits, strategy-selection matrix (view × IV), adjustments, expiry-day risk, option-selling risk rules | P1 |
| A8 | `01/futures.md` | Fair value and cost of carry with dividends, basis and its signals, rollover % and roll cost, calendar spreads, cash-futures arbitrage, futures OI interpretation, hedging with beta | P1 |
| A9 | `05` indicator files | Each indicator has formula + signals, but no **failure cases / regime fit** table (when RSI, MACD, Bollinger, Supertrend, ADX fail), and no parameter-sensitivity guidance | P2 |
| A10 | `05/support-resistance-trend-volume.md`, `chart-types…` | **Price action** as code (swing-point algorithm, HH/HL rules, range detection, breakout/false-breakout, inside/outside bars, NR7, opening range, gap rules) | P1 |
| A11 | `05/indicators-volatility-volume.md` | Volume profile only a paragraph; no Market Profile (TPO, value area algorithm, initial balance, day types), anchored VWAP, VWAP bands | P2 |
| A12 | `05/risk-management-position-sizing.md` | Good on sizing/metrics; missing **portfolio allocation** (asset allocation, correlation, rebalancing, risk parity, sector/factor limits), **trade management** (scaling in/out, trailing, pyramiding, time stops, break-even rules), risk of ruin formula | P1 |
| A13 | `08/behavioural-finance.md` | Biases listed, but no **trading psychology** (discipline, process vs outcome, journaling, tilt and loss limits, routines, rules for AI to protect users from themselves) | P2 |
| A14 | `01/order-types.md`, `05/order-flow.md` | **Microstructure**: bid-ask spread measures, impact cost (NSE definition), slippage model for backtests, tick size, freeze quantity, liquidity filters, iceberg orders, auction mechanics | P1 |
| A15 | `01/taxes-and-costs.md` | F&O/intraday as business income in depth (turnover, set-off, carry-forward, ITR-3, tax audit 44AB, presumptive 44AD, advance tax), dividend/buyback tax, cost break-even per strategy style (intraday vs swing vs options) | P1 |
| A16 | `01/corporate-actions.md` | Price-adjustment formulas for back-adjusting OHLC data (split, bonus, rights, special dividend), F&O contract adjustment, event-study evidence on reactions | P1 |
| A17 | `03/quarterly-results.md` | **Results-season playbook**: earnings surprise, SUE, post-earnings drift, gap behaviour, IV crush around results, guidance and management commentary scoring | P2 |
| A18 | `02/rbi-and-macro.md` | Only RBI table + calendar. GDP, inflation, rates, fiscal, cycles and their sector links need their own files | P1 |
| A19 | `05/evidence-and-backtesting.md` | Strong on biases; missing **statistics basics** (returns, log returns, distributions, fat tails, correlation, beta, regression, t-test, bootstrap), **robustness** (walk-forward, Monte Carlo, parameter stability, deflated Sharpe), metric thresholds | P1 |
| A20 | `07/commodity-derivatives.md`, `11-commodities/*` | Commodities trading rules (contract math, margin, expiry/delivery, seasonality, MCX sessions incl. US-hours) exist in parts; no **commodity recommendation playbook** (entry/SL/target/sizing for MCX) | P2 |

## B. Missing topics

| # | Topic | Why an AI needs it | Priority |
|---|---|---|---|
| B1 | **Economics & macro** — GDP/GVA, inflation (CPI/WPI/core), interest rates and yield curve, RBI policy transmission and liquidity, fiscal policy and Union Budget, business and credit cycles, external sector (CAD, BoP, FX reserves, INR) | Regime filter for every equity recommendation; sector tilts | P1 |
| B2 | **Macro → sector impact matrix** (code-ready mapping) | Turns macro data into sector over/underweights | P1 |
| B3 | **Derivatives in depth** — futures pricing & basis, option pricing models, Greeks, implied volatility, OI & option-chain analysis, option-trading playbook (buying vs selling) | Needed for any F&O recommendation | P1 |
| B4 | **Sector guides** (8 files) | Stock selection and valuation differ by sector | P1 |
| B5 | **Market microstructure** — order book & liquidity & slippage; auctions, sessions and closing price (incl. new Closing Auction Session); block/bulk deals and special windows | Realistic fills, backtests, intraday logic | P1 |
| B6 | **Events & results season** — event calendar (expiry, index rebalancing, F&O inclusion, MSCI/FTSE, lock-in expiry, QIP/OFS, block deals), results-season playbook, corporate-action price adjustment | Avoid/plan trades around events; data correctness | P1 |
| B7 | **Quant basics** — statistics for markets, strategy evaluation metrics guide (thresholds), robustness testing, factor investing (India) | Validate strategies before they reach users | P1 |
| B8 | **Recommendation playbooks** per style — intraday, swing, positional, long-term investing, options buying, options selling, commodities — with one shared output schema | The actual "brain" spec of the future engine | P1 |
| B9 | **Trading psychology** | Behavioural guard-rails for users and the AI | P2 |
| B10 | **Tax on trading income** (business income, ITR-3, audit, losses) | Net-of-tax expectancy; user reports | P2 |
| B11 | **Technical tools not covered**: Fibonacci (in depth), pivot points (Classic, Camarilla, CPR — widely used in India), Ichimoku, Elliott wave basics, Heikin-Ashi/Renko use | Common Indian retail tools; must be specified even if evidence is weak | P2 |
| B12 | **Market breadth & relative strength** — A/D line, % above 200-DMA, new highs/lows, RS vs Nifty, Mansfield RS, sector rotation (RRG-style) | Regime and stock-selection filters | P1 |
| B13 | **Multi-timeframe analysis** | Aligning entries with higher-timeframe trend | P2 |
| B14 | **Accounting basics** (see A2) | Prerequisite for fundamentals | P1 |
| B15 | **Capital allocation / portfolio construction for investors** (asset allocation, SIP/lump-sum, rebalancing, emergency fund, goal mapping) | Long-term investing recommendations | P2 |

## C. Errors and outdated information found

| # | File | Issue | Fix |
|---|---|---|---|
| C1 | `02/trading-hours-and-sessions.md` | Says NSE closing price = VWAP of last 30 min and post-close 15:40–16:00. **Outdated** for F&O stocks: SEBI circular 16 Jan 2026 introduced a **Closing Auction Session (CAS)**, live from **3 Aug 2026**; SEBI revised it in Oct 2026, new timings from **7 Dec 2026** (CAS 15:30–15:40, stock derivatives till 15:45). | Update file; add microstructure file on auctions |
| C2 | `01/corporate-actions.md` | Says buybacks are taxed as dividend (from 1 Oct 2024). **Outdated**: Budget 2026-27 moved buyback proceeds to **capital gains** for shareholders from **1 Apr 2026**, with a higher effective rate for promoters. | Update file + tax file |
| C3 | `02/rbi-and-macro.md` | No mention that CPI moved to **base 2024=100** (first release 12 Feb 2026) and GDP to **base 2022-23** (27 Feb 2026); old-series history is not directly comparable. FIT target (4% ± 2%) **renewed to March 2031** (gazette 25 Mar 2026). | Add notes + macro files |
| C4 | `01/futures.md`, `fo-rules.md` | Delta-based (futures-equivalent) OI and new MWPL method (SEBI 29 May 2025, phased to Dec 2025) and intraday index-option position limits (Sept 2025 circular) — check coverage; OI-based signals must use the new definition. | Cover in derivatives OI file; cross-link |
| C5 | `README.md` | Index lacks keywords per file (task requirement). | Rewrite index with one-line description + keywords |
| C6 | Several files | Closing-price-based indicators/backtests assume VWAP-close; after CAS, the official close comes from an auction → a data-series break on 3 Aug 2026 for F&O stocks. | Note in microstructure + backtesting files |

No other factual errors were found in the spot checks (STT Apr 2026 rates, LTCG/STCG
rates, repo path, lot sizes, expiry days were already current).

---

## D. Self-improvement check — what each recommendation type needs

For each future recommendation, the AI must output **entry, stop loss, target(s), position
size, max loss (₹), holding period, invalidation, confidence and reason**. The table lists
the knowledge each part needs and whether the base has it today
(✅ enough · ⚠️ partial · ❌ missing).

| Need | Intraday | Swing (2–20 d) | Positional (1–6 m) | Long-term investing | Options buying | Options selling | Commodities (MCX) |
|---|---|---|---|---|---|---|---|
| Universe/liquidity filter | ⚠️ (no impact-cost rule) | ⚠️ | ⚠️ | ✅ screening | ❌ option liquidity (spread, OI) | ❌ | ⚠️ |
| Regime filter (trend/vol/macro/breadth) | ❌ | ❌ breadth | ❌ macro | ❌ cycle/valuation regime | ❌ IV regime | ❌ IV regime | ⚠️ |
| Entry trigger | ⚠️ ORB/VWAP only | ⚠️ | ⚠️ | ✅ valuation | ❌ | ❌ | ⚠️ |
| Stop loss | ✅ | ✅ | ✅ | ❌ thesis-break rules | ❌ premium vs underlying SL | ❌ adjustment/hedge rules | ⚠️ |
| Target / exit | ✅ | ✅ | ⚠️ trailing | ❌ sell rules | ❌ | ❌ | ⚠️ |
| Position size | ✅ | ✅ | ✅ | ❌ allocation/weights | ⚠️ | ⚠️ margin-based | ⚠️ |
| Costs & tax net | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ⚠️ |
| Event risk (results, expiry, policy) | ❌ | ❌ | ❌ | ⚠️ | ❌ IV crush | ❌ gap risk | ⚠️ inventory/OPEC days |
| Validation (backtest, metrics) | ⚠️ | ⚠️ | ⚠️ | ❌ factor evidence | ❌ | ❌ | ❌ |
| Behavioural guard-rails | ❌ | ❌ | ❌ | ⚠️ | ❌ | ❌ | ❌ |

**Additions to the gap list from this check** (all in B8 unless noted):
- D1 One shared **recommendation output schema** (fields, units, validation rules).
- D2 **Regime classifier** spec: trend (index vs 200-DMA, ADX), volatility (India VIX
  percentile, ATR%), breadth, macro (rate cycle, real rate) → allowed strategies per regime.
- D3 **Option-specific exits**: underlying-based vs premium-based SL, time stop before
  theta acceleration, IV-crush rule around events, adjustment rules for short positions.
- D4 **Option liquidity filter**: bid-ask spread %, OI and volume minimums per strike.
- D5 **Long-term sell rules**: thesis break, valuation excess, better opportunity, governance
  red flag; **portfolio weights** and rebalancing.
- D6 **Event filter**: block new swing/option-buy trades into results/policy days unless the
  setup is an event trade.
- D7 **Confidence score** method: combine setup evidence (backtest expectancy), regime fit,
  and confluence — without pretending to be a probability.
- D8 **Commodity specifics**: contract value, margin, tick value, session (incl. US-data
  evenings), rollover, seasonality, inventory-report days.
- D9 **User-protection rules** (psychology): daily loss cap, cool-off after losses, max trades
  per day, no averaging down — enforced by the engine (B9).

---

## E. Target structure (new folders and files)

| Folder | New files |
|---|---|
| `03-fundamental-analysis/` | `accounting-basics.md`, `earnings-quality-red-flags.md`; extend statements, ratios, valuation |
| `05-technical-analysis/` | `price-action.md`, `multi-timeframe-analysis.md`, `volume-and-market-profile.md`, `cpr-ichimoku-elliott-alt-charts.md`, `breadth-and-relative-strength.md`, `indicator-failure-cases.md` |
| `13-economics-macro/` | `growth-and-inflation.md`, `monetary-policy-and-rates.md`, `fiscal-policy-and-budget.md`, `cycles-and-external-sector.md`, `macro-sector-impact-matrix.md` |
| `14-derivatives/` | `futures-pricing-basis-rollover.md`, `option-pricing-models.md`, `option-greeks-in-depth.md`, `implied-volatility.md`, `oi-and-option-chain-analysis.md`, `option-strategy-selection-and-risk.md` |
| `15-sectors/` | `banks-nbfc-insurance.md`, `it-services.md`, `fmcg-consumer-retail.md`, `auto-and-ancillaries.md`, `pharma-healthcare.md`, `metals-energy-chemicals.md`, `infra-capital-goods-cement-realty.md`, `power-telecom-and-services.md` |
| `16-risk-and-portfolio/` | `portfolio-allocation.md`, `trade-management.md`, `risk-of-ruin-and-drawdown-control.md` |
| `17-quant/` | `statistics-for-markets.md`, `strategy-evaluation-metrics.md`, `robustness-testing.md`, `factor-investing-india.md` |
| `18-market-microstructure/` | `liquidity-spread-slippage.md`, `auctions-sessions-closing-price.md`, `block-bulk-and-special-windows.md` |
| `19-events/` | `event-calendar.md`, `results-season-playbook.md`, `corporate-action-adjustments.md` |
| `20-recommendation-playbooks/` | `recommendation-framework.md`, `intraday-playbook.md`, `swing-positional-playbook.md`, `long-term-investing-playbook.md`, `options-playbook.md`, `commodities-playbook.md` |
| `08-behaviour-and-compliance/` | `trading-psychology.md` |
| `01-history-and-basics/` | `trading-income-tax.md` |

Rule against duplication: basics stay where they are (e.g. Black–Scholes formula in
`01/options.md`); new files go deeper and link back instead of repeating.

---

## F. Re-audit loop log
- **Loop 1 (after tasks 37–50):** concept checklist re-run; all P1/P2 items in sections A–D now
  have a file. New gaps found and filled: **data inputs catalogue** for the engine
  (`20-recommendation-playbooks/data-inputs-catalogue.md`) and **mean reversion / pairs trading**
  (`17-quant/mean-reversion-and-pairs.md`). Internal link check: 0 broken links; every new file has
  Summary / Common mistakes / Sources.
- **Loop 2:** re-checked section D row by row. Every recommendation type now has universe, regime,
  entry, stop, target, sizing, cost, event and validation rules. No P1 gaps remain. Open items
  (P2/P3, or facts that need primary-source checks):
  - Our own Indian backtests (PEAD, breakouts, OI signals, VRP, factor premia) — needs OHLC/filings data.
  - Mutual-fund selection metrics in depth (rolling returns, capture ratios, style drift) — P2.
  - Calendar/seasonality anomalies in India (turn-of-month, pre-holiday, Samvat) — P3, test before writing rules.
  - ESG / BRSR (SEBI Business Responsibility and Sustainability Reporting) — P3.
  - [Uncertain] facts: CAS reference-price window and fallback under the 7 Dec 2026 schedule; DSP method
    after CAS; Income-tax Act 2025 section mapping; F&O extraordinary-dividend threshold; CERC 2024–29 ROE;
    live USD/INR, 10Y G-sec and forex reserves; GDP back series.
- **Part 4b (2026-12-05):** closed the P2/P3 items and re-checked [Uncertain] facts on the web.
  - New: `07-other-instruments/mutual-fund-selection.md`, `17-quant/calendar-anomalies-india.md`,
    `03-fundamental-analysis/esg-and-brsr.md`.
  - **Error fixed:** F&O extraordinary-dividend threshold is **2%** (since Jun 2022), not 5%.
  - Updated: expiry final settlement = 15:00–15:30 cash VWAP (Dec 2026 CAS revision); rupee ~93–94/US$,
    reserves ~US$ 705–720 bn, 10Y G-sec ~7.2–7.3% (Nov 2026); tax sections 63 (audit) and 58 (presumptive) confirmed.
  - Still [Uncertain]: CAS reference-price window after 7 Dec 2026; DSP method; speculative/loss-set-off
    section numbers in the Income-tax Act 2025; CERC 2024–29 RoE rates (need primary documents, which the
    web search could not open). Own Indian backtests remain the main gap (needs data + code, outside "Markdown only").

- **Part 7 (2026-12-05):** keyword audit of ~600 topic terms from a 30-part syllabus (ChatGPT
  "Master Blueprint"; topic list only, no facts taken from it) → gaps filled (see PLAN tasks 78–101,
  README "Added in Part 7"). Re-audit: remaining keyword misses are spelling variants of covered topics.
  - **Internal inconsistency fixed:** `02/sebi-overview.md` said Stock Brokers Regulations 1992 "being
    replaced" and MF Regulations 1996; aligned with `brokers/` (SB Regulations 2026) and MF Regulations 2026.
  - Still open / **[Uncertain]**: retail-algo order-rate threshold (10 OPS exchange rule vs broker limit —
    sources differ) and the exact NSE algo standards (kill switch, log retention) — need the NSE circular text;
    current US tariff status on Indian textiles; 2026-27 sugar diversion (zero vs ~1 mt); QIP/preferential
    pricing and SAST thresholds summarised from memory of ICDR/SAST — verify against regulation text;
    a debt-restructuring/IBC case study (e.g. a resolved insolvency) is not yet written;
    YAML front matter for RAG deferred by the user — the ingestion script derives metadata instead
    (see `25-ai-ml/rag-for-financial-knowledge.md`).
- **Part 8 (2026-12-05):** second outline (DeepSeek, 11 modules) checked; ~95% already covered. Added the
  remaining items (see PLAN 102–105). Open: Securities Markets Code 2025 — re-check whether Parliament has
  passed it (last status: committee report 23 Jul 2026).
- **Part 9 (2026-12-05):** closed open items: algo threshold confirmed as NSE standard (10 OPS per client per
  exchange segment, May 2025); US tariff status on Indian goods updated (Feb 2026 framework 18 %, Nov 2026 USTR
  proposal 17 %/25 %, deal unsigned); QIP/preferential pricing re-stated per ICDR with sources; Essar Steel IBC
  case study added. Still [Uncertain]: NSE kill-switch/log-retention specifics (need circular text); 2026-27 sugar
  diversion; Securities Markets Code passage; Essar recovery % (sources differ on claim base).
