# CPR, Ichimoku, Elliott Wave, Heikin-Ashi and Renko

## Summary
These are tools that Indian retail traders use widely. The engine must be able to compute
them exactly, even where the evidence is weak. **Central Pivot Range (CPR)** is a pivot-
based intraday level set; its width is used to guess trend vs range days. **Ichimoku** is a
complete trend system of five lines from mid-points of high/low ranges. **Elliott Wave**
describes trends as 5-wave impulses and 3-wave corrections; it has three hard rules, but
counts are subjective. **Heikin-Ashi** and **Renko** are noise-reducing chart
transformations. Do not backtest on their synthetic prices. Classic pivots, Camarilla and
Fibonacci levels are in [support/resistance/trend](support-resistance-trend-volume.md).
**[Opinion]** The strategy comparison rates Fibonacci, Elliott and harmonics as "no robust
evidence" ([strategy comparison](strategy-comparison.md)). Use these tools as level
generators or filters, and validate any rule that uses them.

## Detailed explanation

### 1. Central Pivot Range (CPR)
```
P  = (H + L + C) / 3          (previous session)
BC = (H + L) / 2
TC = 2P − BC                  ; if TC < BC: swap (so TC is always the upper line)
width_pct = (TC − BC) / P × 100
narrow if width_pct < 20th percentile of last 60 sessions ; wide if > 80th percentile
```
Readings **[Opinion — popular in India, test before use]**: a narrow CPR suggests a trending
day; a wide CPR suggests a range day. Opening above TC = bullish bias, below BC = bearish
bias. "Virgin CPR" (never touched the next day) is a level of interest. Weekly and monthly
CPRs use weekly/monthly HLC.
Example: H 25,200, L 24,900, C 25,100 → P = 25,066.67, BC = 25,050.00, TC = 25,083.33,
width = **0.13%** (narrow for Nifty in most regimes).

### 2. Ichimoku Kinko Hyo (Hosoda; default 9, 26, 52)
```
Tenkan-sen (conversion) = (max(H,9) + min(L,9)) / 2
Kijun-sen  (base)       = (max(H,26) + min(L,26)) / 2
Senkou A (leading span A) = (Tenkan + Kijun) / 2, plotted 26 bars AHEAD
Senkou B (leading span B) = (max(H,52) + min(L,52)) / 2, plotted 26 bars AHEAD
Chikou (lagging span)     = close plotted 26 bars BEHIND
cloud (kumo) = area between Senkou A and B
```
Signals **[Strategy]**: bullish if price > cloud, Tenkan > Kijun, Chikou > price of 26 bars
ago, and the future cloud is green (A > B). The strong buy is a Tenkan/Kijun cross above the
cloud. The cloud's thickness is a support/resistance strength.
**Code warning [Fact]**: for a signal at bar t, use the cloud value that is **plotted at t**
(computed at t − 26). The Chikou comparison uses only past data. Plotting shifts are display
only, so don't let them leak future data.
Parameters were designed for a 6-day trading week. Some use 7/22/44 for 5-day weeks; there
is no consensus **[Opinion]**.

### 3. Elliott Wave — rules vs guidelines
**Hard rules (impulse waves 1–5)** [Fact — of the theory as defined by Frost & Prechter]:
1. Wave 2 never retraces more than 100% of wave 1.
2. Wave 3 is never the shortest of waves 1, 3, 5.
3. Wave 4 never enters the price territory of wave 1 (except in diagonals).
**Guidelines [Opinion]**: wave 3 is often 1.618 × wave 1; wave 2 retraces 50–61.8%; wave 4
retraces 23.6–38.2%; alternation (if 2 is sharp, 4 is sideways); corrections are A-B-C
(zigzag 5-3-5, flat 3-3-5, triangle 3-3-3-3-3).
**Code use**: the engine can only **validate** a proposed count against the hard rules, and
reject invalid ones. Automatic wave counting is unreliable. Use it as an invalidation level
("count wrong if price breaks X").

