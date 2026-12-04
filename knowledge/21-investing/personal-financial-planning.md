# Personal Financial Planning — Goals, Emergency Fund, Insurance First, Risk Profiling, Order of Investing

## Summary
Stock investing is one part of a person's money plan. Before money goes into equity, the basics
come first: an **emergency fund**, **adequate insurance** (term life, health), and **no high-interest
debt**. Then each **goal** (education, house, retirement) gets a target amount (inflated to the goal
date), a horizon and an asset mix that fits that horizon. **Risk profiling** has two parts: **risk
tolerance** (how much fall a person can stand emotionally) and **risk capacity** (how much loss their
finances can absorb). The lower of the two sets the equity share. The app uses this to decide what
kind of suggestion fits a user. **[Fact]** Giving personalised advice based on a user's goals and risk
profile is "investment advice" under SEBI IA rules — see [compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md).
Allocation mechanics are in [portfolio allocation](../16-risk-and-portfolio/portfolio-allocation.md).

## Detailed explanation

### 1. Order of priorities **[Strategy — common planning practice]**
1. **Emergency fund**: 6 months of essential expenses (more for single-income or self-employed
   households) in a savings account, liquid or overnight fund, or sweep FD — not in equity.
2. **Insurance**: term life cover (often 10–15× annual income for earners with dependants **[Opinion]**)
   and health insurance for the family; avoid mixing insurance with investment.
3. **Clear expensive debt**: credit cards and personal loans cost more than equity is likely to return.
4. **Goal-based investing** (below), with retirement as a core goal (EPF, PPF, NPS, equity funds).
5. **Trading capital**, if any, only from surplus money the person can afford to lose
   (limits in [portfolio allocation](../16-risk-and-portfolio/portfolio-allocation.md) §8).

### 2. Goal-based planning
| Horizon | Example goals | Typical mix **[Opinion — planning convention]** |
|---|---|---|
| < 3 years | Car, travel, house down payment soon | Mostly debt/liquid funds, FDs; little or no equity |
| 3–7 years | Child's school fees, house in 5 years | Balanced: hybrid funds, 30–60 % equity |
| > 7 years | Retirement, child's higher education | Equity-heavy (60–80 %), glide down as the goal nears |
**Glide path**: move money from equity to debt gradually over the last 2–3 years before a goal so a
crash just before the goal does not ruin it.

### 3. Risk profiling (what to ask and score)
| Factor | Measures |
|---|---|
| Age and horizon | Years to the main goal |
| Income stability, dependants | Capacity to absorb losses |
| Existing assets, debts, emergency fund | Capacity |
| Investment experience | Understanding of volatility |
| Reaction to a 20–30 % fall (scenario question) | Tolerance |
| Stated maximum acceptable drawdown | Tolerance |
```
risk_score = weighted sum of answers (0–100) ; profile = conservative (< 35) | moderate (35–65) | aggressive (> 65)
final_profile = min(tolerance_profile, capacity_profile)        # the lower one governs
```
The score is stored in the user's IPS ([portfolio allocation](../16-risk-and-portfolio/portfolio-allocation.md) §1c)
and re-checked yearly or after life events.

## Formulas / examples (INR)
```
future_goal_cost = today_cost × (1 + inflation) ** years
required_SIP     = future_goal_cost / ( ((1 + i) ** n − 1) / i × (1 + i) )     # i = monthly return, n = months, payment at start
emergency_fund   = monthly_essential_expenses × months_cover
```
Example (computed): a goal costing ₹25 lakh today, 10 years away, 6 % inflation → **₹44.8 lakh** needed.
At an assumed 10 % a year (≈ 0.833 %/month) the SIP needed is about **₹21,700 a month** **[illustrative,
not a forecast; returns are assumptions]**.

## How to use it in trading/investing
- The app asks for emergency-fund and insurance status before showing equity or F&O suggestions, and
  limits F&O content for users without them.
- Long-term suggestions are tied to a goal and horizon; short-horizon goals get no equity ideas.

## Common mistakes
- Investing the emergency fund in stocks.
- Buying endowment/ULIP products as insurance (low cover, high cost).
- Using expected returns that are too high (12–15 % every year) for planning.
- Not moving to debt as a goal approaches.

## Sources
- SEBI investor education — financial planning and risk profiling: https://investor.sebi.gov.in/
- SEBI (Investment Advisers) Regulations, 2013 — risk profiling and suitability: https://www.sebi.gov.in/legal/regulations/
- AMFI — Mutual Funds Sahi Hai (goal planning calculators): https://www.mutualfundssahihai.com/
- NISM Series X-A/X-B (Investment Adviser) workbooks — financial planning syllabus: https://www.nism.ac.in/
- IRDAI — Insurance consumer education (term and health insurance): https://policyholder.gov.in/
