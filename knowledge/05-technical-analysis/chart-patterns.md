# Chart Patterns

## Summary
Chart patterns are recurring price shapes formed by swing highs and lows. **Reversal
patterns** (head & shoulders, inverse H&S, double top "M", double bottom "W", triple
top/bottom, rounding bottom) signal a possible trend change. **Continuation patterns**
(flags, pennants, triangles, rectangles, wedges, cup & handle) signal a pause before the
trend resumes. Each has a **trigger** (breakout of a neckline/boundary), a **measured-move
target**, and an **invalidation level** for the stop. Success rates quoted in books vary and
are **[Uncertain]** — always confirm with volume and backtest on Indian data.

## Detailed explanation and formulas (INR examples inline)

Notation: swing points from [support-resistance](support-resistance-trend-volume.md)
(fractal k bars, confirmed). `tol` = similarity tolerance, e.g., `max(1.5%, 0.5×ATR)`.
All rules below describe the **bullish/bearish** version; mirror for the opposite.

### 1. Head & Shoulders (H&S) — bearish reversal
- Prior uptrend. Three swing highs: Left shoulder (LS), Head (H, highest), Right shoulder
  (RS); two troughs T1, T2 between them define the **neckline**.
```
conditions:
  H > LS and H > RS
  |LS − RS| / H ≤ tol                       (shoulders similar height)
  T1, T2 = lows between LS–H and H–RS
  neckline(t) = line through T1, T2
trigger: close < neckline(t) (optionally with RVOL ≥ 1.3)
target  = neckline_at_break − (H − neckline_at_head_time)
stop    = above RS (conservative) or above neckline retest high
```
Example: LS ₹520, H ₹560, RS ₹522, neckline flat ₹500 → target = 500 − 60 = **₹440**;
stop ₹525.
- Volume typically highest at LS/H, lower on RS **[Opinion — classic description]**.

### 2. Inverse H&S — bullish reversal
Mirror: three lows, middle lowest; breakout above neckline; target = neckline + (neckline − head).

### 3. Double top ("M") — bearish reversal
```
two swing highs P1, P2 with |P1 − P2| / P1 ≤ tol, separated by ≥ m bars (e.g., 10)
trough V between them (neckline = V)
prior uptrend; trigger: close < V
target = V − (avg(P1,P2) − V);   stop: above max(P1, P2)
```
Example: P1 ₹1,200, P2 ₹1,195, V ₹1,100 → target ≈ **₹1,002.5**.

### 4. Double bottom ("W") — bullish reversal
```
two swing lows L1, L2 similar (tol), peak Pk between (neckline)
prior downtrend; trigger: close > Pk
target = Pk + (Pk − avg(L1, L2));  stop below min(L1, L2)
```
Example: L1 ₹300, L2 ₹305, Pk ₹340 → target = 340 + 37.5 = **₹377.5**; stop ₹298.
Bullish detail: second low on lower volume and/or RSI higher low (divergence) **[Opinion]**.

### 5. Triple top / triple bottom
Same as double, with three similar extremes. Targets measured the same way.

### 6. Triangles
| Type | Upper line | Lower line | Bias |
|---|---|---|---|
| Ascending | Flat (resistance) | Rising lows | Bullish |
| Descending | Falling highs | Flat (support) | Bearish |
| Symmetrical | Falling highs | Rising lows | Continuation of prior trend (direction of breakout) |
```
fit lines through ≥ 2 swing highs and ≥ 2 swing lows (≥ 5 touches total preferred)
slopes: ascending: |m_upper| ≈ 0, m_lower > 0 ; descending: m_upper < 0, |m_lower| ≈ 0
height = upper − lower at pattern start
target = breakout_price ± height
breakout should occur before ~75% of the distance to the apex [Opinion — Edwards & Magee]
```

### 7. Flags and pennants — continuation
```
flagpole: move ≥ X% (e.g., ≥ 8–10% for daily) in ≤ N bars (e.g., 5–10), high volume
flag: small channel against the trend, depth ≤ 50% of pole (ideally ≤ 38%), 5–20 bars, volume falling
pennant: small symmetrical triangle instead of a channel
trigger: close beyond flag boundary in pole direction
target = breakout_price ± pole_length
stop  = other side of the flag
```
Example: pole ₹200 → ₹250 (₹50); flag drifts to ₹238; breakout at ₹245 → target **₹295**.

### 8. Rectangle (range)
Horizontal S and R; target = breakout ± range height.

### 9. Wedges
- **Rising wedge**: both lines rising, converging (upper slope < lower slope) → bearish.
- **Falling wedge**: both falling, converging → bullish.
Target: usually the start of the wedge.

### 10. Cup & handle — bullish continuation (William O'Neil)
```
cup: U-shaped base 7–65 weeks (daily: 30+ bars), depth 12–35% (up to 50% in bear markets)
handle: pullback in upper half of cup, depth ≤ 12–15%, 1–4 weeks, volume drying up
pivot (buy point) = handle high + small buffer;  breakout volume ≥ 1.4–1.5× average
target = pivot + cup depth (classic measured move); O'Neil used ~20–25% profit rule
stop: 7–8% below buy point (CAN SLIM rule)
```

### 11. Rounding bottom / saucer; V-reversal; broadening patterns
Less precise; mention for completeness.

### Gap types
- Common gap (filled quickly), breakaway gap (starts trend, on volume), runaway gap (mid-trend),
  exhaustion gap (end of trend). `gap_up = open > prev_high`.

## How to use it in trading/investing
- **[Strategy]** Trade only patterns aligned with higher-timeframe trend (except reversal
  patterns after extended moves); require volume confirmation; enter on breakout or retest.
- **[Strategy]** Reward:risk ≥ 2 using measured target vs pattern invalidation stop.
- Automating: pattern detection algorithms must use only confirmed swings; label pattern
  start/end; store hits and outcomes to measure actual Indian success rates.

## Common mistakes
- Seeing patterns everywhere (confirmation bias); entering before the trigger.
- Ignoring the prior trend (a "double bottom" in an uptrend is not a reversal).
- Fixed targets without checking the next S/R zone.

## Sources
- Edwards, R. & Magee, J. *Technical Analysis of Stock Trends* — the classic pattern reference
- Bulkowski, T. *Encyclopedia of Chart Patterns* (2nd ed., 2005) — statistics on pattern performance (US data)
- O'Neil, W. *How to Make Money in Stocks* (4th ed., 2009) — cup with handle, CAN SLIM
- Murphy, J. *Technical Analysis of the Financial Markets*, Ch. 5–6
- StockCharts ChartSchool — Chart patterns: https://chartschool.stockcharts.com/table-of-contents/chart-analysis/chart-patterns
- Lo, A., Mamaysky, H., Wang, J. (2000), "Foundations of Technical Analysis", *Journal of Finance* 55(4) — algorithmic pattern detection study
