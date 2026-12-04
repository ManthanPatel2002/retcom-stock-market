# Price Action — Market Structure, Ranges, Breakouts, Bar Patterns, Gaps (code-ready)

## Summary
Price action means reading **raw price (OHLC) structure** without lagging indicators:
swing highs and lows, trend structure (higher highs / higher lows), ranges, breakouts and
false breakouts, bar patterns (inside bar, outside bar, NR7, pin bar) and gaps. These are
the building blocks behind chart patterns, candlesticks and SMC
([chart patterns](chart-patterns.md), [candles](candlestick-patterns.md),
[SMC](smart-money-concepts.md)). For an engine, each concept must be an **exact rule with
no look-ahead**. **[Fact]** Swing points are only known after `k` bars have closed. Using
them earlier is look-ahead bias. Swing-point and pivot basics are in
[support/resistance/trend](support-resistance-trend-volume.md).

## Detailed explanation

### 1. Swing points (ZigZag variant with ATR filter)
```
fractal swing (k-bar): see support-resistance-trend-volume.md, confirmed at i + k
ATR-ZigZag (fewer, more meaningful swings):
  direction = up; extreme = high[0]
  for each bar t:
    if direction == up:
        if high[t] > extreme: extreme = high[t]; ext_idx = t
        elif extreme − low[t] ≥ m × ATR14[t]:  record swing_high(ext_idx, extreme); direction = down; extreme = low[t]
    else: mirror logic for swing_low
  m = 2–3 (daily), 1.5–2 (intraday)   ; swing is confirmed at bar t, not at ext_idx
```

### 2. Market structure states
```
HH = swing_high > previous swing_high ; HL = swing_low > previous swing_low (LH, LL mirror)
uptrend    : last swing high is HH and last swing low is HL
downtrend  : LH and LL
range      : otherwise, or price inside [last swing low, last swing high] for ≥ 15 bars with ADX < 20
structure break (bullish): close > last LH in a downtrend   → "change of character"
```

### 3. Range detection and breakout
```
range over n bars (n = 20 daily / 30 on 5-min): R_high = max(high), R_low = min(low)
is_range if (R_high − R_low) / ATR14 ≤ 4  AND  at least 2 touches of each side within 0.25 ATR
breakout_up  : close > R_high + 0.1 × ATR  AND volume ≥ 1.5 × avg_vol(20)
false_break  : breakout_up and close back inside the range within 1–3 bars
```
**[Strategy]** Two playbooks from the same data:
- **Breakout**: buy on the breakout close (or a retest of R_high holding). Stop at R_mid or
  below the breakout bar's low. Measured target = range height added to R_high.
- **Failed breakout (trap)**: after a false break up, short on a close back inside. Stop above
  the false-break high. Target = R_low. **[Opinion]** False breaks often give sharper moves
  than true ones, because trapped traders exit.

### 4. Bar patterns
| Pattern | Rule | Meaning / use |
|---|---|---|
| **Inside bar (IB)** | `high ≤ prev_high and low ≥ prev_low` | Contraction; trade the break of the mother bar |
| **Outside bar** | `high > prev_high and low < prev_low` | Expansion; close direction matters |
| **NR7** | range = smallest of last 7 bars | Volatility contraction → expansion often follows (Crabel) |
| **NR4 + IB** ("NR4IB") | both | Tighter version |
| **Pin bar** | wick ≥ 2× body and ≥ 60% of range; close in top/bottom third | Rejection at a level (only meaningful at S/R) |
| **Wide-range bar (WRB)** | range ≥ 2 × ATR14 | Momentum or climax; context decides |
| **Two-bar reversal** | big down bar followed by up bar closing above its midpoint | Short-term reversal at support |

### 5. Gap rules (daily)
```
gap_pct = (open_t − close_{t−1}) / close_{t−1} × 100
gap_up if gap_pct ≥ 0.5% (index) / 1.5% (stock) ; gap_filled if low_t ≤ close_{t−1} (same day)
types: breakaway (out of a range, volume high), runaway (mid-trend), exhaustion (after a long move, high volume, filled soon)
```
**[Opinion]** "All gaps get filled" is false as a trading rule. Breakaway gaps on results
with volume often never fill. Small gaps in indices fill more often. Measure per instrument.

### 6. Opening range (intraday)
```
OR = high/low of first N minutes (N = 15 or 30) after 09:15 IST
ORB long: price > OR_high + buffer (0.05–0.1% or 0.1 ATR_5min) after OR completes
stop: OR_low or OR_mid ; target: 1.5–2 × OR height, or previous day high ; exit by 15:15
filter: skip if OR height > 1.2 × ATR14_daily × 0.5 (too wide) or gap > 2% (unless gap-and-go setup)
```

### 7. Key reference levels (auto-computed every day)
Previous day high/low/close (PDH/PDL/PDC), previous week and month highs and lows, 52-week
high/low, all-time high, round numbers (multiples of 100/500/1,000 for indices; ₹50/₹100
for stocks), VWAP and the opening range. Store them as a "levels" table with a type and
strength score (touches × timeframe weight).

## Formulas / examples (INR)
Daily chart, stock range ₹480–₹520 over 24 sessions, ATR ₹10 → (520 − 480)/10 = 4 ✔ range,
3 touches each side. Day 25 closes ₹523.5 (> 520 + 1.0) on 2.1× volume → breakout.
Entry next open ₹524, stop ₹509 (below breakout bar low, 1.5 ATR) → 1R = ₹15. Measured target =
520 + 40 = ₹560 → 2.4R ✔. If day 26 closes ₹517 (back inside) → false break: exit long. An
optional short has its stop above ₹526.

## How to use it in trading/investing
- Combine structure with a **regime filter**: breakouts work better in an up regime with
  healthy breadth; failed-breakout fades work better in ranges ([framework](../20-recommendation-playbooks/recommendation-framework.md)).
- Use higher-timeframe structure for direction and lower for timing ([multi-timeframe](multi-timeframe-analysis.md)).
- Every rule here has parameters (k, m, n, thresholds). Fix them before backtesting and report
  sensitivity ([robustness](../17-quant/robustness-testing.md)).

## Common mistakes
- Drawing swings by eye after the fact (hindsight). The code must confirm swings with a lag.
- Treating every pin bar or inside bar as a signal; without location (S/R) they are noise.
- Ignoring circuit-limit days (artificial highs/lows) and corporate-action gaps (unadjusted data).

## Sources
- Crabel, T. *Day Trading with Short Term Price Patterns and Opening Range Breakout* (1990) — NR7, ORB.
- Brooks, A. *Trading Price Action: Trends / Ranges / Reversals* (2012) — bar-by-bar structure.
- Bulkowski, T. *Encyclopedia of Chart Patterns* (2nd ed.) — gap and breakout statistics (US data).
- Edwards, R. & Magee, J. *Technical Analysis of Stock Trends* — gaps, ranges.
- NSE — Price band / circuit rules: https://www.nseindia.com/
