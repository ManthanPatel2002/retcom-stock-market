# US Parity Map — every India topic and its US equivalent

## Summary
This map lists every topic in the Indian knowledge base ([README](../README.md)) and the file that
covers the same topic for the **US market**. It is the checklist for Part 10 (US market) in
[PLAN.md](../PLAN.md). Built 2026-12-06.

Status values:
- **exists**: an existing file already covers the US side well enough, or the topic is universal (same maths everywhere) and needs no US file.
- **partial**: some US coverage existed before Part 10. The new US file extends it.
- **missing**: no US coverage before Part 10. A new file was planned.
- **n/a**: India-only topic with no meaningful US equivalent, or not needed for an Indian investor. The reason is given.

The "Covered by" column shows where the topic now lives after Part 10. All files below `us/` are new.

## A. India topic → US topic

### 01 — History and market basics
| India topic (file) | US topic | Status before | Covered by |
|---|---|---|---|
| Corporate actions | US dividends (declaration/ex/record/pay dates), splits, buybacks, spin-offs | partial | [filings-and-fundamentals](filings-and-fundamentals.md) §buybacks/dividends; universal parts in [corporate-actions](../01-history-and-basics/corporate-actions.md) |
| Equity vs derivatives | US cash equities vs listed options/futures | partial | [options-us](options-us.md), [futures-flow-and-gamma](futures-flow-and-gamma.md) |
| Futures | CME equity-index futures (ES, NQ, RTY, YM), micros | missing | [futures-flow-and-gamma](futures-flow-and-gamma.md) |
| Global market history | NYSE 1792 → today | exists | [global-market-history](../01-history-and-basics/global-market-history.md) + [history-and-crashes](history-and-crashes.md) |
| Indian market history | US market history (last ~100 years) | partial ([us-market](../10-global-markets/us-market.md) table) | [history-and-crashes](history-and-crashes.md) |
| Market infrastructure (exchanges, depositories, clearing) | Exchanges, SEC/FINRA/CFTC, DTCC/NSCC/DTC, OCC, SIPC | partial | [market-structure-and-regulation](market-structure-and-regulation.md) |
| Option strategies | Same payoffs; US-specific: early assignment, dividends, 100-share multiplier | exists (universal) | [option-strategies](../01-history-and-basics/option-strategies.md) + [options-us](options-us.md) |
| Options basics | US options (American/European, PM/AM settlement, weeklies, 0DTE) | partial | [options-us](options-us.md) |
| Order types and products | US order types (market, limit, stop, stop-limit, MOO/MOC, TIF, extended-hours limit only), fractional shares | missing | [market-structure-and-regulation](market-structure-and-regulation.md) §order types |
| Segments and indices | US indices and ETFs | partial | [indices-and-etfs](indices-and-etfs.md) |
| Taxes and costs | Costs of US trading (commission-free, SEC fee, FINRA TAF, FX spread) and tax for an Indian resident | partial | [investing-from-india](investing-from-india.md), [market-structure-and-regulation](market-structure-and-regulation.md) §costs |
| Trading income tax (intraday/F&O, India) | Tax on US trades for an Indian resident (capital gains vs business income) | missing | [investing-from-india](investing-from-india.md) §tax |

### 02 — Official sources
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Circuit limits and surveillance (MWCB, price bands, ASM/GSM) | MWCB (7/13/20%), LULD, regulatory halts, SSR (Rule 201) | partial | [circuit-breakers-and-halts](circuit-breakers-and-halts.md) |
| F&O rules (SEBI 2024–25) | US options/futures rules (OCC, position limits, PDT replaced by intraday margin) | missing | [options-us](options-us.md), [accounts-margin-shorting-settlement](accounts-margin-shorting-settlement.md) |
| Investor education | SEC Investor.gov, FINRA BrokerCheck, SIPC | missing | [market-structure-and-regulation](market-structure-and-regulation.md) §sources |
| Margin rules | Reg T, FINRA 4210, portfolio margin, intraday margin (2026) | partial | [accounts-margin-shorting-settlement](accounts-margin-shorting-settlement.md) |
| NSE/BSE overview | NYSE, Nasdaq, Cboe, IEX, MEMX, LTSE, TXSE, 24X: what each publishes | partial | [market-structure-and-regulation](market-structure-and-regulation.md) |
| RBI and macro | Fed, FOMC, Treasury curve, US macro data | partial | [economic-calendar](../news/economic-calendar.md), [global-factors-india](../10-global-markets/global-factors-india.md), [monetary-policy-and-rates](../13-economics-macro/monetary-policy-and-rates.md). **Gap:** a full "US macro and Fed" file (see §C) |
| Rules data spec | Same spec, US rule rows (MWCB %, LULD tiers, margin %, fees) | partial | [rules-data-spec](../02-official-sources/rules-data-spec.md) (universal); US values in [circuit-breakers-and-halts](circuit-breakers-and-halts.md), [accounts-margin-shorting-settlement](accounts-margin-shorting-settlement.md) |
| SEBI overview | SEC, FINRA, CFTC, NFA, state regulators; key laws (1933/1934 Acts, SOX, Dodd-Frank, Reg NMS, Reg SHO, Reg BI) | partial | [market-structure-and-regulation](market-structure-and-regulation.md) |
| Trading hours and sessions | Pre-market, regular, after-hours, overnight (from Dec 2026); ET↔IST with DST; holidays | partial | [hours-holidays-calendar](hours-holidays-calendar.md) |

