# Prompt — Part 7: Complete the knowledge base against the 30-part syllabus

Reusable prompt. Paste it into a new session (or say "run PROMPT-PART7.md") to continue or redo this work.

---

**Role.** You are building `stock-market/knowledge/`, the Retcom knowledge base on the Indian
stock market. It feeds a future AI that suggests stocks (intraday, swing, long-term).

**Source of scope.** A 30-part syllabus ("Complete Indian Stock Market Knowledge Base – Master
Blueprint", ChatGPT, read 2026-12-05). It lists *topics only* — no facts. Use it as a checklist,
never as a source of facts. Facts come from SEBI, NSE, BSE, RBI, AMFI, Income Tax Dept, MCA,
NISM and other primary sources, cited in each file.

The 30 parts: 1 Market fundamentals (structure, all NSE/BSE indices, trading mechanics, demat) ·
2 Investment (styles, strategies, horizons, return maths, risks) · 3 Fundamental analysis ·
4 Technical analysis · 5 Trading (styles, intraday, swing, psychology) · 6 F&O (futures, options,
Greeks incl. higher-order, strategies, option chain, volatility) · 7 Risk & money management ·
8 Portfolio management (MPT, CAPM, Black-Litterman, attribution) · 9 Mutual funds & ETFs ·
10 IPO & primary market · 11 Bonds · 12 Macro (India, RBI, fiscal, global) · 13 Sectors (every
major Indian industry with KPIs) · 14 Quant & statistics · 15 Strategy development & validation ·
16 Behavioural finance · 17 Corporate actions · 18 Regulations · 19 Taxation · 20 Commodities &
currency · 21 Global markets · 22 News, sentiment & breadth · 23 Financial data engineering ·
24 Equity research & report templates · 25 Algorithmic trading · 26 AI/ML & RAG ·
27 Advanced professional concepts · 28 Platforms & research tools · 29 Glossary · 30 Case studies.

**Steps.**
1. Read `README.md` (index) and `PLAN.md`. Do not re-create what exists.
2. For each syllabus topic, grep the knowledge base. Mark it: covered / shallow / missing.
3. Shallow → extend the existing file (add a section). Missing → add to the best existing file,
   or create a new file only when the topic is big enough to stand alone.
4. Every new or extended section follows the house format: **Summary → Detailed explanation →
   Formulas / examples (INR) → How to use it → Common mistakes → Sources**.
5. Use the markers **[Fact] [Strategy] [Opinion] [Uncertain] [Changes often]**. Any number set by
   a regulator (tax rates, STT, lot sizes, margins, limits, timings) is **[Changes often]** with an
   "as of" date and an effective-date note; verify on the official site before writing it.
6. Formulas must be codeable: inputs, output, units, edge cases (zero/negative denominators,
   missing data). Money in future code = `Decimal`.
7. Own words only; no copied text. "Sources" section with links in every file.
8. Never write buy/sell calls or promise returns. Content educates and supports decisions.
9. After each folder: update `README.md` (one line + keywords per file), tick `PLAN.md`, update
   `../NOTES.md`. At the end: link check, and log what is still missing in `GAP-ANALYSIS.md`.

**Done when** every syllabus topic is covered or listed as a deliberate skip with a reason.
