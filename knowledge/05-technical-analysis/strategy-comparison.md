# Strategy Comparison: What Works, What Is Popular but Weak

## Summary
This file compares common indicator and price-action strategies side by side: **exact rules,
the best evidence found, who actually uses them, and a verdict**. The strongest evidence is
for **trend following / time-series momentum** (diversified futures, ~100+ years of data),
**cross-sectional momentum / relative strength** (stocks, incl. India via NSE's momentum
indices), **post-earnings announcement drift (PEAD)**, and **short-term reversal / RSI(2)-type
mean reversion in index ETFs** (weaker, cost-sensitive). **Opening-range breakouts** on
"stocks in play" show strong recent US backtests, but replications after costs are mixed.
Popular but **weak or unproven** as standalone signals: candlestick patterns, RSI 70/30 and
MACD crossovers on single stocks, Fibonacci levels, Elliott Wave counts, harmonic patterns and
**SMC/ICT** concepts. Every verdict here is a prior to be **re-tested on Indian data with
costs** (see [evidence-and-backtesting](evidence-and-backtesting.md)).

## Detailed explanation

### Comparison table
| # | Strategy | Exact rules (default parameters) | Evidence found | Used by profitable traders? | Verdict |
|---|---|---|---|---|---|
| 1 | **Time-series momentum / trend following** (futures, indices) | Long if 12-month return > 0 (or close > SMA200 / Donchian 55-day breakout); short/flat otherwise; size by volatility (target 10–40% annual vol per asset) | Moskowitz, Ooi & Pedersen (2012): positive in 58 futures 1965–2009; Hurst, Ooi & Pedersen (2017): positive every decade since 1880; crisis alpha in 2008 | **Yes** — Turtles, Seykota, Dunn, Winton, Man AHL | **Strong** (diversified portfolios) |
| 2 | **Cross-sectional momentum / relative strength** (stocks) | Rank universe by 12-1 month return (skip last month); buy top decile/30; rebalance monthly–semi-annually | Jegadeesh & Titman (1993) ~1%/month; global (Asness, Moskowitz, Pedersen 2013); India: Nifty200 Momentum 30 ~19.2% vs ~15.1% CAGR 2005–2026 (NSE Indices) | **Yes** — O'Neil (RS rating), Minervini, momentum funds | **Strong**, but crashes after bear markets (2009) |
| 3 | **Moving-average market timing** | Hold index if month-end close > 10-month SMA, else cash/bonds (Faber) | Faber (2007): similar return to buy-and-hold with much lower drawdown on US stocks 1901+; benefit mostly drawdown reduction | **Yes** (PTJ 200-DMA rule, asset allocators) | **Moderate** — risk control more than return |
| 4 | **Breakout of base / 52-week high** | Buy close above 52-week high (or base pivot) with volume ≥ 1.5× 50-day avg; stop 7–8% or below base | George & Hwang (2004): stocks near 52-week high outperform; O'Neil/Minervini practice | **Yes** — O'Neil, Minervini, Darvas | **Moderate–strong** (needs market regime filter) |
| 5 | **Post-earnings announcement drift (PEAD)** | Buy after positive earnings surprise (SUE in top decile) or gap-up on results with volume; hold 20–60 days | Ball & Brown (1968), Bernard & Thomas (1989); weaker in US large caps after 2000s; India evidence exists **[Uncertain — magnitude]** | **Yes** — O'Neil "C", episodic pivots (Qullamaggie-style) | **Moderate** |
| 6 | **Short-term reversal / RSI(2)** (index ETFs) | Long index when RSI(2) < 10 and close > SMA200; exit when close > SMA5 or RSI(2) > 70 | Lehmann (1990), Jegadeesh (1990) short-term reversal; Connors & Alvarez (2008) practitioner backtests on SPY | Some swing traders and quant funds | **Moderate on indices; weak on stocks after costs** |
| 7 | **Opening Range Breakout (ORB)** intraday | First 5-min (or 15/30-min) range; buy break above high (short below low) only in "stocks in play" (relative volume ≥ 1.5–2× and news); stop = 10% of ATR14 / other side of range; exit at close | Zarattini, Barbon & Aziz (2024): US 2016–2023 top-20 stocks-in-play, Sharpe 2.8 net (backtest); index replications report net ≈ 0 | Many day traders | **Promising, unproven live; very cost-sensitive** |
| 8 | **VWAP reclaim / pullback** (intraday) | In uptrend days, buy pullback to VWAP that holds; stop below VWAP − 0.5×ATR(5m) | Mostly practitioner; institutions benchmark executions to VWAP | Some day traders | **Unproven** — test |
| 9 | **Bollinger Band mean reversion** | Buy close < lower band (20, 2σ) in range regime (ADX < 20); exit at middle band | Mixed academic results; an Indian 14-stock study found Bollinger+RSI best of tested combos (small sample) | Occasional | **Weak–moderate**, regime-dependent |
| 10 | **Golden/death cross (50/200 SMA)** | Long when SMA50 crosses above SMA200 | Late signals; similar to #3 but more whipsaw; little independent edge | Popular in media | **Weak** standalone |
| 11 | **MACD crossover** | Buy MACD(12,26) crossing above signal(9) | Indian Sensex study: no consistent profit after costs; MACD sell signals did better in bear markets | Popular | **Weak** standalone |
| 12 | **RSI 70/30 overbought/oversold** (stocks) | Buy RSI14 < 30, sell > 70 | Sensex study (2000–2018): failed even before costs | Very popular | **Weak** — strong trends stay "overbought" |
| 13 | **Candlestick patterns** alone | Engulfing, hammer, doji etc. without context | Marshall, Young & Rose (2006): no value on DJIA stocks; Lu et al. (Taiwan) found some short-term value **[mixed]** | Used as timing *within* a setup | **Weak** standalone |
| 14 | **Fibonacci retracements / Elliott Wave / harmonics** | Buy at 61.8% retracement, wave counts | No robust peer-reviewed evidence; subjective | Popular | **Unproven** |
| 15 | **SMC / ICT (order blocks, FVG, liquidity sweeps)** | See [smart-money-concepts](smart-money-concepts.md) | No published independent evidence; detectors must be coded and tested | Popular online | **Unproven** — test before use |
| 16 | **Volatility breakout (Larry Williams)** | Buy stop at open + 0.6×prev range; exit first profitable open | Contest success (1987) and his book tests; little academic work | Williams, short-term futures traders | **Unproven in India** — test |