### 03 — Fundamental analysis
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Accounting basics (Ind AS) | US GAAP vs Ind AS differences | missing | [filings-and-fundamentals](filings-and-fundamentals.md) §GAAP vs Ind AS |
| Break-even analysis | Universal | exists | [break-even-analysis](../03-fundamental-analysis/break-even-analysis.md) |
| Earnings quality / red flags | US: non-GAAP adjustments, SBC, restatements, Item 9A material weakness, auditor change 8-K | partial | [filings-and-fundamentals](filings-and-fundamentals.md) §red flags |
| ESG and BRSR | US: SEC climate rule (litigation, not enforced), proxy votes | missing | [filings-and-fundamentals](filings-and-fundamentals.md) §proxy (short); full ESG = gap, low priority |
| Financial statements | 10-K/10-Q statements, XBRL tags | partial | [filings-and-fundamentals](filings-and-fundamentals.md) |
| Key ratios | Universal; US: SBC-adjusted FCF, buyback yield, shareholder yield | partial | [filings-and-fundamentals](filings-and-fundamentals.md) §formulas |
| Management quality | Proxy (DEF 14A), insider Form 4, dual-class shares | missing | [filings-and-fundamentals](filings-and-fundamentals.md) |
| Moat | Universal | exists | [moat](../03-fundamental-analysis/moat.md) |
| Quarterly results | US earnings season, guidance, consensus, beats/misses, 8-K Item 2.02 | partial | [filings-and-fundamentals](filings-and-fundamentals.md) §earnings season |
| Screening checklist | Same method; US data fields (EDGAR XBRL) | partial | [filings-and-fundamentals](filings-and-fundamentals.md), [free-data-sources](free-data-sources.md) |
| Sector analysis | GICS 11 sectors, sector SPDRs | partial | [indices-and-etfs](indices-and-etfs.md) §sectors |
| Valuation methods | Universal; US cost of equity (US 10Y + ERP) | partial | [filings-and-fundamentals](filings-and-fundamentals.md) §valuation inputs |

### 04 — Legendary investors
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Indian investors (Jhunjhunwala, Kedia, Damanis, Porinju, others) | US greats: Graham, Buffett, Munger, Fisher, Lynch, Bogle, Soros, Druckenmiller, Dalio | exists | [global-greats](../04-legendary-investors/global-greats.md), [global-macro-contrarian-index](../04-legendary-investors/global-macro-contrarian-index.md) |
| Common principles | Universal | exists | [common-principles](../04-legendary-investors/common-principles.md) |

### 05 — Technical analysis
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Indicators, patterns, candles, S/R, MTF, SMC, price action, stops, sizing, Fibonacci/Ichimoku/Elliott, chart types, strategy comparison (15 files) | Same maths everywhere | exists (universal) | files in [05-technical-analysis](../05-technical-analysis/) |
| Breadth and relative strength | US breadth (NYSE A/D, % above 200-DMA, new highs/lows, equal- vs cap-weight) | partial | [technical-analysis-us](technical-analysis-us.md) §breadth |
| Evidence and backtesting | US evidence base (most studies are US data) | exists | [evidence-and-backtesting](../05-technical-analysis/evidence-and-backtesting.md); US caveats in [technical-analysis-us](technical-analysis-us.md) |
| Indicator failure cases | US: pre/post-market bars, gaps, OPEX pinning | partial | [technical-analysis-us](technical-analysis-us.md) |
| Order flow | US: tape (time & sales), Level 2 fragmented across venues, dark prints, options flow | partial | [technical-analysis-us](technical-analysis-us.md), [futures-flow-and-gamma](futures-flow-and-gamma.md) |
| Trading setups (intraday/swing/positional) | US: opening range, gap-and-go, earnings gaps, OPEX week | missing | [technical-analysis-us](technical-analysis-us.md) |
| Volume and market profile | US: VWAP use, closing-auction volume share | partial | [technical-analysis-us](technical-analysis-us.md) |

