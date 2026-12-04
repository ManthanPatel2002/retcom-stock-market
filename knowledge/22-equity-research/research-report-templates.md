# Equity Research — Investment Thesis, Bull/Base/Bear Scenarios and Report Templates

## Summary
A research report turns analysis into a **decision with conditions**. Every report has the same
core: an **investment thesis** (2–4 testable reasons), **bull / base / bear scenarios** with fair
values and probabilities, the **margin of safety** at the current price, **catalysts** with dates,
**key risks**, **thesis-invalidation conditions** (what would prove us wrong), and **monitoring
metrics** to check every quarter. Different report types (initiation, earnings preview, earnings
review, sector report, comparison, valuation, risk, portfolio review, market outlook) reuse this
core. The step-by-step analysis that feeds the report is in
[company analysis method](../12-company-analysis/analysis-method.md); the machine-readable output is
the recommendation record in [recommendation framework](../20-recommendation-playbooks/recommendation-framework.md) §3.
**[Fact]** Publishing research or recommendations to the public is a SEBI-regulated activity
(Research Analyst Regulations) — see [compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md).

## Detailed explanation

### 1. The core block (every report)
| Field | Rule |
|---|---|
| Thesis | 2–4 points, each **measurable** (e.g. "EBITDA margin rises from 14 % to 17 % by FY28 as the new plant ramps up"), not adjectives |
| Variant perception | What we believe that the market price does not (reverse DCF shows the implied growth) |
| Scenarios | Bear / base / bull: revenue growth, margin, multiple, fair value, probability |
| Expected value | Probability-weighted fair value; upside/downside vs current price |
| Margin of safety | `1 − price / base_fair_value` |
| Catalysts | Dated events: results, capacity start, approval, demerger, index inclusion |
| Risks | Top 3 from [investment risks](../21-investing/investment-risks.md), each with a metric |
| Invalidation | Specific conditions that close the idea (e.g. "two quarters of margin < 12 %", "promoter pledge > 10 %") |
| Monitoring metrics | 3–5 KPIs checked each quarter |
| Data timestamp & sources | Price date/time, filing references, version of every model input |
| Disclosures | Not advice / RA disclosures; conflicts of interest |

### 2. Report types
| Type | When | Extra sections beyond the core |
|---|---|---|
| **Initiation** | First coverage of a company | Business model, industry and moat, 10-yr financial history, management and governance, full valuation (DCF + relative), sensitivity table |
| **Earnings preview** | 1–2 weeks before results | Consensus vs our estimates, key lines to watch, option-implied move ([IV](../14-derivatives/implied-volatility.md)), what would change the view |
| **Earnings review** | Within 1–2 days after results | Actual vs estimate vs consensus (beat/miss on adjusted numbers), guidance, management commentary, estimate changes, thesis status (intact / weakened / broken) — see [quarterly results](../03-fundamental-analysis/quarterly-results.md) |
| **Sector report** | Periodic | Demand drivers, cycle position, KPI table for peers, preferred names and why, sector risks — use [sector guides](../15-sectors/) |
| **Stock comparison** | User asks "A or B?" | Side-by-side KPIs, valuation, risk, scenario EVs; no forced winner if data is unclear |
| **Valuation report** | Price moved a lot or event (M&A, open offer) | Methods, inputs, sensitivity, fair-value range |
| **Risk assessment** | Before a large position or after a red flag | Red-flag checklist, stress test, liquidity, governance |
| **Portfolio review** | Monthly/quarterly per user | Allocation vs IPS, attribution, concentration, thesis status of each holding, tax impact of changes |
| **Market outlook** | Weekly/monthly | Regime ([framework](../20-recommendation-playbooks/recommendation-framework.md) §2), breadth, valuation bands, macro calendar, flows |

### 3. Writing rules **[Strategy]**
- Separate **facts** (with source), **estimates** (ours, labelled), and **opinions**.
- Always give a **range**, never a single-point target alone.
- State the price and timestamp used; recompute upside on every view.
- Say "insufficient data" instead of guessing.
- An AI-written report must cite sources for every number and must not present model predictions as
  market quotes (see [AI and RAG](../25-ai-ml/rag-for-financial-knowledge.md)).

## Formulas / examples (INR)
```
expected_value   = Σ_s p_s × fair_value_s           # Σ p_s = 1
expected_return  = expected_value / price − 1
margin_of_safety = 1 − price / base_fair_value       # negative → price above base value
reward_to_risk   = (base_fair_value − price) / (price − bear_fair_value)    # undefined if price ≤ bear value
```
Example (illustrative, computed): price ₹800; bear ₹650 (25 %), base ₹900 (50 %), bull ₹1,200 (25 %) →
expected value **₹912.5**, expected return **+14.1 %**, margin of safety vs base **11.1 %**, base-case
reward-to-risk **0.67** (₹100 up vs ₹150 down) — the skew depends on the bull case; a cautious report
says so.

## How to use it in trading/investing
- Long-term ideas in the app use the initiation + review cycle; each quarter the thesis status
  is re-graded and the suggestion is kept, reduced or closed.
- Swing/positional ideas use a shortened core: setup, catalyst, invalidation (stop), target, risks.

## Common mistakes
- Thesis that cannot be checked ("strong brand, good management").
- Bull case built from management's guidance without discount.
- Ignoring the bear case probability because it is uncomfortable.
- Never updating after results (anchoring on the initiation).

## Sources
- CFA Institute — Equity research report essentials (Research Challenge guidelines): https://www.cfainstitute.org/
- SEBI (Research Analysts) Regulations, 2014 — disclosures in research reports: https://www.sebi.gov.in/legal/regulations/
- Mauboussin, M. & Rappaport, A. *Expectations Investing* (2001/2021) — reverse DCF, variant perception.
- Damodaran, A. *Narrative and Numbers* (2017) — linking story to valuation scenarios.