### Risks that apply to every row
- **Overfitting / data snooping**: the more parameter combinations tried, the more likely the
  "best" is luck — apply Deflated Sharpe Ratio and PBO.
- **Survivorship bias**: use point-in-time Nifty 500 membership incl. delisted stocks.
- **Look-ahead**: signals at close t, execute at open t+1.
- **Costs and liquidity**: Indian intraday round-trip costs ~0.03–0.06% + slippage; small caps
  have wide spreads and circuit limits.
- **Regime change**: momentum crashes after bear-market rebounds (2009, 2020 rebound);
  mean-reversion fails in trending crashes (2008, March 2020).
- **Decay after publication**: McLean & Pontiff (2016): anomaly returns fall ~32% after
  publication (and ~26% is attributable to statistical bias).

## Formulas / examples (INR)
```
momentum_12_1 = close[t−21] / close[t−252] − 1
SUE = (EPS_q − EPS_{q−4}) / stdev(EPS_q − EPS_{q−4}, last 8 quarters)
relative_volume = volume_today_first_5m / avg(volume_first_5m, 14 days)
ORB_long_entry = high(first 5-min bar) + tick ; stop = entry − 0.1 × ATR14_daily
faber_signal = close_month_end > SMA(close_month_end, 10)
```
Example (Faber on Nifty): month-end Nifty 24,000; 10-month SMA 24,600 → **move to cash/liquid
fund** until a month-end close > SMA. In 2008 such a rule exited around Jan–Feb 2008 and
re-entered mid-2009, avoiding most of the ~60% fall but missing the first ~30–40% of the rebound
**[illustrative — verify with data]**.

Cost hurdle example (ORB on an ₹800 stock, 500 shares = ₹4,00,000 turnover per side): STT
0.025% on sell ₹100, exchange ~₹24, stamp ₹12, brokerage ₹40, GST ~₹12 → ~₹188 + slippage
0.05% each side ~₹400 → needs average gain **> ₹588 (0.15%)** per trade just to break even.

## How to use it in trading/investing
- **[Strategy]** Start the Retcom strategy library with rows 1–6 (best evidence); rows 7–9 and
  16 as research candidates; rows 10–15 only as *features* inside tested models, not standalone signals.
- Rank strategies by **net, out-of-sample** results on NSE data and present measured stats to the user.
- Combine uncorrelated strategies (trend + mean reversion + PEAD) — Dalio's diversification point.

## Common mistakes
- Picking the strategy with the best backtest without counting the variants tried.
- Believing a strategy is "proven" because famous traders mention it.
- Ignoring regime filters (market trend, volatility) that most working strategies rely on.

## Sources
- Moskowitz, T., Ooi, Y. H., Pedersen, L. (2012), "Time Series Momentum", *Journal of Financial Economics* 104(2)
- Hurst, B., Ooi, Y. H., Pedersen, L. (2017), "A Century of Evidence on Trend-Following Investing", *Journal of Portfolio Management* 44(1): https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing
- Jegadeesh, N. & Titman, S. (1993), *Journal of Finance* 48(1)
- Asness, C., Moskowitz, T., Pedersen, L. (2013), "Value and Momentum Everywhere", *Journal of Finance* 68(3)
- NSE Indices — Momentum strategy whitepaper (2026): https://www.niftyindices.com/docs/default-source/indices/nifty200-momentum-30/momentum-strategy-whitepaper_2026.pdf
- Faber, M. (2007), "A Quantitative Approach to Tactical Asset Allocation", *Journal of Wealth Management*: https://papers.ssrn.com/abstract=962461
- George, T. & Hwang, C.-Y. (2004), "The 52-Week High and Momentum Investing", *Journal of Finance* 59(5)
- Bernard, V. & Thomas, J. (1989), "Post-Earnings-Announcement Drift", *Journal of Accounting Research* 27
- Lehmann, B. (1990), "Fads, Martingales, and Market Efficiency", *Quarterly Journal of Economics* 105(1)
- Connors, L. & Alvarez, C. *Short Term Trading Strategies That Work* (2008)
- Zarattini, C., Barbon, A., Aziz, A. (2024), "A Profitable Day Trading Strategy for the U.S. Equity Market": https://ideas.repec.org/p/chf/rpseri/rp2498.html
- MQL5 blog — ORB replicated on five indices (net ≈ 0): https://www.mql5.com/en/blogs/post/776235
- Marshall, B., Young, M., Rose, L. (2006), *Journal of Banking & Finance* 30(8)
- McLean, R. D. & Pontiff, J. (2016), "Does Academic Research Destroy Stock Return Predictability?", *Journal of Finance* 71(1)
- Testing technical rules across market cycles: Evidence from India (Sensex): https://cbj.sljol.info/articles/10.4038/cbj.v11i1.56
