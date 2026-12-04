# Factor Investing in India — Value, Momentum, Quality, Low Volatility, Size

## Summary
**Factors** are stock characteristics that have historically explained differences in returns
across many markets: **value** (cheap beats expensive), **momentum** (recent winners keep
winning for months), **quality/profitability** (high, stable ROE with low leverage), **low
volatility** (low-risk stocks give similar returns with less risk) and **size** (small beats large,
weakly and unreliably). Indian evidence (IIM Ahmedabad's Fama-French-momentum data library,
NSE Indices factor indices) shows **momentum** and **quality/low-volatility** have been strong
in India, while value has been **more cyclical** **[Fact for the index data; future returns
uncertain]**. Factors suffer long droughts and sudden crashes (momentum crashes at sharp
market reversals). For Retcom, factor scores are the backbone of **stock ranking** for
positional and long-term suggestions.

## Detailed explanation

### 1. Factor definitions (code-ready, point-in-time data only)
| Factor | Typical definition | Rebalance |
|---|---|---|
| **Momentum** | 12-1 month total return (skip last month); or the risk-adjusted 6m/12m return ÷ volatility (NSE momentum indices use a volatility-adjusted score) | Monthly–semi-annual |
| **Value** | Earnings yield (E/P), book-to-price, EV/EBITDA⁻¹, dividend yield; composite of 2–3 | Quarterly–annual |
| **Quality** | ROE, D/E (low), EPS growth stability; also ROCE, CFO/PAT, accruals (low) | Semi-annual |
| **Low volatility** | Lowest 1-year standard deviation of daily returns (or low beta) | Quarterly |
| **Size** | Low market cap (beware illiquidity) | Annual |
| **Investment** (asset growth) | Low asset growth (conservative investment) | Annual |
| **Profitability** | Operating profit / book equity (Fama-French "robust minus weak"), or gross profit / assets (Novy-Marx) | Annual |
| **Dividend yield** | Trailing 12-month DPS / price; NSE Dividend Opportunities 50 uses yield with filters | Semi-annual |
| **Earnings quality** | Low accruals `(PAT − CFO) / avg_total_assets`; stable margins | Annual |

**[Fact]** Factor **attribution**: regress portfolio excess returns on factor returns
(market, size, value, momentum, quality) — the coefficients are exposures and the intercept is
alpha net of factors (see regression in [statistics](statistics-for-markets.md)). Factor
**rotation** (switching between factors by regime) is **[Strategy]** with weak evidence;
default to a stable multi-factor mix.
```
z_i = (x_i − mean_universe) / stdev_universe    (winsorise x at 1st/99th percentile first; sector-neutralise optional)
composite = Σ w_f × z_f   ;  rank → top quintile/decile = long candidates
```

### 2. Indian evidence **[Fact — as reported; check latest factsheets]**
| Source | Finding |
|---|---|
| IIMA Indian Fama-French-Momentum data library (Agarwalla, Jacob & Varma, 2013 onward) | Monthly Indian factor returns (market, SMB, HML, WML) from 1993; momentum premium large and significant; value positive but variable |
| NSE Indices momentum whitepaper (2026) | Nifty200 Momentum 30 ~19.2% CAGR vs ~15.1% for Nifty 200 (Apr 2005–Feb 2026, index data before fund costs) |
| NSE factor indices (Quality 30, Low Volatility 30, Alpha 50, Value 20, multi-factor) | Long-run index histories mostly above parent indices, with different drawdown profiles **[Uncertain — figures change monthly; fetch factsheets]** |
| Global evidence (Fama–French 1993, 2015; Jegadeesh–Titman 1993; Asness et al. 2013 "Value and Momentum Everywhere"; Frazzini–Pedersen 2014 "Betting Against Beta") | Factors present across countries and asset classes; premiums smaller after publication (McLean–Pontiff 2016) |

