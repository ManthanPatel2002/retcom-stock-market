# Tail Risk, Black Swans, Systemic Risk, Contagion, Regimes and Risk Budgeting

## Summary
**Tail risk** is the risk of rare, very large losses — larger than a normal distribution predicts.
Equity returns have **fat tails** and **volatility clustering**: big moves come in bunches. A **black
swan** (Taleb) is an extreme event that was outside most models and is explained only afterwards.
**Systemic risk** is the risk that a failure spreads through the financial system (**contagion**) via
leverage, funding markets, common holdings and confidence — India saw it in 1992, 2001, 2008, 2018
(IL&FS) and 2020. Markets also switch between **regimes** (calm bull, volatile bear, range) where
correlations and volatility change, and diversification can fail just when needed. **Credit cycles**
and **business cycles** drive many regime changes. **Risk budgeting** allocates a fixed amount of risk
(not capital) to each position or strategy, so the portfolio survives the tails. Related:
[statistics](../17-quant/statistics-for-markets.md) (fat tails, VaR/CVaR), [drawdown control](../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md),
[crisis lessons](../06-crises-and-cycles/lessons.md), [cycles](../13-economics-macro/cycles-and-external-sector.md).

## Detailed explanation

### 1. Tail risk in numbers
- **[Fact]** Under a normal distribution, a 5-standard-deviation daily fall should be almost
  impossible; equity markets have several each decade (e.g. Mar 2020).
- Measures: CVaR/expected shortfall, maximum drawdown, worst-day and worst-month returns,
  skewness/kurtosis, tail dependence (how often assets fall together in the worst 5 % of days).
- **Volatility clustering** (GARCH effect): after a big move, the next days are more volatile — size
  positions by current volatility, not long-run average.

### 2. Systemic risk and contagion channels **[Fact — mechanisms]**
| Channel | How it spreads | Indian example |
|---|---|---|
| Leverage and margin calls | Falling prices force selling, which pushes prices down further | 2008 FII deleveraging; 2020 margin calls |
| Funding-market freeze | Lenders stop rolling over short-term debt | IL&FS → NBFC commercial-paper market 2018 ([IL&FS](../06-crises-and-cycles/ilfs-2018.md)) |
| Common holdings | Funds holding the same assets sell together | Debt-fund redemptions; Franklin Templeton 2020 wind-up |
| Counterparty exposure | One failure hits its creditors | Banks exposed to failed borrowers |
| Confidence / information | Fear spreads to similar firms | Satyam 2009 → mid-cap IT governance discount |
| Cross-border | Global sell-off, dollar funding stress | 2008, 2013 taper tantrum, 2022 |
**[Fact]** India's safeguards: clearing-corporation guarantee and core settlement guarantee fund,
margins, market-wide circuit breakers, RBI liquidity tools, Financial Stability Reports (RBI, twice a
year) that publish systemic-risk surveys and stress tests.

### 3. Regimes and regime switching
- Typical regimes: low-vol uptrend, high-vol downtrend, range/sideways, crisis.
- Signals: VIX level and trend, breadth, index vs 200-DMA, credit spreads, yield-curve slope,
  FPI flows — combined in the [regime classifier](../20-recommendation-playbooks/recommendation-framework.md) §2.
- **Regime-switching models** (Hamilton 1989; HMM) estimate the probability of each regime from returns
  and volatility ([ML for markets](../25-ai-ml/ml-for-markets.md)).
- **[Fact]** Correlations between stocks rise in sell-offs, so a "diversified" equity portfolio
  behaves like one position in a crisis.

### 4. Cycles that create regimes
- **Business cycle**: expansion → peak → slowdown → recession/trough; sectors lead and lag
  ([macro-sector matrix](../13-economics-macro/macro-sector-impact-matrix.md)).
- **Credit cycle**: easy lending → rising leverage → defaults → tightening; watch bank credit growth,
  NBFC spreads, NPAs.
- **Yield-curve inversion** (short rates above long): a strong US recession signal historically, but
  **less reliable in India** ([monetary policy](../13-economics-macro/monetary-policy-and-rates.md)).

### 5. Risk budgeting and tail hedging **[Strategy]**
```
risk_budget_i     = share of total portfolio risk allotted to position/strategy i   (Σ = 100 %)
risk_contribution = w_i × (Σw)_i / σ_p        # from portfolio-allocation §1; rebalance when RC drifts from budget
tail_hedge_cost   = premium of OTM index puts per year / portfolio value
```
- Ways to handle tails: smaller gross exposure, cash buffer, diversify across asset classes with low
  crisis correlation (gold, G-secs), avoid short-option positions without protection, buy OTM index puts
  when implied volatility is low (costly over time), time stops, and stress tests before entry.
- **[Opinion]** For most retail investors, the cheapest tail protection is **position sizing plus asset
  allocation**, not continuous option hedging.

## Formulas / examples (INR)
Example: portfolio ₹20,00,000, equity beta 1.0. A 3-month Nifty put 10 % out of the money costs about
1.0 % of notional (illustrative); hedging the whole equity part four times a year costs ~₹80,000 a year
(4 %) — usually too expensive as a permanent hedge; use it selectively or reduce exposure instead.

## How to use it in trading/investing
- Every strategy report shows behaviour in past crisis windows (2008, 2016, Mar 2020, 2022).
- In a crisis regime the engine cuts sizes, stops new short-option suggestions, and favours cash/defensives.

## Common mistakes
- Using normal-distribution VaR as "maximum loss".
- Believing diversification across many stocks protects in a crash.
- Selling far-OTM options as "safe income" (picking up coins in front of a steamroller).

## Sources
- Taleb, N. N. *The Black Swan* (2007/2010).
- Mandelbrot, B. (1963), "The Variation of Certain Speculative Prices", *Journal of Business* 36(4) — fat tails.
- Brunnermeier, M. & Pedersen, L. (2009), "Market Liquidity and Funding Liquidity", *Review of Financial Studies* 22(6).
- Hamilton, J. (1989), *Econometrica* 57(2) — regime switching.
- RBI — Financial Stability Report: https://www.rbi.org.in/Scripts/FsReports.aspx
- Longin, F. & Solnik, B. (2001), "Extreme Correlation of International Equity Markets", *Journal of Finance* 56(2).