### 06 — Crises and cycles
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| 1929, GFC 2008, COVID 2020, other global crashes | US crashes 1929 → 2026 with India reaction | partial | [history-and-crashes](history-and-crashes.md) (links to existing files) |
| Indian scams (Harshad Mehta, Ketan Parekh, Satyam), demonetisation, IL&FS | US scandals: Enron, WorldCom, Madoff, GameStop 2021, SVB 2023 | missing | [history-and-crashes](history-and-crashes.md) §scandals and stress events |
| Market cycles, lessons | Universal | exists | [market-cycles](../06-crises-and-cycles/market-cycles.md), [lessons](../06-crises-and-cycles/lessons.md) |
| IPO cycles and sector rotations (India) | US IPO cycles (1999, 2020–21 SPACs, 2026 mega-IPOs), US sector rotation | missing | [history-and-crashes](history-and-crashes.md), [technical-analysis-us](technical-analysis-us.md) §sector rotation |

### 07 — Other instruments
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Bonds and G-secs | US Treasuries (curve, 10Y as global anchor) | partial | [monetary-policy-and-rates](../13-economics-macro/monetary-policy-and-rates.md), [global-factors-india](../10-global-markets/global-factors-india.md); full Treasury file = gap (§C) |
| Commodity derivatives | CME/COMEX/NYMEX | exists | [11-commodities](../11-commodities/), [commodity-derivatives](../07-other-instruments/commodity-derivatives.md) |
| Currency derivatives | USD/INR; DXY | exists | [currency-derivatives](../07-other-instruments/currency-derivatives.md) |
| IPO analysis | US IPO process (S-1, quiet period, lock-up 180 days), SPACs, direct listings | missing | [filings-and-fundamentals](filings-and-fundamentals.md) §IPOs |
| Mutual funds and ETFs; MF selection | US ETFs (SPY, QQQ, IWM, sector SPDRs), creation/redemption, expense ratios | partial | [indices-and-etfs](indices-and-etfs.md) |

### 08 — Behaviour and compliance
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Behavioural finance, trading psychology | Universal | exists | [08-behaviour-and-compliance](../08-behaviour-and-compliance/) |
| SEBI RA/IA compliance for our app | Suggesting US stocks to Indian users: SEBI RA rules still apply in India; US SEC/state adviser rules apply only if we serve US persons | partial | [investing-from-india](investing-from-india.md) §compliance note; confirm with counsel before public launch |