### 3. Risks and behaviour
- **Momentum crashes**: after sharp bear-market bottoms, past losers (high beta) rebound violently
  and momentum portfolios fall hard (Daniel & Moskowitz 2016; US 1932, 2009). India saw similar
  episodes around 2009 and 2020 **[Uncertain — magnitude to measure]**. Mitigation: volatility-
  scaled momentum, or switching momentum off when the market's 1-month return is in the top
  percentile after a bear market.
- **Value traps**: cheap because of a broken business (combine value with quality).
- **Crowding**: popular factor ETFs/funds in India (momentum, low-vol) can amplify moves at
  rebalance dates. Watch index review announcements.
- **Turnover and costs**: momentum turnover is high (~100–200% per year); include costs and taxes
  (STCG 20% if held < 12 months).

### 4. Combining factors
Value and momentum are negatively correlated, so a combination gives a smoother ride.
Quality + low volatility is defensive. A multi-factor composite with sector caps is the default for
long-term ranking **[Strategy]**:
```
score = 0.35 × quality + 0.30 × momentum + 0.20 × value + 0.15 × low_vol      (start equal; tune OOS only)
filters: liquidity, red-flag screen (earnings-quality file), price > 200-DMA (optional trend filter)
```

### 5. Implementation for Retcom
- Universe: Nifty 500 (or the top 500 by free-float market cap), point-in-time constituents.
- Fundamentals: as-reported, with a reporting lag (use data only after the filing date + 1 day).
- Rebalance: monthly ranks; trade only when rank moves beyond a buffer (e.g. buy if in top 10%,
  sell if it drops below top 30%), which cuts turnover.

## Formulas / examples (INR)
Stock X: 12-1 momentum +42% (universe mean 14%, sd 25%) → z_mom = 1.12; ROE 24% (mean 15%, sd 8%) →
z_q = 1.13; earnings yield 3.0% (mean 4.5%, sd 2%) → z_v = −0.75; volatility 28% (mean 32%, sd 9%) →
low-vol z = +0.44 (sign flipped). Composite = 0.35×1.13 + 0.30×1.12 + 0.20×(−0.75) + 0.15×0.44 =
**0.65** → likely top-quintile in a typical universe.

## How to use it in trading/investing
- Long-term playbook: pick from top composite-score stocks that pass the red-flag screen and
  valuation sanity checks ([long-term playbook](../20-recommendation-playbooks/long-term-investing-playbook.md)).
- Swing/positional: use momentum/RS rank as the universe filter ([breadth & RS](../05-technical-analysis/breadth-and-relative-strength.md)).
- Factor-index ETFs are a simpler option for users who do not want stock picking.

## Common mistakes
- Using restated or current fundamentals for past dates (look-ahead).
- Ignoring that factor premiums vary for years. Do not abandon a factor after one bad year, and do
  not expect it every year either.
- Building "momentum" on the last 1 month (that is the short-term reversal zone).

## Sources
- Agarwalla, S., Jacob, J., Varma, J. R. — Indian Fama-French and Momentum factors data library (IIM Ahmedabad): https://faculty.iima.ac.in/iffm/Indian-Fama-French-Momentum/
- NSE Indices — factor index methodology and factsheets: https://www.niftyindices.com/
- Fama, E. & French, K. (1993), *J. Financial Economics* 33; (2015), *J. Financial Economics* 116.
- Asness, C., Moskowitz, T., Pedersen, L. (2013), "Value and Momentum Everywhere", *Journal of Finance* 68(3).
- Frazzini, A. & Pedersen, L. (2014), "Betting Against Beta", *J. Financial Economics* 111(1).
- Daniel, K. & Moskowitz, T. (2016), "Momentum Crashes", *J. Financial Economics* 122(2).
- Novy-Marx, R. (2013), "The Other Side of Value: The Gross Profitability Premium", *J. Financial Economics* 108(1).
- Sloan, R. (1996), "Do Stock Prices Fully Reflect Information in Accruals…", *The Accounting Review* 71(3).
- McLean, R. D. & Pontiff, J. (2016), "Does Academic Research Destroy Stock Return Predictability?", *Journal of Finance* 71(1).
