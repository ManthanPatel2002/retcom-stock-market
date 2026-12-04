# Open Interest and Option-Chain Analysis — OI Build-up, PCR, Max Pain, OI Levels, Participant Data

## Summary
**Open interest (OI)** is the number of contracts open at the end of a period. Volume counts
trades. OI counts positions. Price change together with OI change tells you **who is
acting**: new longs, new shorts, short covering or long unwinding. The **option chain**
(OI, change in OI, IV, volume per strike) is used to infer **range expectations** (heavy
call writing = resistance, heavy put writing = support), sentiment (**PCR**) and an expiry
"magnet" (**max pain**). **[Opinion]** All of these are crowd-positioning readings, not
laws. Evidence for max pain and PCR as predictors is weak or mixed. Use them as context
and as filters, never alone. Since 2025, SEBI measures OI for limits on a **delta
(futures-equivalent) basis** ([F&O rules](../02-official-sources/fo-rules.md)). Basic
formulas for PCR and max pain are in [options](../01-history-and-basics/options.md).

## Detailed explanation

### 1. OI mechanics **[Fact]**
| Buyer | Seller | OI change |
|---|---|---|
| Opens new long | Opens new short | +1 |
| Opens new long | Closes existing long | 0 (position transfers) |
| Closes short | Opens new short | 0 |
| Closes short | Closes long | −1 |
NSE publishes OI end-of-day (bhavcopy) and intraday snapshots. Rising OI = new money;
falling OI = positions closing.

### 2. Build-up classification (futures and per-strike options)
```
ΔP = close_t − close_{t−1} ;  ΔOI% = (OI_t − OI_{t−1}) / OI_{t−1} × 100
threshold: |ΔOI%| ≥ 2% (index) / 5% (stock) and |ΔP%| ≥ 0.3%   [Strategy — tune by backtest]
long_buildup     : ΔP > 0 and ΔOI > 0
short_buildup    : ΔP < 0 and ΔOI > 0
short_covering   : ΔP > 0 and ΔOI < 0
long_unwinding   : ΔP < 0 and ΔOI < 0
```
For **options**, "price" is the premium. A call with premium ↓ and OI ↑ = **call writing**
(bearish to neutral above that strike). A put with premium ↓ and OI ↑ = **put writing**
(bullish to neutral below that strike).

### 3. OI-based support and resistance **[Opinion]**
```
resistance_OI = strike with max call OI (current expiry, strikes ≥ spot)
support_OI    = strike with max put OI (strikes ≤ spot)
shift signals: max call OI strike moves down → resistance moving lower (bearish), and vice versa
OI_range      = [support_OI, resistance_OI]
```
The logic: option writers (often better-capitalised) defend their short strikes by hedging.
Failure case: on strong trend days writers cover, and the "resistance" OI collapses
(short covering accelerates the move).

### 4. PCR variants
```
PCR_OI         = Σ put_OI / Σ call_OI                 (one expiry, or all expiries)
PCR_volume     = Σ put_volume / Σ call_volume         (more short-term, noisier)
PCR_change_OI  = Σ Δput_OI / Σ Δcall_OI               (today's fresh positioning)
PCR_ATM_band   = same, restricted to strikes within ±5% of spot (removes far-OTM noise)
```
Reading **[Opinion]**: in India, index PCR is driven by **option writers**, so a high PCR
(many puts written) is often read as bullish support, the opposite of the US
"put buyers = fear" reading. Extremes (e.g. Nifty PCR_OI > 1.4 or < 0.6) are used as
contrarian warnings. Use **z-score vs its own 60-day history** instead of fixed levels:
`PCR_z = (PCR − mean_60) / sd_60`.

### 5. Max pain — use and limits
Algorithm in [options](../01-history-and-basics/options.md). **[Opinion / weak evidence]**
Pinning near max pain is reported mainly in the last hours of expiry for liquid indices and
for stocks with heavy OI (the "pinning" literature on US stocks, Ni, Pearson & Poteshman
2005, found some clustering at strikes). It fails on trending expiry days. Use it only as
expiry-day context with a distance filter: `|spot − max_pain| / spot < 1%`.

