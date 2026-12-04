# Indicator Failure Cases, Regime Fit and Parameter Sensitivity

## Summary
Every indicator fits some market conditions and fails in others. **Trend indicators**
(moving averages, MACD, Supertrend, ADX, Donchian) make money in trends and bleed through
whipsaws in ranges. **Oscillators** (RSI, Stochastic, CCI, Williams %R, Bollinger mean
reversion) work in ranges and fail badly in strong trends, where "overbought" keeps getting
more overbought. **Volume indicators** fail on illiquid stocks and on days with block
deals or index-rebalancing volume. Most indicators are transformations of the same price
series, so stacking them adds **false confirmation**, not independent evidence. This file
lists the failure modes so the engine can pair each indicator with the right **regime
filter**. Formulas are in [moving averages](indicators-moving-averages.md),
[momentum](indicators-momentum.md) and [volatility/volume](indicators-volatility-volume.md).

## Detailed explanation

### 1. Failure table
| Indicator | Works best in | Fails in | Failure signature | Mitigation **[Strategy]** |
|---|---|---|---|---|
| MA crossover (20/50, 50/200) | Long trends | Ranges, V-reversals | Many small losses ("whipsaw"); late exits give back 20–30% of the move | ADX > 20–25 filter; trade only in the direction of the 200-DMA; wider cross confirmation (close beyond by 0.5 ATR) |
| MACD (12,26,9) | Trending, swing | Ranges, gap-heavy stocks | Signal-line crosses flip every few bars; divergences fail in strong trends | Use histogram turns only with trend filter; ignore divergences when ADX > 30 |
| RSI(14) 30/70 | Ranges (ADX < 20) | Strong trends | RSI stays > 70 for weeks in a bull run; shorting "overbought" loses | In uptrends use 40–50 as buy zone (range shift); 2-period RSI only for pullbacks in uptrends |
| Stochastic / Williams %R | Ranges | Trends | Pinned at extremes | Same as RSI; require trend alignment |
| CCI(20) | Cyclical ranges | Trends with expanding volatility | Constant ±100 breaches | Use as a trend-entry tool (cross +100) with ADX filter |
| ADX/DMI | Trend-strength detection | Turning points | Lags 10–20 bars; high ADX often near trend exhaustion | Use ADX rising/falling, not level alone |
| Bollinger mean reversion | Low-vol ranges | Breakouts, trend days | "Walking the band": repeated closes outside the band | Fade only if ADX < 20 and the band is flat/narrowing; never fade after a squeeze |
| Bollinger squeeze breakout | Post-contraction moves | Fake-outs in illiquid names | Breakout reverses within 1–3 bars | Volume ≥ 1.5×; close-confirmation; failed-break exit |
| Supertrend (10,3) | Strong trends | Sideways, low-ATR markets | Flip-flop signals, each losing ~1 ATR | Combine with ADX / 50-DMA slope; increase multiplier in high VIX |
| Parabolic SAR | Fast trends | Ranges | Stop-and-reverse every few bars | Use only as a trailing stop, not for entries |
| Donchian 20/55 breakout | Long trends (commodities, indices) | Mean-reverting stocks | Low win rate (30–40%) with long losing streaks | Accept by design; size small; diversify across markets |
| VWAP (intraday) | Liquid stocks and indices | Illiquid stocks, first 15 minutes, auction-driven closes | Price oscillates around VWAP with no follow-through | Use after 09:30; require 2 consecutive closes on one side; skip if volume < 50% of normal |
| OBV / A-D / CMF | Accumulation phases | Block deals, index rebalancing, F&O expiry days | One huge print changes the trend of the indicator | Exclude bulk/block/auction volume; use delivery volume |
| ATR stops | All | Earnings gaps, circuit days | Gaps jump over stops | Event filter; reduce size before events |
| Volume profile / POC | Liquid intraday markets | Profiles built from daily bars | Wrong POC | 1-min data only ([market profile](volume-and-market-profile.md)) |
| Divergences (any oscillator) | Exhaustion after long trends | Strong trends | "Divergence after divergence" while price keeps rising | Need price confirmation (structure break) before acting |
| India VIX levels | Regime sizing | Timing entries | VIX can stay high/low for months | Use percentile for regime only |

### 2. Redundancy (do not double-count)
**[Fact]** RSI, Stochastic, Williams %R and CCI are all normalised momentum of the same price
series. Their signals are highly correlated (often ρ > 0.8 on daily data). MA crossovers,
MACD and Supertrend are all trend filters.
```
confluence counts ONE vote per family:
  family = {trend: MA/MACD/Supertrend/ADX/Ichimoku, momentum: RSI/Stoch/CCI/W%R/ROC,
            volume: OBV/CMF/volume-ratio/delivery%, structure: swings/levels/patterns,
            volatility: ATR/BB width/VIX, positioning: OI/PCR/FII data}
```

### 3. Parameter sensitivity test (required before trusting a parameter)
```
for p in grid around default (e.g., RSI n ∈ {7, 10, 14, 21}, thresholds ± 5):
    run backtest → expectancy_R(p), PF(p), maxDD(p)
robust if: performance is a smooth "plateau" (neighbours within ~25% of the best)
fragile if: only one parameter value works (a spike) → reject; it's curve-fitting
```
See [robustness testing](../17-quant/robustness-testing.md).

### 4. Data-related failures
- Unadjusted prices around splits/bonuses produce fake crashes, which trigger false RSI and
  MA signals ([corporate-action adjustments](../19-events/corporate-action-adjustments.md)).
- Circuit-limit days: the close is not a market-clearing price.
- The closing auction (from Aug 2026 for F&O stocks) changes how the close is formed, so
  close-based indicators may show a small series break.
- Wilder indicators (RSI, ATR, ADX) need ~100+ bars of warm-up to converge. The first values
  depend on the starting point.

## Formulas / examples (INR)
**RSI fade in a trend (failure)**: stock rises from ₹500 to ₹640 in 30 sessions with RSI(14)
above 70 for 18 of them. A "short at RSI > 70" rule entered at ₹560, ₹585 and ₹610 with 2 ×
ATR(₹12) stops. All three were stopped: −3R. A trend filter (close > rising 50-DMA → no shorts)
would have blocked all three.

## How to use it in trading/investing
- Each strategy definition lists its **allowed regimes** (from the table above) and the engine
  blocks it elsewhere.
- Confidence scoring counts confluence by family, not by indicator.

## Common mistakes
- Adding indicators until a backtest looks good (data snooping).
- Using "overbought/oversold" as reversal signals in trending markets.
- Treating default parameters (14, 20, 12-26-9) as optimal; they are conventions.

## Sources
- Wilder, J. W. *New Concepts in Technical Trading Systems* (1978) — RSI, ADX, ATR, Parabolic SAR (warm-up behaviour).
- Bollinger, J. *Bollinger on Bollinger Bands* (2001) — "walking the bands", squeeze.
- Brown, C. *Technical Analysis for the Trading Professional* (1999/2012) — RSI range shift in trends.
- Kaufman, P. *Trading Systems and Methods* (6th ed., 2019) — indicator testing, robustness.
- Aronson, D. *Evidence-Based Technical Analysis* (2006) — data-snooping bias.
