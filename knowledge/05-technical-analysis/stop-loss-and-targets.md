# Stop Loss and Target Methods

## Summary
A **stop loss** defines where the trade idea is wrong; a **target** defines where to take
profit. Both should come from **market structure or volatility**, not from how much money
you want to make. Common stop methods: **structure (swing low/high), ATR multiple,
percentage, moving average/indicator, time stop, chandelier/trailing**. Common target
methods: **R-multiple (reward:risk), next S/R or liquidity, measured move, Fibonacci
extension, ATR multiple, trailing exit**. Position size is then derived from the stop
distance (see [risk management](risk-management-position-sizing.md)).

## Detailed explanation and formulas (long trades; mirror for shorts)

### Stop-loss methods
| Method | Formula | Notes |
|---|---|---|
| **Structure** | `stop = swing_low − buffer` ; `buffer = max(0.1×ATR, k ticks)` | Most logical; invalidation point |
| **ATR** | `stop = entry − m × ATR(14)`, m = 1.5–3 (swing), 0.5–1 × ATR(5-min, 14) (intraday) | Adapts to volatility |
| **Percentage** | `stop = entry × (1 − p)` (e.g., p = 7–8% O'Neil rule) | Simple; ignores volatility |
| **Pattern** | Below pattern low/neckline/flag low/OB low | See [chart patterns](chart-patterns.md) |
| **Indicator** | Close below EMA20 / Supertrend / Parabolic SAR | Often used for trailing |
| **Volatility-band** | Below lower Keltner/Bollinger band | |
| **Time stop** | Exit if trade hasn't moved ≥ 1R within N bars | Frees capital |
| **Intraday cut-off** | Exit all by 15:15 IST | Avoid broker auto square-off |
| **Max loss per day** | Stop trading after −3R or −2% of capital in a day | Behavioural protection |

**Chandelier exit (Chuck LeBeau), trailing**
```
long_stop_t  = max( HH_22 − 3 × ATR(22), long_stop_{t−1} )   # never moves down
short_stop_t = min( LL_22 + 3 × ATR(22), short_stop_{t−1} )
```

**ATR trailing stop**
```
trail_t = max(trail_{t−1}, close_t − m × ATR_t)
```

**Breakeven rule** **[Strategy]**: move stop to entry (+ costs) once price reaches +1R.

### Target methods
| Method | Formula |
|---|---|
| **R-multiple** | `R = entry − stop` ; `target = entry + k × R` (k = 1.5, 2, 3) |
| **S/R / liquidity** | Next resistance zone / previous day or swing high / equal highs (minus a small buffer) |
| **Measured move** | Pattern height added to breakout (see patterns) |
| **Fibonacci extension** | `target = B + (B − A) × (e − 1)` for e = 1.272, 1.618 (A = swing low, B = swing high, entry after retracement) — or projection `C + (B − A) × e` from retracement low C |
| **ATR target** | `target = entry + m × ATR` |
| **Pivot levels** | R1/R2 for intraday |
| **Partial exits** | e.g., 50% at 1.5R, rest trailed with chandelier |
| **Options** | Underlying-based targets; or premium-based (e.g., +50% / −30%) |

### Expected value of a stop/target choice
```
expectancy_R = win_rate × avg_win_R − (1 − win_rate) × avg_loss_R
breakeven_win_rate = 1 / (1 + RR)       # RR = avg_win_R / avg_loss_R
```
Example: RR = 2 → breakeven win rate = 33.3%. Win rate 40%, avg win 2R, avg loss 1R →
expectancy = 0.8 − 0.6 = **+0.2R per trade** (before costs).

### Complete example (INR, swing)
Stock ₹480; swing low ₹462; ATR(14) ₹9. Structure stop = 462 − 0.1×9 ≈ **₹461.1** →
round down to tick ₹461.10. R = 480 − 461.10 = ₹18.90. Targets: 2R = **₹517.80**; next
resistance ₹512 → choose ₹511.50 (just below) → RR = 31.5/18.9 = 1.67 (acceptable if
strategy win rate > 37.5%).

## How to use it in trading/investing
- **[Strategy]** Decide stop before entry; place it as a real order (SL/GTT).
- Never widen a stop after entry; only tighten.
- For gap risk (overnight, results), reduce size because the stop may fill far below.
- Long-term investors: use **thesis-based stops** (e.g., ROCE falls below 12% two years running,
  governance flag) instead of price stops, plus position size limits.

## Common mistakes
- Stops at obvious round numbers or exactly at swing lows (stop hunts).
- Stops too tight for the stock's volatility (< 1×ATR on daily).
- Targets based on hope; no time stop; moving to breakeven too early (choked by noise).

## Sources
- Tharp, V. *Trade Your Way to Financial Freedom* (2nd ed., 2006) — R-multiples, expectancy
- LeBeau, C. & Lucas, D. *Technical Traders Guide to Computer Analysis of the Futures Markets* (1992) — chandelier exit
- O'Neil, W. *How to Make Money in Stocks* — 7–8% loss-cutting rule
- StockCharts ChartSchool — Chandelier exit: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/chandelier-exit
- Investopedia — Stop-loss order: https://www.investopedia.com/terms/s/stop-lossorder.asp
- Zerodha Varsity — Risk management & trading psychology: https://zerodha.com/varsity/
