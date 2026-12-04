# Investment Styles and Strategies — Value, Growth, GARP, Quality, Dividend, Momentum, Contrarian, Core-Satellite, SIP/STP/SWP

## Summary
An **investment style** is the rule a long-term investor uses to choose stocks: **value** (cheap
vs intrinsic value), **growth** (fast earnings growth), **GARP** (growth at a reasonable price),
**quality** (high, durable returns on capital), **dividend/income**, **momentum** (recent winners),
**contrarian** (out-of-favour), **defensive**, **cyclical**, **thematic/sector**, and
**index/passive**. Each style wins in some market regimes and loses in others. **Investment
strategies** are how capital is deployed: buy-and-hold, SIP, STP, SWP, lump sum, value averaging,
buy on dips, core-satellite, rebalancing, special situations. **Investing vs trading**: investors
buy part-ownership of businesses for years and return comes mostly from earnings growth and
dividends; traders seek price moves over minutes to weeks. **[Fact]** Not investment advice.

## Detailed explanation

### 1. Styles (definition → typical screen → when it struggles)
| Style | Core idea | Typical screen (code-ready, point-in-time data) **[Strategy]** | Struggles when |
|---|---|---|---|
| **Value** | Price below intrinsic value; margin of safety (Graham) | Low P/E, P/B or EV/EBITDA vs sector and own 10-yr history; positive FCF; D/E < 1 | Long growth-led bull markets; value traps |
| **Deep value** | Very cheap, often troubled | P/B < 1, EV < net cash + assets | Business keeps shrinking |
| **Growth** | Earnings growing fast for years | 3-yr revenue & EPS CAGR > 20 %, ROE > 15 % | Rates rise; growth slows (de-rating) |
| **GARP** | Growth, but not at any price (Lynch) | PEG < 1–1.5, EPS growth 15–25 %, ROCE > 15 % | Very expensive markets |
| **Quality / compounder** | High ROCE for long, reinvestment runway, clean governance | ROCE > 20 % for 7–10 yrs, low debt, CFO/PAT > 0.8 | Junk rallies; expensive entry lowers returns |
| **Dividend / income** | Steady cash payouts | Dividend yield > 10-yr G-sec × 0.5, payout 30–70 %, 5+ yrs of dividends without cuts | Rising rates; payout from borrowings |
| **Dividend growth** | Companies that raise dividends every year | DPS CAGR > 10 % for 5 yrs | — |
| **Momentum** | Recent winners keep winning (months) | 12-1 month return rank, top decile; see [factors](../17-quant/factor-investing-india.md) | Sharp reversals ("momentum crashes") |
| **Contrarian** | Buy what the crowd hates, after the bad news is in the price | Near 52-wk lows, sentiment very negative, balance sheet still sound | Falling knives; structural decline |
| **Defensive** | Stable demand (FMCG, pharma, utilities) | Low beta (< 0.8), steady earnings | Strong bull markets (lags) |
| **Cyclical** | Buy at the bottom of the industry cycle (metals, auto, cement, capital goods) | High P/E at trough earnings, low P/E at peak — **opposite** of normal | Wrong cycle timing |
| **Thematic / sector** | Ride a structural theme (defence, EMS, railways, renewables) | Sector RS, order book, policy support | Theme over-owned, valuations stretched |
| **Special situations / event-driven** | Demergers, buybacks, open offers, delisting, mergers | Event calendar + spread to offer price | Deal falls through |
| **Index / passive** | Own the market cheaply | Low-cost Nifty 50 / Nifty 500 index fund or ETF | Never beats the index (by design) |

**[Fact]** Long-run studies (SPIVA India, S&P Dow Jones Indices) report that most active large-cap
funds in India **underperform** their benchmark over 5–10 years after costs; mid/small-cap results are
more mixed **[Changes often — check latest SPIVA India scorecard]**. This supports index funds as the
default **core**.