### 09–11 — Global traders, global markets, commodities
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Global traders (O'Neil, Minervini, Livermore, Simons…) | Mostly US traders already | exists | [09-global-traders](../09-global-traders/) |
| US market overview | US market | exists (overview) | [us-market](../10-global-markets/us-market.md) (now links to `us/`) |
| Global factors → India | US → India transmission | exists | [global-factors-india](../10-global-markets/global-factors-india.md) + [INDIA-VS-US](INDIA-VS-US.md) §transmission |
| Market snapshot 2026 | US levels | exists | [market-snapshot-2026](../10-global-markets/market-snapshot-2026.md) + [history-and-crashes](history-and-crashes.md) §2026 |
| Commodities (6 files) | Mostly priced in US markets | exists | [11-commodities](../11-commodities/) |

### 12 — Company analysis
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Analysis method | Same method; US filing map | exists + partial | [analysis-method](../12-company-analysis/analysis-method.md) + [filings-and-fundamentals](filings-and-fundamentals.md) |
| 10 Indian case studies | 15–20 US case studies | partial (6 US in global file: Apple, Microsoft, Alphabet, Amazon, Nvidia, Coca-Cola) | [case-studies-global](../12-company-analysis/case-studies-global.md) + [case-studies-us](case-studies-us.md) (11 more → 17 US companies) |
| Case-study data spec | EDGAR companyfacts fetch | partial | [case-study-data-spec](../12-company-analysis/case-study-data-spec.md) + [free-data-sources](free-data-sources.md) |
| Trading case studies | US: GameStop squeeze, Volmageddon 2018, earnings IV crush | partial | [history-and-crashes](history-and-crashes.md), [options-us](options-us.md) |

### 13 — Economics and macro
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Growth and inflation; monetary policy; fiscal; cycles; macro→sector matrix | US GDP/CPI/PCE/NFP, Fed, debt ceiling, US cycle | partial | [economic-calendar](../news/economic-calendar.md), [monetary-policy-and-rates](../13-economics-macro/monetary-policy-and-rates.md), [global-factors-india](../10-global-markets/global-factors-india.md). **Gap:** dedicated US macro file (§C) |

### 14 — Derivatives in depth
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Futures pricing/basis/rollover | ES/NQ fair value, quarterly roll, basis | missing | [futures-flow-and-gamma](futures-flow-and-gamma.md) |
| Implied volatility, India VIX | VIX, VIX futures term structure, VVIX, skew | partial | [indices-and-etfs](indices-and-etfs.md) §VIX, [options-us](options-us.md) |
| OI and option chain (PCR, max pain) | US: OI published by OCC next morning; GEX, options flow, unusual activity | missing | [futures-flow-and-gamma](futures-flow-and-gamma.md) |
| Greeks, pricing models | Universal (American early exercise noted) | exists | [option-greeks-in-depth](../14-derivatives/option-greeks-in-depth.md), [option-pricing-models](../14-derivatives/option-pricing-models.md) |
| Option strategy selection | US specifics: assignment, PM/AM settlement, tax | partial | [options-us](options-us.md) |

### 15 — Sectors
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| 12 Indian sector guides | GICS sectors, sector ETFs, mega-cap concentration | missing | [indices-and-etfs](indices-and-etfs.md) §GICS sectors; sector-by-sector US guides = gap (§C), low priority because case studies cover the leaders |

### 16–17 — Risk, portfolio, quant
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Portfolio allocation, trade management, risk of ruin | Universal; add FX risk for Indian holders | exists | [16-risk-and-portfolio](../16-risk-and-portfolio/) + [investing-from-india](investing-from-india.md) §currency risk |
| Statistics, metrics, robustness, mean reversion | Universal | exists | [17-quant](../17-quant/) |
| Factor investing India | US factors (Fama-French data library is US) | partial | [free-data-sources](free-data-sources.md) (Ken French library); [factor-investing-india](../17-quant/factor-investing-india.md) cites US evidence |
| Calendar anomalies India | US: turn-of-month, January effect, pre-holiday, OPEX week, Santa rally | missing | [technical-analysis-us](technical-analysis-us.md) §seasonality |

### 18–19 — Microstructure and events
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Call auctions, closing price | US opening/closing crosses (NYSE, Nasdaq), MOC imbalances | missing | [market-structure-and-regulation](market-structure-and-regulation.md) §auctions |
| Block/bulk deals, special windows | US: block trades, dark pools, 13D/13G, ATS | missing | [market-structure-and-regulation](market-structure-and-regulation.md) |
| Liquidity, spread, slippage | US: NBBO, sub-penny, PFOF price improvement | missing | [market-structure-and-regulation](market-structure-and-regulation.md) |
| Event calendar; results-season playbook; CA adjustments | US earnings season, OPEX, index rebalances, Russell recon | partial | [hours-holidays-calendar](hours-holidays-calendar.md), [filings-and-fundamentals](filings-and-fundamentals.md) |

### 20 — Recommendation playbooks
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Framework, intraday, swing, long-term, options, commodities, data inputs | US-market adaptation of each playbook | missing | Inputs and differences documented in [INDIA-VS-US](INDIA-VS-US.md) §"what the advisor must change"; **US playbooks themselves = gap (§C)** — need US backtests first |

### 21–27 — Investing, research, data, algo, AI, advanced, platforms
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Investing styles, return maths, risks, personal planning | Universal; INR returns of USD assets | exists | [21-investing](../21-investing/) + [investing-from-india](investing-from-india.md) |
| Equity research templates | Universal | exists | [research-report-templates](../22-equity-research/research-report-templates.md) |
| Data engineering | US calendars, ET timezone, adjusted prices, CUSIP/CIK | partial | [free-data-sources](free-data-sources.md), [hours-holidays-calendar](hours-holidays-calendar.md) |
| SEBI retail algo framework | US: no retail-algo approval regime; broker APIs (Alpaca, IBKR, Schwab), SEC 15c3-5 market-access rule | missing | [market-structure-and-regulation](market-structure-and-regulation.md) §algos |
| Execution/backtest infra, ML, RAG | Universal | exists | [24-algo-trading](../24-algo-trading/), [25-ai-ml](../25-ai-ml/) |
| Market efficiency, tail risk | Universal (mostly US evidence) | exists | [26-advanced-concepts](../26-advanced-concepts/) |
| Research platforms | US: EDGAR, FRED, company IR, Investor.gov | partial | [free-data-sources](free-data-sources.md) |

### Brokers (Part 5) and News (Part 6)
| India topic | US topic | Status before | Covered by |
|---|---|---|---|
| Ecosystem, account opening, funds/ledger, order lifecycle, F&O on brokers, data/charts, tech, revenue, regulation (10 files) | US: broker-dealer, clearing firm, PFOF, SIPC, NBBO routing, account types | missing | [market-structure-and-regulation](market-structure-and-regulation.md), [accounts-margin-shorting-settlement](accounts-margin-shorting-settlement.md); account opening from India in [investing-from-india](investing-from-india.md). A full US broker tech deep-dive = n/a (we will not build a US broker) |
| News sources, primary sources, economic calendar, impact playbook, news-check workflow | US news and calendar | exists | [news/](../news/) (US already covered in Part 6) |
| Glossary | US terms | partial | [GLOSSARY](../GLOSSARY.md) (universal) + definitions inside each `us/` file |

## B. US-only topics the advisor needs (self-improvement check, task 2)
No Indian equivalent, or very different in India. All added in Part 10.

| US-only topic | Why the advisor needs it | Covered by |
|---|---|---|
| Pattern Day Trader rule and its 2026 replacement (intraday margin) | Decides whether a US user can day-trade a small account | [accounts-margin-shorting-settlement](accounts-margin-shorting-settlement.md) |
| 0DTE options | ~60% of SPX volume; drives intraday index behaviour | [options-us](options-us.md), [futures-flow-and-gamma](futures-flow-and-gamma.md) |
| Payment for order flow (PFOF), NBBO, Reg NMS, dark pools | Explains "free" trading, fill quality, why volume is fragmented | [market-structure-and-regulation](market-structure-and-regulation.md) |
| OPEX, quad witching, dealer gamma (GEX), vanna/charm, pinning | Explains index pins and volatility around the 3rd Friday | [futures-flow-and-gamma](futures-flow-and-gamma.md), [technical-analysis-us](technical-analysis-us.md) |
| Extended hours and overnight session (from 6 Dec 2026) | New price discovery while India is open | [hours-holidays-calendar](hours-holidays-calendar.md) |
| LULD single-stock pauses, Rule 201 short-sale restriction | No price bands on US stocks; pauses instead | [circuit-breakers-and-halts](circuit-breakers-and-halts.md) |
| Early assignment of American-style options, ex-dividend assignment risk | Indian stock options are European and cash/physical at expiry only | [options-us](options-us.md) |
| Wash-sale rule (US taxpayers only) | Not for Indian residents — noted so the advisor does not apply it wrongly | [investing-from-india](investing-from-india.md) §tax |
| US estate tax on US-situs assets for non-residents ($60,000) | Large hidden risk for Indian holders | [investing-from-india](investing-from-india.md) |
| Index inclusion effects (S&P 500 adds, Russell recon now twice a year) | Predictable flows | [indices-and-etfs](indices-and-etfs.md) |
| 13F, Form 4, 13D/G, short-interest reports | Free "smart money" and insider data | [filings-and-fundamentals](filings-and-fundamentals.md) |
| Non-GAAP earnings, stock-based compensation | Big gap between "adjusted" and real profit in US tech | [filings-and-fundamentals](filings-and-fundamentals.md) |
| Meme stocks and retail options flow (GameStop 2021) | Short-squeeze risk | [history-and-crashes](history-and-crashes.md) |
| Daylight saving time shifts (ET vs IST) | Session times in IST move twice a year | [hours-holidays-calendar](hours-holidays-calendar.md) |
| VIX complex (VIX futures, term structure, inverse-vol products, Volmageddon 2018) | Regime signal for both markets | [indices-and-etfs](indices-and-etfs.md), [history-and-crashes](history-and-crashes.md) |
| Leveraged and inverse ETFs (daily reset decay) | Common retail mistake | [indices-and-etfs](indices-and-etfs.md) |

## C. Remaining gaps after Part 10 (explained)
| Gap | Why not done now | Suggested next step |
|---|---|---|
| Dedicated "US macro, Fed and Treasury curve" file | US macro is already spread over news/economic-calendar, 13-economics-macro and global-factors-india; not in this prompt's task list | Part 11: one file `us/us-macro-fed-treasuries.md` |
| US sector guides (11 GICS sectors in depth) | Large; the case studies cover the sector leaders | Add when the advisor starts US sector rotation |
| US recommendation playbooks (intraday/swing/long-term/options) | Rules must come from our own US backtests, not invented | After the US data sync exists: backtest, then write playbooks |
| US ESG/proxy depth | Low priority for current strategies | Later |
| Full 10-year annual series per case-study company | Bulk data is fetched by code, not stored in Markdown (user decision) | Use EDGAR companyfacts per [free-data-sources](free-data-sources.md) |
