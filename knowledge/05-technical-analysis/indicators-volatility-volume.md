# Volatility and Volume Indicators (Bollinger, ATR, Keltner, Supertrend, VWAP, OBV, Parabolic SAR)

## Summary
**Volatility** indicators measure how much price moves: **ATR** (average true range) for
stop and position sizing, **Bollinger Bands** (MA ± k standard deviations) for squeezes and
mean reversion, **Keltner Channels** and **Supertrend** (ATR-based) for trend following.
**Volume** indicators show participation: **VWAP** (intraday fair-price benchmark), **OBV**,
**A/D line**, **Chaikin Money Flow**, **volume profile**. **India VIX** measures expected
Nifty volatility.

## Detailed explanation and formulas

### ATR — Average True Range (Wilder), n = 14
```
TR_t  = max(H_t − L_t, |H_t − C_{t−1}|, |L_t − C_{t−1}|)      # first bar: H − L
ATR_n = SMA(TR, n) for seed, then ATR_t = (ATR_{t−1} × (n − 1) + TR_t) / n
ATR% = ATR / C × 100
```
Example: H 515, L 498, prev C 520 → TR = max(17, 5, 22) = **22**.

### Bollinger Bands (John Bollinger), (20, 2)
```
middle = SMA(C, 20)
σ      = population standard deviation of C over 20 bars (Bollinger uses population, ddof = 0)
upper  = middle + 2σ ; lower = middle − 2σ
%B        = (C − lower) / (upper − lower)
bandwidth = (upper − lower) / middle × 100
squeeze   = bandwidth at its lowest in 120 bars (or BB inside Keltner channel — "TTM squeeze")
```
Example: SMA20 = 1,000, σ = 20 → bands 960–1,040; close 1,030 → %B = 0.875.

### Keltner Channels (modern, Linda Raschke version)
```
middle = EMA(C, 20) ; upper = middle + 2 × ATR(10) ; lower = middle − 2 × ATR(10)
```

### Supertrend, (ATR period 10, multiplier 3) — popular in India
```
hl2 = (H + L) / 2
basic_upper = hl2 + m × ATR ; basic_lower = hl2 − m × ATR
final_upper_t = basic_upper_t if (basic_upper_t < final_upper_{t−1} or C_{t−1} > final_upper_{t−1}) else final_upper_{t−1}
final_lower_t = basic_lower_t if (basic_lower_t > final_lower_{t−1} or C_{t−1} < final_lower_{t−1}) else final_lower_{t−1}
trend: if previous supertrend == final_upper_{t−1}:
           supertrend_t = final_upper_t if C_t <= final_upper_t else final_lower_t   (flip to up)
       else:
           supertrend_t = final_lower_t if C_t >= final_lower_t else final_upper_t   (flip to down)
signal: buy when C crosses above supertrend (line switches to lower band); sell on reverse
```
**[Fact]** ATR used in Supertrend is commonly Wilder's RMA; some platforms use SMA — results differ.

### Parabolic SAR (Wilder), step 0.02, max 0.2
```
SAR_{t+1} = SAR_t + AF × (EP − SAR_t)
EP = extreme point (highest high in uptrend, lowest low in downtrend)
AF starts 0.02, +0.02 each new EP, capped at 0.20; reset on reversal
uptrend: SAR cannot be above the prior two lows; reverse when L < SAR
```

### Donchian Channel (n = 20)
```
upper = max(H, n) ; lower = min(L, n) ; middle = (upper + lower)/2
Turtle rule: buy on break of 20-day high (exclude current bar)
```

### Historical volatility
```
r_t = ln(C_t / C_{t−1})
HV_n (annualised) = stdev(r, n, ddof=1) × √252 × 100
```
**[Fact]** India uses ~250–252 trading days per year.

### India VIX
- **[Fact]** Computed by NSE from Nifty option order-book prices (near and next month),
  using the CBOE VIX methodology adapted to India; expresses expected annualised 30-day
  volatility in %. `expected_30d_move ≈ VIX / √12` (e.g., VIX 14 → ~4.0% in a month).

### VWAP — Volume Weighted Average Price (intraday, resets each session)
```
TP_i = (H_i + L_i + C_i) / 3     (or trade prices if tick data)
VWAP_t = Σ_{i=session start..t} TP_i × V_i / Σ V_i
bands: VWAP ± k × sqrt( Σ V_i (TP_i − VWAP)^2 / Σ V_i ), k = 1, 2
anchored VWAP: same formula starting from a chosen event bar (results day, swing low)
```
Example (3 bars): (500, 10k), (502, 20k), (504, 10k) → VWAP = (5,000,000 + 10,040,000 +
5,040,000)/40,000 = **₹502.0**.

### OBV — On-Balance Volume (Granville)
```
OBV_t = OBV_{t−1} + V_t if C_t > C_{t−1} ; − V_t if C_t < C_{t−1} ; else OBV_{t−1}
```
Divergence between OBV and price used as a warning.

### Accumulation/Distribution line and Chaikin Money Flow (CMF, n = 20)
```
MFM = ((C − L) − (H − C)) / (H − L)      # money flow multiplier, 0 if H == L
MFV = MFM × V
AD_t = AD_{t−1} + MFV_t
CMF = Σ_n MFV / Σ_n V
```

### Volume profile (session/visible range)
```
bucket prices into bins (e.g., tick × k); volume_at_price[bin] += V (distribute bar volume across its range)
POC = bin with max volume
value_area = smallest set of bins around POC containing 70% of volume → VAH, VAL
```

## How to use it in trading/investing
**[Strategy]** examples:
- **ATR stops**: stop = entry − 2×ATR (long). Position size from ATR (see [risk management](risk-management-position-sizing.md)).
- **Bollinger squeeze breakout**: bandwidth at 6-month low, then close outside band with
  volume → enter in breakout direction.
- **Bollinger mean reversion** (range markets, ADX < 20): buy at lower band + bullish candle;
  target middle band.
- **VWAP intraday**: longs only above VWAP, shorts below; buy pullbacks to VWAP in trend days.
  Institutions benchmark execution to VWAP.
- **Supertrend (10,3)** as a trailing stop for swing trades.
- **India VIX** filter: reduce size when VIX is high or rising sharply; option sellers avoid
  short premium after VIX spikes without hedges.

## Common mistakes
- Treating touching a Bollinger band as a reversal signal in trends ("walking the band").
- Using VWAP across days without resetting (unless anchored deliberately).
- ATR stops too tight on volatile small caps; forgetting gap risk.

## Sources
- Bollinger, J. *Bollinger on Bollinger Bands* (2001); https://www.bollingerbands.com/bollinger-bands
- Wilder, J. W. *New Concepts in Technical Trading Systems* (1978) — ATR, Parabolic SAR
- Granville, J. *New Key to Stock Market Profits* (1963) — OBV
- StockCharts ChartSchool — ATR: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-true-range-atr-and-average-true-range-percent-atrp
- StockCharts — VWAP: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/volume-weighted-average-price-vwap
- StockCharts — Chaikin Money Flow: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/chaikin-money-flow-cmf
- NSE — India VIX white paper / methodology: https://www.nseindia.com/products-services/indices-indiavix
- TradingView Pine reference — ta.supertrend: https://www.tradingview.com/pine-script-reference/v5/#fun_ta.supertrend
