# Momentum Indicators (RSI, MACD, Stochastic, ADX, ROC, CCI, Williams %R)

## Summary
Momentum indicators measure the **speed and strength** of price moves. **RSI** (0–100)
shows overbought/oversold and divergences; **MACD** shows trend momentum via the gap
between two EMAs; **Stochastic** locates the close within the recent range; **ADX**
measures trend **strength** (not direction); **ROC**, **CCI** and **Williams %R** are
related oscillators. In strong trends, oscillators can stay overbought/oversold for long
periods — use them with a trend filter.

## Detailed explanation and formulas

### RSI — Relative Strength Index (Wilder, 1978), default n = 14
```
Δ_t = C_t − C_{t−1}
gain_t = max(Δ_t, 0) ; loss_t = max(−Δ_t, 0)
avg_gain_n = SMA(gain, n) over first n changes   (seed)
avg_loss_n = SMA(loss, n)
then (Wilder smoothing):
avg_gain_t = (avg_gain_{t−1} × (n − 1) + gain_t) / n
avg_loss_t = (avg_loss_{t−1} × (n − 1) + loss_t) / n
RS  = avg_gain / avg_loss
RSI = 100 − 100 / (1 + RS)
edge cases: avg_loss = 0 and avg_gain > 0 → RSI = 100 ; both 0 → RSI = 50 (convention)
```
- Levels: > 70 overbought, < 30 oversold (Wilder). In bull markets RSI tends to range 40–80;
  in bear markets 20–60 (Andrew Cardwell's range rules **[Opinion]**).
- **Divergence**: price makes a higher high while RSI makes a lower high → bearish
  divergence (mirror for bullish). Code: compare RSI values at the two confirmed price swing points.
- Example (n = 3 for illustration): closes 100, 102, 101, 104 → gains 2,0,3 / losses 0,1,0 →
  avg_gain 1.667, avg_loss 0.333 → RS 5 → **RSI 83.3**.

### MACD (Appel), default (12, 26, 9)
```
MACD_line   = EMA(C, 12) − EMA(C, 26)
signal_line = EMA(MACD_line, 9)
histogram   = MACD_line − signal_line
signals: bullish cross = cross_up(MACD_line, signal_line); zero-line cross = MACD_line crosses 0
```
- Histogram shrinking = momentum fading. Divergences used as with RSI.
- Example: EMA12 = 1,052, EMA26 = 1,040 → MACD = 12; signal = 9 → histogram = **+3** (bullish momentum).

### Stochastic oscillator (Lane), default (14, 3, 3)
```
%K_raw = (C − LL_n) / (HH_n − LL_n) × 100        # HH/LL = highest high / lowest low over n bars
         if HH_n == LL_n → 50 (convention)
fast: %K = %K_raw ; %D = SMA(%K, 3)
slow (most platforms "14,3,3"): %K_slow = SMA(%K_raw, 3) ; %D_slow = SMA(%K_slow, 3)
levels: > 80 overbought, < 20 oversold
```
Example: HH14 = 520, LL14 = 480, C = 510 → %K_raw = **75**.

### Stochastic RSI
```
StochRSI = (RSI − min(RSI, n)) / (max(RSI, n) − min(RSI, n))   (n = 14), then %K = SMA(·,3), %D = SMA(%K,3)
```

### ADX / DMI (Wilder), n = 14
```
TR  = max(H − L, |H − C_prev|, |L − C_prev|)
+DM = H − H_prev  if (H − H_prev) > (L_prev − L) and (H − H_prev) > 0 else 0
−DM = L_prev − L  if (L_prev − L) > (H − H_prev) and (L_prev − L) > 0 else 0
TR_n, +DM_n, −DM_n = Wilder-smoothed sums:  X_n,t = X_n,t−1 − X_n,t−1/n + X_t   (seed = sum of first n)
+DI = 100 × +DM_n / TR_n ;  −DI = 100 × −DM_n / TR_n
DX  = 100 × |+DI − −DI| / (+DI + −DI)
ADX = Wilder average of DX over n (seed = mean of first n DX values)
```
- ADX > 25 = trending; < 20 = weak/range **[Opinion — common thresholds]**. Direction from +DI vs −DI.

### Rate of Change / Momentum
```
ROC_n = (C_t / C_{t−n} − 1) × 100 ;  MOM_n = C_t − C_{t−n}
```
**Coppock Curve** (Coppock, 1962; monthly data, designed for long-term index bottoms)
```
coppock_t = WMA_10( ROC_14 + ROC_11 )        # on monthly closes; ROC in %; WMA = 10-month weighted MA
signal (classic): buy when the curve turns up from below zero; it has no sell rule   [Strategy]
```
Edge cases: needs ≥ 24 monthly bars; few signals (once every several years), so the sample is too
small to prove anything for Indian indices — treat as context for long-term allocation **[Opinion]**.

**Relative strength vs index (Mansfield-style)**
```
RS_ratio = close_stock / close_nifty
mansfield_RS = (RS_ratio / SMA(RS_ratio, 52 weeks) − 1) × 100
```

### CCI — Commodity Channel Index (Lambert), n = 20
```
TP = (H + L + C) / 3
CCI = (TP − SMA(TP, n)) / (0.015 × MeanDeviation(TP, n))
MeanDeviation = (1/n) Σ |TP_i − SMA(TP, n)|
```
±100 thresholds.

### Williams %R, n = 14
```
%R = (HH_n − C) / (HH_n − LL_n) × −100        # range −100..0 ; > −20 overbought, < −80 oversold
```

### Money Flow Index (volume-weighted RSI), n = 14
```
TP = (H + L + C)/3 ; raw_MF = TP × V
positive_MF = Σ raw_MF where TP > TP_prev ; negative_MF = Σ raw_MF where TP < TP_prev
MFI = 100 − 100 / (1 + positive_MF / negative_MF)
```

## How to use it in trading/investing
**[Strategy]** examples (backtest first):
- **RSI pullback in uptrend**: `close > SMA200` and RSI(14) dips below 40 then crosses back
  above 40 → long; stop below swing low.
- **RSI(2) mean reversion** (Larry Connors): `close > SMA200` and RSI(2) < 10 → buy; exit
  when close > SMA5.
- **MACD trend**: long when MACD crosses above signal while both above zero and ADX > 20.
- **Momentum ranking (positional)**: rank Nifty 500 stocks by 6- and 12-month ROC (skip last
  month), hold top decile, rebalance monthly — academic momentum effect (Jegadeesh & Titman)
  also documented in India **[Fact — studies exist; magnitude varies]**.
- **ADX filter**: use breakout systems only when ADX rising above 20–25; use oscillators
  (RSI/Stochastic) only when ADX < 20.

## Common mistakes
- Shorting just because RSI > 70 in a strong uptrend.
- Using different smoothing (SMA vs Wilder) than the reference platform.
- Calling divergences on unconfirmed swing points.
- Too many correlated oscillators (RSI, Stochastic, CCI tell similar stories).

## Sources
- Coppock, E. S. C. (1962), "Practical Relative Strength Charting", *Barron's* — Coppock Curve.
- Wilder, J. W. *New Concepts in Technical Trading Systems* (1978) — RSI, ADX/DMI, ATR, Parabolic SAR
- Appel, G. *Technical Analysis: Power Tools for Active Investors* (2005) — MACD
- StockCharts ChartSchool — RSI: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/relative-strength-index-rsi
- StockCharts — MACD: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/macd-moving-average-convergence-divergence-oscillator
- StockCharts — ADX: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-directional-index-adx
- StockCharts — Stochastic oscillator: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/stochastic-oscillator-fast-slow-and-full
- Connors, L. & Alvarez, C. *Short Term Trading Strategies That Work* (2008) — RSI(2)
- Jegadeesh, N. & Titman, S. (1993), "Returns to Buying Winners and Selling Losers", *Journal of Finance* 48(1)
- NSE Indices — Nifty200 Momentum 30 methodology (momentum in India): https://www.niftyindices.com/indices/equity/strategy-indices/nifty200-momentum-30-index