### 4. Heikin-Ashi
```
HA_close = (O + H + L + C) / 4
HA_open  = (HA_open_{t−1} + HA_close_{t−1}) / 2      (first bar: (O + C)/2)
HA_high  = max(H, HA_open, HA_close) ; HA_low = min(L, HA_open, HA_close)
```
Use: trend visualisation; "consecutive HA candles without lower wick" = strong uptrend.
**[Fact]** HA prices are synthetic. Entries and stops must use real prices, and backtests on
HA closes overstate results.

### 5. Renko
```
box = fixed ₹ amount or ATR14 at start (ATR-based)
new up brick when close ≥ last_brick_top + box ; new down brick (reversal) when close ≤ last_brick_bottom − box
(two-box reversal rule in most software)
```
Time is ignored. Bricks form only on closes, so intrabar extremes are hidden. Backtests on
Renko can be badly biased if brick timing uses future closes.

### 5b. Point & Figure (P&F) and Kagi
```
P&F:  box = fixed ₹ (or % for log scale, or ATR-based); reversal = 3 boxes (classic "3-box reversal")
      X column = rising prices, O column = falling prices; a new X is added when price ≥ top + box,
      a switch to an O column needs a fall of reversal × box from the column top (mirror for O)
      double-top buy  = current X column exceeds the previous X column top by 1 box
      double-bottom sell = current O column falls below the previous O column bottom by 1 box
      vertical count target ≈ (boxes in breakout column) × box × reversal + low of column   [Strategy]
Kagi: line keeps its direction until price reverses by a set amount (₹ or %);
      line turns thick ("yang") when it breaks a prior shoulder high, thin ("yin") below a prior waist low
```
**[Fact]** Both ignore time and small moves, like Renko. Use high/low data for P&F (the
classic method) or closes only (simpler; state which one). Same backtest caution as Renko:
a box filled using a later bar's price is look-ahead.

### 6. Fibonacci usage rules (complements the formulas in S/R file)
- Measure from confirmed swing points ([price action](price-action.md)), not hand-picked ones.
- "Golden pocket" 0.618–0.65 and SMC "OTE" 0.62–0.79 zones overlap. Confluence with an
  HVN, VWAP or prior structure is the only reasonable use **[Opinion]**.
- Run a placebo test: compare reaction rates at Fibonacci levels with random levels before
  trusting them ([evidence](evidence-and-backtesting.md)).

## Formulas / examples (INR)
**Ichimoku long check (daily, stock)**: Tenkan ₹612, Kijun ₹598, cloud at today: A ₹590,
B ₹575, close ₹620, close 26 bars ago ₹560, future cloud A ₹605 > B ₹585 → all four bullish
conditions ✔. Stop under Kijun (₹598) − 0.5 ATR(₹14) = **₹591** → 1R = ₹29.

## How to use it in trading/investing
- CPR and pivots: inputs to the intraday levels table and to a "narrow-CPR day" filter.
- Ichimoku: one candidate trend system to test against simpler MA-based rules. Keep it only
  if it adds value after costs.
- Elliott: never a primary signal in the engine. At most a manual-analysis annotation.

## Common mistakes
- Treating CPR width as a prediction rather than a probability tilt.
- Shifting Ichimoku spans in code in a way that uses future data.
- Re-counting Elliott waves after the fact until they "work".
- Backtesting on Heikin-Ashi or Renko synthetic prices.

## Sources
- Dorsey, T. *Point and Figure Charting* (4th ed., 2013) — 3-box reversal, double-top/bottom signals.
- Nison, S. *Beyond Candlesticks* (1994) — Kagi, Renko and three-line break charts.
- Frank Ochoa, *Secrets of a Pivot Boss* (2010) — Central Pivot Range.
- Hosoda, G. (Ichimoku, 1969, Japanese); Patel, M. *Trading with Ichimoku Clouds* (2010).
- Frost, A. J. & Prechter, R. *Elliott Wave Principle* (1978; 10th ed. 2005) — rules and guidelines.
- Nison, S. — Heikin-Ashi and Renko descriptions in *Beyond Candlesticks* (1994).
- StockCharts ChartSchool — Ichimoku Cloud: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/ichimoku-cloud