### 6. Participant-wise OI (NSE daily) — FII, DII, Pro, Client
```
net_index_fut_FII = FII_long − FII_short (contracts)
FII_long_ratio    = FII_long / (FII_long + FII_short)
net_option_pos    = (call_long − call_short) − (put_long − put_short)   # crude directional proxy
```
**[Opinion]** FII long ratio below ~20–25% marks crowded bearish positioning. Extremes have
preceded short-covering rallies, but not reliably. Track the **change over 5 days** rather
than the level.

### 7. Stock-level OI tools
- **MWPL usage %** = delta-based OI / MWPL. ≥ 95% → stock enters **F&O ban**: only
  position-reducing trades are allowed (no fresh positions) → can cause forced
  covering/unwinding.
- **Delivery % + OI**: price up + OI up + delivery % up → stronger long conviction.
- **Rollover %** and roll cost: see [futures in depth](futures-pricing-basis-rollover.md).

### 8. Option liquidity filter (needed before any option suggestion)
```
spread_pct = (ask − bid) / mid × 100
liquid if: spread_pct ≤ 2% (index) / ≤ 5% (stock)  AND OI ≥ 50 lots AND today's volume ≥ 100 lots
[Strategy — starting thresholds, tune to data]
```

## Formulas / examples (INR)
**Example chain read (illustrative, Nifty spot 24,950, weekly expiry)**:

| Strike | Call OI (lakh) | ΔCall OI | Put OI (lakh) | ΔPut OI |
|---|---|---|---|---|
| 24,700 | 0.8 | −0.1 | 1.9 | +0.6 |
| 24,800 | 1.2 | −0.2 | **2.6** | +0.9 |
| 24,900 | 1.9 | +0.2 | 2.1 | +0.5 |
| 25,000 | 3.1 | +0.8 | 1.4 | +0.2 |
| 25,100 | **3.4** | +1.1 | 0.6 | 0.0 |
Readings: support_OI = 24,800, resistance_OI = 25,100, OI range 24,800–25,100 (≈1.2% wide).
PCR (these strikes) = 8.6 / 10.4 = **0.83**; PCR_change = 2.2 / 1.8 = **1.22** (today's fresh
put writing exceeds call writing → mildly bullish). Plan **[Strategy]**: a range-bound credit
structure outside 24,800/25,100 only if IV percentile is high and no event is due. A
breakout trade only if 25,100 call OI falls (covering) while price closes above it.

## How to use it in trading/investing
- Use OI build-up as a **confirmation filter** on futures/stock breakouts (long build-up +
  breakout > breakout alone; validate by backtest).
- For option sellers, OI support/resistance helps strike selection; combine with the expected
  move ([implied volatility](implied-volatility.md)) — sell beyond **both**.
- Recompute intraday at fixed times (e.g. 10:30, 12:30, 14:30) to avoid noise; store snapshots
  to backtest.

## Common mistakes
- Treating highest OI strikes as walls; they move when the trend is strong.
- Reading PCR with US logic (put buying) when Indian index OI is writer-dominated.
- Mixing expiries: the weekly and monthly chains tell different stories.
- Ignoring that OI is a net number: you never see who is long and who is short, except in the
  coarse participant-wise data.

## Sources
- NSE — Option chain and derivatives reports (bhavcopy, participant-wise OI, MWPL): https://www.nseindia.com/all-reports-derivatives
- SEBI circular (29 May 2025) — delta-based OI and MWPL: https://www.sebi.gov.in/legal/circulars/may-2025/
- Ni, S. X., Pearson, N. D., Poteshman, A. M. (2005), "Stock price clustering on option expiration dates", *J. Financial Economics* 78(1).
- Pan, J. & Poteshman, A. M. (2006), "The Information in Option Volume for Future Stock Prices", *Review of Financial Studies* 19(3).
- Zerodha Varsity — Option chain / OI interpretation: https://zerodha.com/varsity/
- NISM Series VIII — Equity Derivatives workbook: https://www.nism.ac.in/
