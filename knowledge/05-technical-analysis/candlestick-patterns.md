# Candlestick Patterns

## Summary
Candlesticks (from 18th-century Japanese rice trading, popularised in the West by Steve
Nison) show open, high, low and close as a body and wicks. Patterns of 1–3 candles hint at
**reversal** or **continuation**, but only in **context** (at support/resistance, after a
trend, with volume). Alone, most candlestick patterns have weak predictive power
**[Opinion — supported by several studies; results mixed]**. Below are precise, code-ready
definitions.

## Detailed explanation

Definitions (for candle i):
```
body = |C − O| ; range = H − L (if range == 0 → skip) ; upper = H − max(O,C) ; lower = min(O,C) − L
bull = C > O ; bear = C < O
avg_body = SMA(body, 10)         # for "long"/"small" comparisons
long_body  = body ≥ 1.3 × avg_body
small_body = body ≤ 0.5 × avg_body
prior downtrend = close[i−1] < SMA(close, 10)[i−1] and SMA10 slope < 0   (one simple choice)
prior uptrend   = mirror
```

### Single-candle patterns
| Pattern | Rule | Context | Bias |
|---|---|---|---|
| **Doji** | `body ≤ 0.1 × range` | Anywhere; meaningful after trend | Indecision |
| Dragonfly doji | doji and `upper ≤ 0.1×range` and `lower ≥ 0.6×range` | After downtrend | Bullish |
| Gravestone doji | doji and `lower ≤ 0.1×range` and `upper ≥ 0.6×range` | After uptrend | Bearish |
| **Hammer** | `lower ≥ 2×body` and `upper ≤ 0.25×body` (or ≤ 0.1×range), body in upper third | **After downtrend** | Bullish |
| **Hanging man** | Same shape as hammer | **After uptrend** | Bearish |
| **Inverted hammer** | `upper ≥ 2×body`, `lower ≤ 0.1×range`, body in lower third | After downtrend | Bullish (needs confirmation) |
| **Shooting star** | Same as inverted hammer | After uptrend | Bearish |
| **Marubozu** | `upper ≤ 0.05×range` and `lower ≤ 0.05×range` and long body | Any | Strong continuation in its direction |
| Spinning top | small body, both wicks > body | Any | Indecision |

### Two-candle patterns
| Pattern | Rule (i−1 = first, i = second) | Bias |
|---|---|---|
| **Bullish engulfing** | prior downtrend; bear(i−1); bull(i); `O[i] ≤ C[i−1]` and `C[i] ≥ O[i−1]`; body[i] > body[i−1] | Bullish |
| **Bearish engulfing** | prior uptrend; bull(i−1); bear(i); `O[i] ≥ C[i−1]` and `C[i] ≤ O[i−1]` | Bearish |
| **Bullish harami** | prior downtrend; long bear(i−1); small body i fully inside body i−1 | Bullish (weak) |
| **Bearish harami** | mirror | Bearish (weak) |
| **Piercing line** | prior downtrend; long bear(i−1); bull(i); `O[i] < L[i−1]` (or < C[i−1] in gap-less markets); `C[i] > midpoint(body[i−1])` and `C[i] < O[i−1]` | Bullish |
| **Dark cloud cover** | mirror: opens above prior high/close, closes below midpoint of prior bull body | Bearish |
| Tweezer bottom / top | two candles with lows (highs) within 0.1% | Reversal |

### Three-candle patterns
| Pattern | Rule | Bias |
|---|---|---|
| **Morning star** | prior downtrend; long bear (1); small body (2) gapping/lower body below 1's close; bull (3) closing above midpoint of candle 1's body | Bullish |
| **Evening star** | mirror | Bearish |
| **Three white soldiers** | 3 consecutive long bull candles, each opens within prior body and closes near its high (`upper ≤ 0.2×range`), higher closes | Bullish |
| **Three black crows** | mirror | Bearish |
| Three inside up/down | harami + confirmation candle closing beyond first candle | Reversal |

**Indian market note:** NSE stocks often open with small gaps from the pre-open auction;
many classic rules expect gaps. Relax gap conditions to "open beyond prior close" for
daily Indian charts **[Opinion]**.

## Formulas / examples (INR)
Example — bullish engulfing on daily chart after a decline:
Day 1: O 210, H 212, L 200, C 202 (bear, body 8). Day 2: O 201, H 215, L 199, C 214
(bull, body 13). `201 ≤ 202` ✔ and `214 ≥ 210` ✔ → bullish engulfing.
Trade plan **[Strategy]**: entry above ₹215 next day, stop below ₹199, target next resistance.

Hammer check: O 100, H 101, L 92, C 100.5 → body 0.5, lower 8, upper 0.5 → `lower ≥ 2×body` ✔,
`upper ≤ 0.1×range (0.9)` ✔ → hammer (valid only after a downtrend).

## How to use it in trading/investing
- **[Strategy]** Use candles as **entry triggers** at pre-identified levels (support, VWAP,
  moving averages, order blocks), not as standalone signals.
- **[Strategy]** Require confirmation: next candle closes beyond the pattern's high (bull) or low (bear).
- Backtest each pattern per timeframe on Indian data before using it as a feature.

## Common mistakes
- Ignoring trend context (a hammer in an uptrend is a hanging man).
- Using intraday candles at 09:15 (pre-open distortions).
- Treating pattern names as signals without stops.

## Sources
- Nison, S. *Japanese Candlestick Charting Techniques* (2nd ed., 2001)
- Bulkowski, T. *Encyclopedia of Candlestick Charts* (2008)
- StockCharts ChartSchool — Candlestick pattern dictionary: https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary
- Investopedia — Candlestick patterns: https://www.investopedia.com/trading/candlestick-charting-what-is-it/
- Marshall, B., Young, M., Rose, L. (2006), "Candlestick technical trading strategies: Can they create value for investors?", *Journal of Banking & Finance* 30(8) — found little value on US large caps
- TA-Lib candlestick functions (reference implementation of pattern rules): https://ta-lib.github.io/ta-lib-python/func_groups/pattern_recognition.html
