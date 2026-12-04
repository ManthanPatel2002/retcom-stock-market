# Chart Types and Timeframes

## Summary
Technical analysis studies price and volume to find trends, levels and patterns.
Charts are built from **OHLCV** bars (open, high, low, close, volume) for a chosen
**timeframe** (1-min to monthly). Main chart types: **line, bar (OHLC), candlestick,
Heikin-Ashi, Renko, point & figure, range/volume bars**. Use multiple timeframes:
a higher one for trend, a lower one for entry. Technical analysis is probabilistic
**[Opinion]** — evidence of its effectiveness is mixed and varies by market and method.

## Detailed explanation

| Chart | Built from | Strengths | Weaknesses |
|---|---|---|---|
| **Line** | Close only | Clean trend view | Hides intrabar range |
| **OHLC bar** | O, H, L, C per period | Full info | Less visual |
| **Candlestick** | O, H, L, C; body = O→C, wicks = H/L | Visual sentiment, patterns | Can over-read single candles |
| **Heikin-Ashi** | Averaged candles | Smooth trends | Prices are not real trade prices |
| **Renko** | Fixed price bricks, time ignored | Filters noise | Lag; depends on brick size |
| **Point & Figure** | X (up) and O (down) columns with box size & reversal | Clear S/R, targets | Ignores time and volume |
| **Range / volume / tick bars** | New bar per price range / volume / ticks | Normalises activity | Need tick data |

**Scale:** use **logarithmic** scale for long-term charts (equal % moves look equal);
linear for intraday.

**Timeframe roles (common practice) [Strategy]**
| Style | Trend timeframe | Setup timeframe | Entry timeframe |
|---|---|---|---|
| Scalping | 15-min | 3/5-min | 1-min/tick |
| Intraday | 1-hour / daily | 15-min | 5-min |
| Swing | Weekly | Daily | 1-hour |
| Positional | Monthly | Weekly | Daily |

Rule of thumb: each timeframe ~4–6× the next lower one (Elder's triple screen).

## Formulas / examples (INR)

**Resampling (code-ready)** — from 1-min bars to N-min bars:
```
open  = first(open)
high  = max(high)
low   = min(low)
close = last(close)
volume= sum(volume)
# bars anchored to session start 09:15 IST (e.g., 15-min bars: 09:15, 09:30, ...)
```

**Heikin-Ashi**
```
HA_close = (O + H + L + C) / 4
HA_open  = (HA_open_prev + HA_close_prev) / 2      # first bar: (O + C) / 2
HA_high  = max(H, HA_open, HA_close)
HA_low   = min(L, HA_open, HA_close)
```

**Renko** (brick size B, e.g., ATR(14) or fixed ₹10)
```
if close >= last_brick_top + B: add up bricks: n = floor((close − last_brick_top)/B)
if close <= last_brick_bottom − B: add down bricks similarly
(reversal requires 2B move from the brick extreme in classic Renko)
```

**Candle anatomy**
```
body        = |C − O|
upper_wick  = H − max(O, C)
lower_wick  = min(O, C) − L
range       = H − L
bullish     = C > O
```
Example: O 500, H 512, L 497, C 510 → body 10, upper wick 2, lower wick 3, range 15 (bullish).

## How to use it in trading/investing
- **[Strategy]** Decide the trend on the higher timeframe, trade only in that direction on
  the lower one.
- Always use **adjusted** data (splits/bonus) for daily/weekly charts.
- Intraday bars must respect session boundaries (no bar spanning 15:30 → 09:15).

## Common mistakes
- Using Heikin-Ashi prices as entry/exit prices in backtests.
- Mixing time zones (UTC vs IST) when resampling.
- Over-analysing very low timeframes full of noise.

## Sources
- Murphy, J. *Technical Analysis of the Financial Markets* (1999), Ch. 3–4
- Nison, S. *Japanese Candlestick Charting Techniques* (2nd ed., 2001)
- Elder, A. *Trading for a Living* (1993) — Triple Screen
- StockCharts ChartSchool — Chart types: https://chartschool.stockcharts.com/table-of-contents/chart-analysis/chart-types
- Investopedia — Heikin-Ashi: https://www.investopedia.com/trading/heikin-ashi-better-candlestick/
- Zerodha Varsity — Technical Analysis module: https://zerodha.com/varsity/module/technical-analysis/
