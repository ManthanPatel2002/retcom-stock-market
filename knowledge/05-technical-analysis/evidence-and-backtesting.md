# Evidence on Technical Analysis and Our Backtesting Method

## Summary
Published evidence on technical analysis is **mixed**. Classic US studies found simple
moving-average and breakout rules had some predictive power before costs (Brock, Lakonishok &
LeBaron 1992), but later work showed much of it disappears after **transaction costs** and
corrections for **data snooping** (Sullivan, Timmermann & White 1999; Park & Irwin 2007
survey). Candlestick patterns showed **little value** on US large caps (Marshall et al. 2006).
Indian studies also disagree: early moving-average studies report profits, later studies
with costs and out-of-sample tests find little or none. **Momentum** (buying past 6–12-month
winners) is the most robust "technical" effect, including in India (NSE's own index data),
but with deep drawdowns and liquidity caveats. There are **no reliable published Indian
statistics for chart patterns or Smart Money Concepts**, so Retcom must measure them itself
with the strict method below.

## Detailed explanation

### 1. What the literature says
| Study | Market / period | Finding | Label |
|---|---|---|---|
| Brock, Lakonishok & LeBaron (1992), *Journal of Finance* | Dow 1897–1986 | MA and range-breakout rules: buy-signal returns > sell-signal returns (before costs) | **[Fact]** finding |
| Sullivan, Timmermann & White (1999), *Journal of Finance* | Same data + out of sample | After correcting for data snooping (White's Reality Check), best rules did not beat benchmark out of sample | **[Fact]** finding |
| Lo, Mamaysky & Wang (2000), *Journal of Finance* | US stocks 1962–1996 | Algorithmic pattern detection (H&S, double tops, etc.) gives some incremental information on return distributions | **[Fact]** finding — not proof of profit after costs |
| Marshall, Young & Rose (2006), *Journal of Banking & Finance* | DJIA stocks 1992–2002 | Candlestick strategies had no value | **[Fact]** finding |
| Park & Irwin (2007), *Journal of Economic Surveys* (review of 95 studies) | Many | 56 positive, 20 negative, 19 mixed; many have weaknesses (data snooping, costs, risk) | **[Fact]** survey |
| Jegadeesh & Titman (1993), *Journal of Finance* | US 1965–1989 | 6-month formation / 6-month holding momentum earned ~1% per month | **[Fact]** finding |
| Mitra (2011) and related Indian MA studies | Indian indices | Many MA rules significant before costs; gains small after realistic costs | **[Uncertain]** — venue/details not re-verified |
| Sensex study across market cycles (2000–2018), *Ceylon Journal of Sciences* | Sensex | RSI rules failed even before costs; MACD sell signals did better in bear markets; results consistent with weak-form efficiency | **[Fact]** finding (one study) |
| "Effectiveness of technical trading strategies: evidence from Indian equity markets", *Investment Management & Financial Innovations* | 14 Nifty 50 stocks | SMA profitable for 8 stocks, beat buy-and-hold for 6; Bollinger+RSI combo best | **[Fact]** finding (small sample) |
| NSE Indices momentum whitepaper (2026) | Apr 2005–Feb 2026 | Nifty200 Momentum 30 ~19.2% CAGR vs ~15.1% for Nifty 200 (index provider data, before fund costs) | **[Fact]** reported by index provider; not independent |
| SEBI studies (2023–2025) | Indian retail traders | ~71% of individual intraday cash traders and ~91% of F&O traders lost money | **[Fact]** |

**[Opinion]** Practical conclusion: simple rules can carry information, especially trend/
momentum on longer horizons, but most retail-style short-term rules do not survive costs.
Edges, if any, are small, unstable and must be measured honestly.

### 2. Why backtests lie (biases to control)
| Bias | What happens | Control |
|---|---|---|
| **Look-ahead** | Using data not available at decision time (future swing points, revised results, today's close for today's entry) | Event timestamps; signals on bar t execute at bar t+1 open (or later) |
| **Survivorship** | Testing only stocks alive today | Point-in-time universe incl. delisted stocks |
| **Data snooping / overfitting** | Testing many variants and picking the best | Hold-out data, walk-forward, multiple-testing correction, Deflated Sharpe Ratio, PBO |
| **Unrealistic fills** | Filling at circuit-locked prices, at exact highs/lows, ignoring gaps | Fill model with slippage, band checks, no fill if circuit-locked |
| **Costs ignored** | Gross vs net | Full Indian cost model (STT, stamp, exchange, GST, DP, brokerage) |
| **Corporate actions** | Fake crashes on bonus/split days | Adjusted OHLCV |
| **Regime dependency** | Works only in 2020–21 bull market | Test across bull, bear, sideways sub-periods |
| **Rule changes** | Lot sizes/expiry/margin differ by date | Rules table with effective dates ([rules data spec](../02-official-sources/rules-data-spec.md)) |

## Formulas / examples (INR)

### 3. Event-study method for patterns (candles, chart patterns, SMC)
```
for each detected event e (stock s, bar t, direction d = +1 bullish / −1 bearish):
    entry = open[t+1]                               # never close[t]
    fwd_ret_h = d × (close[t+h] / entry − 1)  for h in {1, 5, 10, 20}
    benchmark: same stock, random dates (or all dates) with same regime → baseline_ret_h
    excess_h = fwd_ret_h − baseline_ret_h
stats per pattern & horizon:
    n, mean(excess), median, hit_rate = P(fwd_ret_h > 0)
    t_stat = mean(excess) / (stdev(excess)/√n)        # cluster by date if many events per day
    bootstrap 95% CI (10,000 resamples)
accept only if n ≥ 100, CI excludes 0 after costs, and effect holds in ≥ 2 of 3 sub-periods
```
Example: "Bullish engulfing at 50-DMA support" on Nifty 500, 2010–2025: n = 1,240,
mean 10-day excess return +0.35%, round-trip cost 0.25% → net +0.10% (t = 1.1) → **reject**
(illustrative numbers, not a result).

### 4. Strategy backtest specification (code-ready checklist)
```
universe:     point-in-time index membership (e.g., Nifty 500 history) incl. delisted stocks
data:         adjusted OHLCV + raw prices for band/circuit checks; corporate actions; holidays
signal time:  computed after bar close t; order at t+1 open (or next bar for intraday)
fills:        price = open[t+1] ± slippage; slippage_bps = max(5, k × spread_bps) or volume-based;
              no fill if price at circuit limit in the trade direction; cap order ≤ 5–10% of bar volume
costs:        see ../01-history-and-basics/taxes-and-costs.md (date-aware STT/stamp/exchange)
sizing:       fixed-fractional risk (see risk-management-position-sizing.md)
splits:       in-sample (e.g., 2008–2018) / out-of-sample (2019–2022) / final hold-out (2023–now)
walk-forward: re-fit parameters on rolling 5-year window, test next 1 year, roll forward
outputs:      CAGR, vol, Sharpe, Sortino, max DD, Calmar, win rate, avg R, expectancy, turnover,
              exposure, # trades, worst month, results by year & regime
```

### 5. Multiple-testing corrections
```
Bonferroni: significance level α_adj = α / m              (m = number of variants tested)
Benjamini–Hochberg (FDR q): sort p-values p_(1..m); largest k with p_(k) ≤ (k/m)·q → reject 1..k
Deflated Sharpe Ratio (Bailey & López de Prado 2014):
   DSR = Φ( (SR̂ − SR₀) √(T−1) / √(1 − γ₃·SR̂ + (γ₄−1)/4 · SR̂²) )
   SR₀ = expected max Sharpe from N trials ≈ √V[SR] · ((1−γ)·Φ⁻¹(1 − 1/N) + γ·Φ⁻¹(1 − 1/(N e)))
   (γ₃ skewness, γ₄ kurtosis of returns, T observations, γ ≈ 0.5772 Euler–Mascheroni)
Probability of Backtest Overfitting (PBO, CSCV method): split returns matrix into S blocks,
   for every combination pick best in-sample variant, record its out-of-sample rank;
   PBO = share of combinations where the IS-best is below median OOS. Accept PBO < 0.2–0.3 [Opinion]
```
Example: 50 variants tested at α = 5% → Bonferroni α_adj = **0.1%**; a rule with p = 0.02
is not significant.

### 6. Results registry (so evidence accumulates)
Store every test, including failures:
```
test_id, hypothesis, rule_version (git hash), universe, timeframe, period_IS, period_OOS,
n_variants_tried, n_trades, net_CAGR, net_Sharpe, max_DD, DSR, PBO, p_value, verdict, notes, run_date
```

## How to use it in trading/investing
- Only patterns/strategies that pass sections 3–5 become features or signals in Retcom.
- Present users with measured statistics (sample size, period, net result), not textbook claims.
- Re-run tests yearly; edges decay as markets learn.

## Common mistakes
- Quoting textbook "success rates" (mostly US, old, before costs) as if they apply to NSE today.
- Reporting only the best variant; hiding how many were tried.
- Entering at the signal bar's close; ignoring gaps, circuits and STT.

## Sources
- Brock, W., Lakonishok, J., LeBaron, B. (1992), "Simple Technical Trading Rules and the Stochastic Properties of Stock Returns", *Journal of Finance* 47(5)
- Sullivan, R., Timmermann, A., White, H. (1999), "Data-Snooping, Technical Trading Rule Performance, and the Bootstrap", *Journal of Finance* 54(5)
- Lo, A., Mamaysky, H., Wang, J. (2000), "Foundations of Technical Analysis", *Journal of Finance* 55(4)
- Marshall, B., Young, M., Rose, L. (2006), "Candlestick technical trading strategies: Can they create value for investors?", *Journal of Banking & Finance* 30(8)
- Park, C.-H. & Irwin, S. (2007), "What Do We Know About the Profitability of Technical Analysis?", *Journal of Economic Surveys* 21(4)
- Jegadeesh, N. & Titman, S. (1993), *Journal of Finance* 48(1)
- Testing the Profitability of Technical Trading Rules across Market Cycles: Evidence from India (Ceylon Journal of Sciences): https://cbj.sljol.info/articles/10.4038/cbj.v11i1.56
- The effectiveness of technical trading strategies: Evidence from Indian equity markets (Business Perspectives): https://www.businessperspectives.org/index.php/journals/investment-management-and-financial-innovations/issue-430/the-effectiveness-of-technical-trading-strategies-evidence-from-indian-equity-markets
- Mitra, S. K. — "How rewarding is technical analysis in the Indian stock market?" (ResearchGate): https://www.researchgate.net/publication/227624036_How_rewarding_is_technical_analysis_in_the_Indian_stock_market
- NSE Indices — Momentum strategy whitepaper (2026): https://www.niftyindices.com/docs/default-source/indices/nifty200-momentum-30/momentum-strategy-whitepaper_2026.pdf
- NSE research paper on momentum (Feb 2012): https://nsearchives.nseindia.com/research/content/RP_2_Feb2012.pdf
- Bailey, D. & López de Prado, M. (2014), "The Deflated Sharpe Ratio": https://papers.ssrn.com/abstract=2460551
- Bailey, Borwein, López de Prado, Zhu, "The Probability of Backtest Overfitting": https://papers.ssrn.com/abstract=2326253
- Benjamini, Y. & Hochberg, Y. (1995), "Controlling the False Discovery Rate", *JRSS B* 57(1)
- SEBI — Analysis of intraday trading by individuals (July 2024): https://www.sebi.gov.in/sebi_data/attachdocs/jul-2024/1721818140715.pdf