### 2. Deployment strategies
| Strategy | Rule | Notes |
|---|---|---|
| **Buy and hold** | Buy quality, hold for years, sell only when the thesis breaks | Sell rules in [long-term playbook](../20-recommendation-playbooks/long-term-investing-playbook.md) |
| **Lump sum** | Invest all at once | Historically beats staggering more often than not because markets rise more often than fall **[Opinion — based on US/Indian backtests]**; higher regret risk |
| **SIP** | Fixed amount at fixed dates | Discipline; rupee-cost averaging; see [allocation](../16-risk-and-portfolio/portfolio-allocation.md) §7 |
| **STP** | Park a lump sum in a liquid fund; transfer a fixed amount to equity monthly | Lowers timing risk of a big lump sum |
| **SWP** | Withdraw a fixed amount monthly | Each withdrawal is a redemption (capital gains tax); sustainable rate ≈ 3–5 % a year of corpus for long horizons **[Opinion]** |
| **Value averaging** | Invest whatever is needed to make portfolio value grow by a fixed amount each period (buy more after falls, less or sell after rises) | Needs a cash reserve; more complex |
| **Buy on dips** | Add when price falls X % from high in an intact uptrend | Only for quality names; define "dip" by ATR or % from 52-wk high |
| **Core-satellite** | 60–80 % core in index funds; 20–40 % satellite in active ideas/themes | Limits damage from satellite mistakes |
| **Rebalancing** | Back to target weights on bands or calendar | [Allocation](../16-risk-and-portfolio/portfolio-allocation.md) §6 |
| **Sector rotation** | Overweight sectors with rising RS in the current macro phase | [Macro-sector matrix](../13-economics-macro/macro-sector-impact-matrix.md) |

```
value_averaging_investment_t = target_value_t − current_value_t     # target_value_t = target_0 + g × t
SIP_units_t = amount / NAV_t ;  avg_cost = Σ amount / Σ units  (harmonic mean of NAVs for equal amounts)
compounding: FV = PV × (1 + r) ** n ;  SIP FV = P × [((1 + i) ** n − 1) / i] × (1 + i)   # i = monthly rate, payments at start
rule_of_72: years_to_double ≈ 72 / (r × 100)
```
Example: ₹10,000/month SIP for 20 years at 12 % a year (i = 1 %/month, n = 240) →
FV ≈ 10,000 × [(1.01²⁴⁰ − 1)/0.01] × 1.01 ≈ **₹99.9 lakh** on ₹24 lakh invested **[illustrative, not a forecast]**.

### 3. Horizons
| Horizon | Typical holding | Return source | Our playbook |
|---|---|---|---|
| Scalping / intraday | Minutes–hours | Price moves, liquidity | [Intraday](../20-recommendation-playbooks/intraday-playbook.md) |
| Swing / positional | Days–months | Trends, events | [Swing/positional](../20-recommendation-playbooks/swing-positional-playbook.md) |
| Medium-term investing | 1–3 years | Earnings + re-rating | [Long-term](../20-recommendation-playbooks/long-term-investing-playbook.md) |
| Long-term / retirement | 5–30 years | Earnings compounding, dividends | Same + [allocation](../16-risk-and-portfolio/portfolio-allocation.md) |
| Wealth preservation | Ongoing | Low drawdown, real return ≥ 0 | More debt/gold; low-vol equity |

## How to use it in trading/investing
- **[Strategy]** Tag every long-term suggestion with **one primary style** so users and our
  evaluation can see which style is working (style performance by regime).
- Combine styles to cover each other's weak spots: value + quality (avoids traps), momentum + quality.
- Match style to the user's IPS (see [allocation](../16-risk-and-portfolio/portfolio-allocation.md) §1c):
  defensive/dividend for low risk tolerance; growth/momentum only for users who accept 30–50 % drawdowns.

## Common mistakes
- Calling any cheap stock "value" (cheap for a reason = value trap).
- Paying any price for growth; small growth misses lead to large de-ratings.
- Buying cyclicals at a low P/E at the peak of the cycle.
- Switching style after one bad year (style returns are cyclical).
- Using IDCW options or dividend chasing for "income" while ignoring total return and tax.

## Sources
- Graham, B. *The Intelligent Investor* (rev. ed. 2003) — value, margin of safety.
- Lynch, P. *One Up on Wall Street* (1989) — GARP, stock categories (stalwarts, cyclicals, turnarounds).
- Fisher, P. *Common Stocks and Uncommon Profits* (1958) — growth/quality.
- Edleson, M. *Value Averaging* (1991/2006).
- S&P Dow Jones Indices — SPIVA India scorecard: https://www.spglobal.com/spdji/en/research-insights/spiva/
- SEBI investor education — SIP, STP, SWP: https://investor.sebi.gov.in/
- AMFI — Mutual Funds Sahi Hai (SIP/SWP calculators and explanations): https://www.mutualfundssahihai.com/
- Investor files in this knowledge base: [global greats](../04-legendary-investors/global-greats.md), [common principles](../04-legendary-investors/common-principles.md).
