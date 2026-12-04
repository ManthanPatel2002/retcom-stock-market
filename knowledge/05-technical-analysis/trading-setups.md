# Intraday vs Swing vs Positional Setups

## Summary
Trading styles differ by **holding period, timeframe, capital use, costs and risks**.
**Intraday** (positions closed same day; MIS product; 5/15-min charts) relies on VWAP,
opening range, momentum and liquidity. **Swing** (2 days–4 weeks; daily chart) relies on
trend pullbacks, breakouts and patterns. **Positional** (1–12 months; weekly/daily) relies on
trend, relative strength and fundamentals. Below are **[Strategy]** setups written as
complete, testable rules. None is guaranteed; each must be backtested with costs on Indian data.

## Detailed explanation and formulas (INR examples inline)

| Aspect | Intraday | Swing | Positional |
|---|---|---|---|
| Holding | Minutes–hours | 2–20 days | 1–12 months |
| Charts | 1/5/15-min | Daily (+ 1-hour) | Weekly + daily |
| Product | MIS | CNC / NRML | CNC |
| Costs impact | Very high (many trades) | Medium | Low |
| Key risks | Noise, slippage, overtrading | Overnight gaps, results | Trend reversals, bear markets |
| Typical stop | 0.5–1.5% or 1×ATR(5-min) | 1.5–2×ATR(14, daily) | Below weekly swing low / 10-week MA |
| Universe | Liquid F&O/Nifty 100 stocks | Nifty 500 | Nifty 500 + quality filters |

### Universe & filters (all styles)
```
liquid = ADV_value_20d ≥ ₹20 cr (intraday) / ≥ ₹5 cr (swing/positional)
exclude ASM/GSM/ESM, F&O ban, T2T, results within next 2 trading days (unless event setup)
```

### Intraday setups
**1. Opening Range Breakout (ORB, 15-min)**
```
OR_high/OR_low = high/low of 09:15–09:30
long  if close(5-min) > OR_high and close > VWAP and RVOL_intraday ≥ 1.5 and Nifty above its VWAP
stop  = OR_low (or OR midpoint if range wide); max risk 1×OR width
target= 2R or PDH/next pivot; time exit 15:15
skip if OR width > 1.5 × ATR(14, daily) × 0.5 (too wide)
```
Example: OR ₹1,000–1,012; buy ₹1,013, stop ₹1,006 (midpoint), risk ₹7, target ₹1,027.

**2. VWAP pullback (trend day)**
```
condition: price above VWAP for ≥ 60 min and VWAP slope > 0
entry: pullback touches VWAP (or VWAP −1σ band) then 5-min bullish candle closes above VWAP
stop: below pullback low ; target: day high / +1σ / 2R
```

**3. Previous-day high/low (PDH/PDL) breakout or sweep-reversal** — see
[SMC](smart-money-concepts.md).

**4. Closing-range / last-hour setup** **[Strategy — test before use]**
```
window: 14:30–15:15 IST (exit before broker MIS square-off)
long if: day's trend up (price above VWAP all afternoon), Nifty above VWAP,
         5-min close breaks the 13:00–14:30 range high with RVOL ≥ 1.5
stop: below range low or VWAP ; exit: 15:15 time stop (intraday) or carry only as a swing
      trade if the daily close is in the top 20% of the day's range (close_location ≥ 0.8)
```
Note: the official close is set by the **closing auction session** (see
[closing price](../18-market-microstructure/auctions-sessions-closing-price.md)), so it can
differ from the last continuous-trade price; check which price the backtest used **[Changes often]**.

### Swing setups
**4. Trend pullback**
```
trend: close > SMA200 and EMA20 > EMA50 and SMA50 rising
pullback: price touches EMA20/EMA50 zone; RSI(14) between 40 and 50
trigger: bullish candle (engulfing/hammer) or close above previous day high
stop: below pullback swing low or entry − 2×ATR(14)
target: prior swing high, then trail with 20 EMA or Supertrend(10,3)
```

**5. Breakout from consolidation (base)**
```
base: ≥ 15 bars where (max high − min low)/min low ≤ 12% (tight), volume declining
trigger: close > base high × 1.005 with volume ≥ 1.5 × SMA(vol,50)
stop: below base low or 1.5×ATR ; target: base height measured move; trail afterwards
filter: stock 6-month RS vs Nifty > 0 ; Nifty > SMA50
```

**6. Volatility contraction (VCP, Minervini)** — successive smaller pullbacks inside a base
(e.g., 20% → 10% → 5%) with volume dry-up; buy breakout of the last contraction.

### Positional setups
**7. Momentum rotation (monthly)**
```
score = 0.5 × ROC_6m(skip last month) + 0.5 × ROC_12m(skip last month) ; volatility-adjusted: score / HV_1y
hold top 10–20 of Nifty 500 by score, equal weight, rebalance monthly
regime filter: hold cash/liquid fund if Nifty 50 < SMA200
```

**8. Stage 2 trend following (Weinstein)**
```
buy when weekly close > 30-week SMA, SMA rising, after a base (stage 1), with volume
exit when weekly close < 30-week SMA (stage 3/4)
```

**9. Fundamental + technical combo**
```
pass fundamental screen (../03-fundamental-analysis/screening-checklist.md)
and price above 200 DMA and within 25% of 52-week high
entry on swing setup 4 or 5 ; exit on thesis break or close < 200 DMA
```

## How to use it in trading/investing
- Pick one style per account/strategy; rules, stops and sizing differ.
- Every setup needs: universe, trigger, entry type, stop, target/trail, time exit, sizing,
  max open positions, costs, slippage model.
- Measure: win rate, average R, expectancy, max drawdown, exposure, turnover
  (see [risk management](risk-management-position-sizing.md)).

## Common mistakes
- Turning a losing intraday trade into a "delivery investment".
- Holding swing trades through results without planning.
- Changing timeframes mid-trade.
- Backtesting intraday rules without slippage and STT.

## Sources
- Crabel, T. *Day Trading with Short Term Price Patterns and Opening Range Breakout* (1990)
- Minervini, M. *Trade Like a Stock Market Wizard* (2013) — VCP
- Weinstein, S. *Secrets for Profiting in Bull and Bear Markets* (1988)
- Antonacci, G. *Dual Momentum Investing* (2014)
- NSE Indices — Nifty200 Momentum 30 methodology: https://www.niftyindices.com/indices/equity/strategy-indices/nifty200-momentum-30-index
- Zerodha Varsity — Trading systems module: https://zerodha.com/varsity/module/trading-systems/
- SEBI study — Analysis of intraday trading by individuals in equity cash segment (July 2024; ~71% of individual intraday traders lost money in FY23): https://www.sebi.gov.in/sebi_data/attachdocs/jul-2024/1721818140715.pdf
