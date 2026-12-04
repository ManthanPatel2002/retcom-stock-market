# Moving Averages (SMA, EMA, WMA, crossovers)

## Summary
A moving average (MA) smooths price to show trend direction. **SMA** weights all bars
equally; **EMA** weights recent bars more (reacts faster); **WMA** uses linear weights.
Common periods: **9/20/21 (short), 50 (medium), 100/200 (long)**. Uses: trend filter
(price above 200 DMA = uptrend), dynamic support/resistance, crossovers (**golden cross**
50 > 200, **death cross** 50 < 200), and as the basis for MACD, Bollinger Bands, Keltner, etc.
MAs lag by design.

## Detailed explanation and formulas

**SMA**
```
SMA_t(n) = (1/n) × Σ_{i=0..n−1} P_{t−i}            # undefined for first n−1 bars
```

**EMA**
```
α = 2 / (n + 1)
EMA_t = α × P_t + (1 − α) × EMA_{t−1}
seed: EMA_{n−1} = SMA of first n prices  (standard; some libraries seed with P_0 → differences early on)
```
**[Fact]** Different seeds give different early values; discard the first ~3n bars ("warm-up")
when comparing with other platforms.

**Wilder's smoothing (RMA/SMMA)** — used in RSI, ATR, ADX
```
RMA_t = (RMA_{t−1} × (n − 1) + P_t) / n     # = EMA with α = 1/n ; seed with SMA of first n
```

**WMA**
```
WMA_t = Σ_{i=0..n−1} (n − i) × P_{t−i} / (n(n+1)/2)
```

**Hull MA**: `HMA(n) = WMA( 2×WMA(P, n/2) − WMA(P, n), round(√n) )`.

**VWMA**: `Σ(P×V)/ΣV` over n bars.

**Crossovers (code-ready)**
```
cross_up(a, b)   at t: a_t > b_t and a_{t−1} ≤ b_{t−1}
cross_down(a, b) at t: a_t < b_t and a_{t−1} ≥ b_{t−1}
golden_cross = cross_up(SMA50, SMA200) ; death_cross = cross_down(SMA50, SMA200)
```

**MA slope and distance**
```
slope_pct = (MA_t / MA_{t−k} − 1) × 100            # k = 5 or 10
distance_pct = (close / MA − 1) × 100              # extension from mean
```

**Example (INR)** — 5-day SMA and EMA for closes 100, 102, 101, 105, 107, 110:
SMA5 at day 5 = (100+102+101+105+107)/5 = **103.0**; day 6 = (102+101+105+107+110)/5 = **105.0**.
EMA5: α = 1/3; seed EMA at day 5 = 103.0; day 6 = 110/3 + 103×2/3 = **105.33**.

## How to use it in trading/investing
**[Strategy]** common rules (backtest before use):
- Trend filter: long only if `close > SMA200` and `SMA50 > SMA200`.
- Pullback entry: in an uptrend, buy when price touches 20 EMA / 50 SMA and forms a bullish
  candle; stop below recent swing low.
- Crossover system: EMA 9/21 for swing; 20/50 for positional. Expect many whipsaws in ranges.
- Stan Weinstein stage analysis: Stage 2 = price above rising 30-week MA.
- Investors: "buy quality stocks when they're far below 200 DMA in a bull market" is a
  contrarian variant **[Opinion]**.

## Common mistakes
- Using MA crossovers in sideways markets (whipsaws).
- Optimising MA periods on past data (overfitting).
- Comparing values with another platform without matching seed/warm-up and adjusted data.

## Sources
- Murphy, J. *Technical Analysis of the Financial Markets*, Ch. 9 (Moving averages)
- Wilder, J. W. *New Concepts in Technical Trading Systems* (1978) — Wilder smoothing
- StockCharts ChartSchool — Moving averages: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/moving-averages-simple-and-exponential
- Weinstein, S. *Secrets for Profiting in Bull and Bear Markets* (1988) — stage analysis
- TradingView Pine Script reference (ta.sma / ta.ema / ta.rma): https://www.tradingview.com/pine-script-reference/v5/
- Investopedia — Golden cross: https://www.investopedia.com/terms/g/goldencross.asp
