# Lessons for Traders and Investors (from crises and cycles)

## Summary
Every crisis in this folder repeats a few patterns: **leverage amplifies losses, fraud
hides in fast-growing "story" stocks, liquidity disappears when needed most, correlations
rise in crashes, regulation follows crises, and patient, unleveraged investors with cash
reserves recover and profit**. Below, lessons are mapped to concrete, code-able rules for
Retcom's future suggestion engine.

## Detailed explanation

| # | Lesson | Seen in | Rule for the engine **[Strategy]** |
|---|---|---|---|
| 1 | Leverage kills | 1929, 2008, Ketan Parekh, IL&FS, China 2015 | Cap leverage; size by stop distance; no averaging down with margin |
| 2 | Earnings must support price | 1992, 2000, K-10 stocks | Flag stocks with price up > 200% in 12m and weak earnings/CFO |
| 3 | Governance > growth | Satyam, IL&FS, DHFL, Yes Bank | Hard governance filters (pledge, auditor, RPT, M-score) |
| 4 | Liquidity vanishes in crises | 1987, 2008, 2018 small caps, 2020 | Liquidity filter; limit small-cap allocation; days-to-exit check |
| 5 | Correlations go to 1 | 2008, 2020 | Portfolio-level stress test: all positions −30% |
| 6 | Policy shocks are often short-lived | 2016 demonetisation, 2004 election | Don't panic sell quality; staggered buying plan |
| 7 | Funding mismatches break lenders | 2008, IL&FS 2018 | ALM and CP-share checks for NBFCs/banks |
| 8 | Regulation changes the game | 1992, 2001, 2024–25 F&O rules | Rules table by effective date; re-validate strategies after rule changes |
| 9 | Crashes create the best opportunities | 2003, 2009, 2020 | Watchlist + cash reserve; increase allocation when valuations are low and VIX falls from a spike |
| 10 | Recovery can take long | 1929 (25 yrs nominal), Nasdaq 2000 (15 yrs), Sensex 2008 (~3 yrs) | Don't assume V-shape; diversify across assets |
| 11 | Retail euphoria marks tops | 1992, 2000, 2008 IPOs, 2021 F&O boom | Sentiment features: IPO subscription, new demat growth, F&O/cash volume ratio |
| 12 | Survive first | All | Daily loss limit, drawdown circuit breaker, max heat |

## Formulas / examples (INR)
**Portfolio stress test (code-ready)**
```
for scenario in [−10%, −20%, −30%, −40%]:
    loss = Σ position_value_i × beta_i × scenario       (equities)
         + futures_notional × scenario                  (direction-signed)
    loss_options via re-pricing at shocked spot and shocked IV (+50% / +100%)
check loss ≤ max_tolerable_loss (e.g., 25% of capital in −30% scenario)
```
Example: ₹10,00,000 portfolio, beta 1.2, scenario −30% → expected loss ≈ **₹3,60,000**
(36%) → exceeds 25% limit → reduce high-beta exposure or hedge with Nifty puts.

**Recovery maths reminder**: −50% needs +100% to recover (see
[risk management](../05-technical-analysis/risk-management-position-sizing.md)).

## How to use it in trading/investing
- Build every rule above into risk checks that run before a suggestion is shown.
- Keep a "crisis playbook": pre-defined actions for VIX > 30, Nifty < 200 DMA,
  market-wide circuit, large FII outflows.

## Common mistakes
- Learning lessons only after losing money in the next crisis.
- Over-fitting to the last crisis (each crisis is different in detail).

## Sources
- This folder: [1929](great-depression-1929.md), [other global crashes](other-global-crashes.md),
  [1992](harshad-mehta-1992.md), [2001](ketan-parekh-2001.md), [2008](global-financial-crisis-2008.md),
  [Satyam](satyam-2009.md), [demonetisation](demonetisation-2016.md), [IL&FS](ilfs-2018.md),
  [COVID](covid-2020.md), [cycles](market-cycles.md)
- Reinhart, C. & Rogoff, K. *This Time Is Different: Eight Centuries of Financial Folly* (2009)
- Kindleberger, C. & Aliber, R. *Manias, Panics, and Crashes* (7th ed., 2015)
- Marks, H. *The Most Important Thing* (2011)
- SEBI — F&O and intraday studies: https://www.sebi.gov.in/reports-and-statistics/research.html
