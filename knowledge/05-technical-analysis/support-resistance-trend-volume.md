# Support, Resistance, Trend and Volume

## Summary
**Support** is a price zone where buying has repeatedly stopped declines; **resistance** is
where selling has stopped advances. When broken, they often swap roles (**polarity**).
A **trend** is a series of higher highs/higher lows (uptrend) or lower highs/lower lows
(downtrend), identified with swing points, trendlines or moving averages (Dow Theory).
**Volume** confirms moves: strong trends and genuine breakouts usually come with rising volume.

## Detailed explanation

### Support & resistance (S/R) sources
- Prior swing highs/lows; congestion (range) zones; gaps; round numbers (e.g., Nifty 25,000);
  previous day/week/month high-low-close; moving averages (50/200 DMA); pivot points; VWAP;
  Fibonacci retracements; high-volume nodes (volume profile); option OI strikes.
- S/R are **zones**, not exact lines; more touches and higher timeframes = stronger.

### Trend (Dow Theory basics) **[Fact — historical theory]**
1. Market discounts everything. 2. Three trends: primary (months–years), secondary
(weeks–months corrections), minor (days). 3. Primary trend has three phases:
accumulation, public participation, distribution. 4. Averages must confirm each other.
5. Volume confirms the trend. 6. Trend persists until clear reversal signals.

### Volume concepts
- Breakout on volume ≥ 1.5–2× average is more reliable **[Opinion]**.
- Falling volume in a pullback inside an uptrend is healthy.
- Volume climax (very high volume after a long move) can mark exhaustion.
- India-specific: **delivery %** (see [NSE/BSE data](../02-official-sources/nse-bse-overview.md)).

## Formulas / examples (INR)

**Swing high/low detection (fractal, code-ready)**
```
swing_high at i if high[i] == max(high[i−k : i+k+1])      # k = 2 (5-bar fractal) or 3–5
swing_low  at i if low[i]  == min(low[i−k : i+k+1])
# confirmed only after k bars → avoid look-ahead in backtests
```

**Trend classification**
```
uptrend   if last two swing highs rising AND last two swing lows rising
downtrend if both falling
else range
alt: uptrend if close > EMA50 > EMA200 and EMA50 slope > 0
```

**Classic floor pivot points (from previous day H, L, C)**
```
P  = (H + L + C) / 3
R1 = 2P − L        S1 = 2P − H
R2 = P + (H − L)   S2 = P − (H − L)
R3 = H + 2(P − L)  S3 = L − 2(H − P)
```
Example: H 25,200, L 24,900, C 25,100 → P = 25,066.67; R1 = 25,233.33; S1 = 24,933.33;
R2 = 25,366.67; S2 = 24,766.67.

**Camarilla (variant)**: `R4 = C + (H−L)×1.1/2`, `R3 = C + (H−L)×1.1/4`, `S3 = C − (H−L)×1.1/4`, `S4 = C − (H−L)×1.1/2`.

**Fibonacci retracement of a swing from A (low) to B (high)**
```
level(r) = B − (B − A) × r,   r ∈ {0.236, 0.382, 0.5, 0.618, 0.786}
extension(e) = B + (B − A) × (e − 1),  e ∈ {1.272, 1.618, 2.0}   (from B)
```
Example: swing ₹400 → ₹500: 38.2% = ₹461.8, 50% = ₹450, 61.8% = ₹438.2.
**[Opinion]** Fibonacci levels have no proven physical basis; they work partly as
self-fulfilling reference points.

**S/R zone clustering**
```
collect swing points over lookback N; cluster prices within tolerance (e.g., 0.5×ATR or 1%);
zone_strength = touches × recency_weight × timeframe_weight
```

**Trendline**
```
line through two swing lows (t1,p1),(t2,p2): slope m = (p2−p1)/(t2−t1); value(t) = p1 + m(t − t1)
break if close < value(t) − buffer
```

**Relative volume (RVOL)**
```
RVOL = volume_today / SMA(volume, 20)
intraday RVOL(t) = cum_volume_until_t / average cum_volume_until_t (same time, last 20 days)
```

**Breakout rule (code-ready)**
```
breakout_long = close > resistance_zone_top × (1 + buffer) and RVOL ≥ 1.5
```

## How to use it in trading/investing
- **[Strategy]** Buy near support in uptrends with stop below the zone; sell/short near
  resistance in downtrends; trade breakouts with volume confirmation; wait for retest.
- **[Strategy]** Place stops beyond zones (with ATR buffer), not exactly at round numbers
  where stops cluster (see [smart money concepts](smart-money-concepts.md)).
- Use S/R for targets: next opposite zone.

## Common mistakes
- Drawing too many lines; treating zones as exact prices.
- Using unconfirmed swing points (look-ahead bias).
- Trading breakouts on low volume (false breakouts are common).

## Sources
- Murphy, J. *Technical Analysis of the Financial Markets*, Ch. 2 (Dow Theory), Ch. 4 (trend), Ch. 7 (volume)
- Edwards, R. & Magee, J. *Technical Analysis of Stock Trends* (1948; later editions)
- StockCharts ChartSchool — Support and resistance: https://chartschool.stockcharts.com/table-of-contents/chart-analysis/support-and-resistance
- StockCharts — Pivot points: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/pivot-points
- Investopedia — Fibonacci retracement: https://www.investopedia.com/terms/f/fibonacciretracement.asp
- Zerodha Varsity — Support & resistance: https://zerodha.com/varsity/chapter/support-resistance/
