# Volume Profile, Market Profile (TPO) and Anchored VWAP

## Summary
**Volume profile** shows how much volume traded **at each price**, not each time. Its key
outputs are the **point of control (POC)** (the price with the most volume), the **value
area (VA)** (where ~70% of volume traded: VAH/VAL), **high-volume nodes (HVN)** (acceptance,
which acts as a magnet or as S/R) and **low-volume nodes (LVN)** (rejection, where price
moves fast). **Market Profile** (Steidlmayer, CBOT 1985) does the same with **time**
(TPO letters per 30-min period), and adds the **initial balance** and **day types**.
**Anchored VWAP** is the volume-weighted average price since a chosen event: the average
cost of everyone who traded since then. **[Opinion]** These are popular context tools;
rigorous evidence of profitability is limited, so test them. The basic POC/VA definition is
in [volatility and volume indicators](indicators-volatility-volume.md).

## Detailed explanation

### 1. Building a volume profile (code-ready)
```
bin_size = tick × k   (Nifty: 5–10 points; stocks: ~0.1% of price)
for each intraday bar (1-min preferred): distribute bar volume evenly across bins between low and high
   (or assign to the typical price (H+L+C)/3 if only coarse bars exist)
POC = argmax(volume_at_price)
```
**Value area — CBOT method**
```
VA = {POC}; total = Σ volume; target = 0.70 × total
while volume(VA) < target:
    up2   = volume of the next two bins above VA
    down2 = volume of the next two bins below VA
    add the larger pair to VA (ties: add both)
VAH = top of VA ; VAL = bottom of VA
```
HVN: local maxima of the smoothed profile. LVN: local minima below ~30% of POC volume.

### 2. Market Profile (TPO) concepts
| Term | Definition (India: session 09:15–15:30) |
|---|---|
| TPO | A letter for each 30-min period in which price traded at a level (13 periods; the last is 15 min) |
| **Initial balance (IB)** | High–low of the first hour (09:15–10:15) |
| Range extension | Price trades beyond the IB |
| Single prints | Levels with only one TPO, a sign of fast directional moves (often revisited) |
| Poor high/low | Several TPOs at the extreme (unfinished auction, likely revisited) |
| Naked/virgin POC | A previous session's POC not yet revisited, a frequent magnet **[Opinion]** |

**Day types (Dalton)**: *normal* (wide IB, little extension), *normal variation* (extension
on one side), *trend day* (narrow IB, steady extension one way, close near the extreme),
*double distribution* (two value areas joined by single prints), *neutral* (extension on
both sides).
**Open types**: open-drive (strong one-way from the open), open-test-drive, open-rejection-
reverse, open-auction (rotational). Classify with the first 30–60 minutes.

### 3. Value-area rules **[Strategy — classic, test before use]**
```
open inside previous VA            → expect rotation inside VA (fade the edges)
open outside previous VA and accepted (2 consecutive 30-min periods outside) → trend toward next HVN
"80% rule": if price opens outside VA, then re-enters and is accepted inside for 2 TPO periods,
            it tends to traverse to the other side of the VA   (Dalton/Steidlmayer folklore; [Uncertain])
```

### 4. Anchored VWAP (AVWAP)
```
AVWAP_t(anchor) = Σ_{i=anchor..t} (typical_price_i × volume_i) / Σ_{i=anchor..t} volume_i
typical_price = (H + L + C) / 3
VWAP bands: σ_t = sqrt( Σ v_i (tp_i − AVWAP_t)² / Σ v_i ) ; bands = AVWAP ± k σ (k = 1, 2)
```
Anchor choices: results day, 52-week high/low, IPO listing day, gap day, start of year,
major news. **[Strategy]** In an uptrend, price holding above the AVWAP from the last major
low shows buyers since then are in profit (support). A close below it is a warning.

### 5. Volume Spread Analysis (VSA)
**[Fact — definition]** VSA (Tom Williams, from Wyckoff's ideas) reads each bar from three
inputs: **spread** (high − low), **close position** inside the bar, and **volume** relative to
recent bars. The idea: large operators show their hand through volume that does not match
the price move ("effort vs result").
```
spread_ratio   = (high - low) / SMA(high - low, 20)
close_location = (close - low) / (high - low)          # 0 = closed at low, 1 = at high; undefined if high == low
vol_ratio      = volume / SMA(volume, 20)
```
| Pattern **[Strategy — test before use]** | Rule of thumb | Reading |
|---|---|---|
| No demand | up bar, narrow spread, vol_ratio < 1 and below previous 2 bars | Weak rally |
| No supply | down bar, narrow spread, low volume | Selling dried up |
| Stopping volume | wide down bar after a fall, very high volume, close_location > 0.5 | Buyers absorbing |
| Upthrust | bar makes new high, closes near low (close_location < 0.3), high volume | Trap / supply |
| Effort without result | vol_ratio > 2 but spread_ratio < 1 | Absorption by the other side |

**[Opinion]** VSA labels are subjective and published evidence is thin. Treat them as context
for setups in [price action](price-action.md), not as signals alone.

## Formulas / examples (INR)
**Value area (toy profile, bin = ₹1)**: volume (lakh shares) at ₹100: 2, 101: 5, 102: 9,
**103: 14 (POC)**, 104: 8, 105: 4, 106: 3, 107: 2; total 47 → target 32.9.
Start VA = {103} = 14. Above pair (104, 105) = 12, below pair (102, 101) = 14 → add below →
VA = 28. Next: above (104, 105) = 12 vs below (100) = 2 → add above → VA = 40 ≥ 32.9.
**VAL = ₹101, VAH = ₹105, POC = ₹103.**

**AVWAP from a results gap**: day 1 TP ₹1,210 × 30 lakh, day 2 ₹1,232 × 18 lakh, day 3 ₹1,224 ×
12 lakh → AVWAP = (36,300 + 22,176 + 14,688) lakh ₹ / 60 lakh = **₹1,219.4**.

## How to use it in trading/investing
- Intraday: previous day's VAH/VAL/POC and naked POCs go into the levels table as targets
  and reaction zones. The IB width (vs the 20-day average) predicts trend-day probability.
  A narrow IB is more likely to give a trend day **[Opinion — test]**.
- Swing: AVWAP from the last results day or the swing low acts as a dynamic stop/trail.
- Use 1-min data. Profiles from daily bars are crude.

## Common mistakes
- Building profiles from daily OHLC (puts all volume at one price) and trusting the POC.
- Mixing pre-open/auction volumes with the continuous session without flagging them.
- Treating every naked POC as a guaranteed magnet.

## Sources
- Steidlmayer, J. P. & Koy, K. *Markets and Market Logic* (1986) — Market Profile origin (CBOT).
- Dalton, J., Jones, E., Dalton, R. *Mind Over Markets* (updated ed. 2013) — day types, value area, open types.
- CME Group — Market Profile education (value area calculation): https://www.cmegroup.com/education.html
- Shannon, B. *Maximum Trading Gains with Anchored VWAP* (2023) — AVWAP practice.
- Williams, T. *Master the Markets* (1993/2005) — Volume Spread Analysis.
- NSE — Trading session timings: https://www.nseindia.com/market-data/market-timings
