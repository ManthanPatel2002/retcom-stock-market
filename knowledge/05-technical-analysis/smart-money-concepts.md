# Smart Money Concepts (SMC): Market Structure, Order Blocks, FVG, Liquidity

## Summary
**Smart Money Concepts** is a retail trading framework (popularised online, largely from
"ICT" — Inner Circle Trader — teachings in the 2010s) that tries to read where large
institutions place orders. Core ideas: **market structure** (swing highs/lows, **Break of
Structure — BOS**, **Change of Character — CHoCH**), **liquidity** (clusters of stop
orders above highs/below lows that get "swept"), **order blocks (OB)** (the last opposite
candle before a strong move), **fair value gaps (FVG)** (3-candle imbalances), and
**premium/discount** zones. **[Opinion]** SMC is mostly a re-labelling of classic supply/
demand, gap and stop-hunt ideas; there is little peer-reviewed evidence for it. Its rules can
be coded precisely, which lets us test it objectively.

## Detailed explanation and formulas (code-ready definitions, INR examples inline)

### 1. Market structure
```
swings: fractal swing highs/lows with k bars each side (k = 2..5), confirmed after k bars
internal vs external structure: k small (internal) vs k large (external/major)
uptrend structure: sequence HH (higher high) and HL (higher low)
downtrend: LH and LL
BOS (bullish)  = close > last confirmed swing high, in an existing uptrend (continuation)
BOS (bearish)  = close < last confirmed swing low, in an existing downtrend
CHoCH (bullish)= in a downtrend, close > last confirmed lower-high (first sign of reversal)
CHoCH (bearish)= in an uptrend, close < last confirmed higher-low
(some traders use wick breaks; closing-basis is stricter — choose one and keep it fixed)
```

### 2. Liquidity
- **Buy-side liquidity (BSL)**: buy-stop orders resting **above** swing highs/equal highs
  (shorts' stop losses, breakout buyers).
- **Sell-side liquidity (SSL)**: sell stops **below** swing lows/equal lows.
- **Equal highs/lows**: two or more swing highs within tolerance → obvious stop cluster.
- **Liquidity sweep / stop hunt**: price trades beyond the level then closes back inside.
```
equal_highs = |SH1 − SH2| ≤ tol  (tol = 0.1–0.2% or 0.1×ATR)
sweep_high  at bar t: H_t > level and C_t < level        (bearish sweep)
sweep_low   at bar t: L_t < level and C_t > level        (bullish sweep)
```
- Other liquidity pools: previous day high/low (PDH/PDL), previous week high/low, session
  highs/lows, round numbers.

### 3. Order block (OB)
```
bullish OB: the last bearish candle (C < O) before an up-move that causes a bullish BOS
            (displacement: move ≥ 1.5–2 × ATR within ≤ 3 bars, often leaving an FVG)
    zone = [low, high] of that candle (variants: [low, open] = body only)
bearish OB: last bullish candle before a down-move causing bearish BOS; zone = [low, high]
valid until: price closes beyond the far side of the zone (mitigated/invalidated)
"mitigation": first return of price into the zone
```
Example: Stock falls with a red candle O ₹612, H ₹614, L ₹600, C ₹602; next 3 candles rally to
₹640 (ATR 8, move 38 ≈ 4.75×ATR), breaking swing high ₹630 → **bullish OB = ₹600–614**.
Plan **[Strategy]**: buy limit at ₹614 (top) or 50% of OB (₹607); stop ₹598 (below OB);
target next BSL (prior high ₹660).

### 4. Fair Value Gap (FVG) / imbalance
```
bullish FVG at candle i (middle of 3): L_{i+1} > H_{i−1}  → gap zone = [H_{i−1}, L_{i+1}]
bearish FVG:                          H_{i+1} < L_{i−1}  → gap zone = [H_{i+1}, L_{i−1}]
min size filter: gap ≥ 0.1–0.3 × ATR
filled/mitigated: price trades back into the zone (partially) or through it (fully)
consequent encroachment (CE) = midpoint of the FVG
inverse FVG: an FVG that price closes through, then treated as opposite S/R
```
Example: candle1 H ₹250; candle2 big green; candle3 L ₹256 → bullish FVG ₹250–256, CE ₹253.

### 5. Breaker block
An order block that failed (price closed through it) and then acts as support/resistance
from the other side.

### 6. Premium / discount (dealing range)
```
range = last swing low (SL) to swing high (SH)
equilibrium = (SH + SL)/2
premium = above equilibrium (prefer shorts) ; discount = below (prefer longs)
OTE ("optimal trade entry") = 62%–79% retracement of the range (Fibonacci-based)
```

### 7. Typical SMC long setup (one complete rule set to backtest) **[Strategy]**
1. Higher timeframe (e.g., daily) bias bullish: last HTF BOS was bullish, price in discount.
2. On lower timeframe (15-min), price **sweeps** sell-side liquidity (e.g., PDL).
3. Then a **bullish CHoCH** with displacement, leaving an **FVG** and/or **OB**.
4. Entry: limit at FVG CE or OB top. Stop: below sweep low (− buffer).
5. Target: nearest buy-side liquidity (PDH / equal highs); minimum 2R.
6. Time filter (India intraday): avoid first 15 minutes; exit by 15:15.

### 8. Kill zones / sessions
ICT uses London/New York session times; for NSE, equivalent "active windows" are 09:15–10:30
and 14:00–15:15 IST **[Opinion]**.

## How to use it in trading/investing
- Turn each concept into a deterministic detector (as above) and backtest per stock/timeframe.
- Combine with volume/VWAP; an OB/FVG at VWAP or a daily S/R zone has more confluence **[Opinion]**.
- Be aware that in India, large F&O stops cluster near round strikes; sweeps around
  them are commonly observed **[Opinion]**.

## Common mistakes
- Labelling structure in hindsight (non-deterministic rules → impossible to backtest).
- Using tiny timeframes with too many OBs/FVGs — almost every move "has" one.
- Ignoring that "smart money" in Indian F&O includes HFT/market makers, not one entity.
- Treating the framework as proven; it is a hypothesis to test.

## Sources
- Inner Circle Trader (Michael J. Huddleston) — originator of many terms (free YouTube mentorship series; no formal publication)
- Investopedia — Fair value gap: https://www.investopedia.com/fair-value-gap-8605044
- Investopedia — Order block / supply and demand: https://www.investopedia.com/terms/o/order-block.asp
- Wyckoff, R. — Wyckoff method (accumulation/distribution, springs/upthrusts — classic precursor of liquidity sweeps): https://www.wyckoffanalytics.com/wyckoff-method/
- Osler, C. (2003), "Currency Orders and Exchange Rate Dynamics: An Explanation for the Predictive Success of Technical Analysis", *Journal of Finance* 58(5) — evidence of stop-order clustering at round numbers
- TradingView — LuxAlgo "Smart Money Concepts" open-source indicator (reference implementation): https://www.tradingview.com/script/CnB3fSph-Smart-Money-Concepts-SMC-LuxAlgo/
