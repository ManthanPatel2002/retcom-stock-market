# Multi-Timeframe Analysis (MTF)

## Summary
Multi-timeframe analysis uses a **higher timeframe (HTF)** for direction and key levels, a
**middle timeframe** for the setup, and a **lower timeframe (LTF)** for the entry trigger
and stop. The common ratio between frames is **4–6×**: monthly/weekly/daily for investors,
weekly/daily/60-min for swing, daily/15-min/3–5-min for intraday. **[Strategy]** Trading
only in the HTF direction removes many counter-trend losers. Entering on the LTF tightens
the stop and raises reward-to-risk. The price is more missed trades and more noise-driven
stop-outs. MTF must be coded carefully, because using an **unfinished HTF bar** is
look-ahead bias.

## Detailed explanation

### 1. Timeframe stacks **[Strategy — common practice]**
| Style | HTF (trend, levels) | Setup TF | Trigger TF | Typical holding |
|---|---|---|---|---|
| Intraday | Daily (+ previous day levels) | 15-min | 3–5-min | Minutes–hours |
| Swing | Weekly | Daily | 60-min | 2–20 days |
| Positional | Monthly | Weekly | Daily | 1–6 months |
| Long-term | Quarterly fundamentals + monthly chart | Monthly | Weekly | Years |

### 2. Alignment score (code-ready)
```
for tf in [HTF, setup_TF]:
    trend_tf = +1 if close > EMA50_tf and EMA20_tf > EMA50_tf ; −1 if mirror ; 0 otherwise
    (alternative: market-structure state from price-action.md)
alignment = trend_HTF + trend_setup                 # −2..+2
long allowed if alignment ≥ +1 and trend_HTF ≥ 0 ; full size only if alignment = +2
```

### 3. Avoiding look-ahead with HTF data
```
At time t on the LTF, use the HTF bar that CLOSED at or before t (for daily: yesterday's bar
until 15:30 today). Resample LTF → HTF with label = bar END time; join with "as-of" backward merge.
Weekly bars in India: Monday–Friday (or the last trading day if Friday is a holiday).
```
A common bug: computing the daily EMA with today's close, then using it at 10:00 am.

### 4. Level transfer
- HTF levels (weekly highs/lows, daily supply/demand zones, 200-DMA) become **targets and
  no-trade zones** on the LTF. **[Strategy]** Avoid LTF longs within 0.5 × daily ATR below a
  weekly resistance.
- The LTF stop sits below the LTF structure, but the trade is invalidated if the HTF
  structure breaks.

### 5. Benefits and trade-offs
| Benefit | Cost |
|---|---|
| Better R:R (tighter LTF stop) | Lower win rate (noise stops) |
| Fewer counter-trend trades | Late entries in V-reversals |
| Clear invalidation | More parameters → overfitting risk |

## Formulas / examples (INR)
Swing long candidate: weekly close ₹845 > weekly EMA50 ₹780, EMA20 ₹820 → trend_HTF = +1.
Daily: pullback to daily EMA20 ₹832, close ₹838 > EMA50 ₹815 → trend_setup = +1 → alignment
+2. 60-min trigger: break of the last 60-min swing high ₹842 → entry ₹843. Stop below the
60-min swing low ₹826 (1R = ₹17) instead of the daily swing low ₹805 (1R = ₹38). Target the
weekly high ₹890 → R:R **2.8** (60-min stop) vs **1.2** (daily stop). Check the win-rate cost
of the tighter stop with MAE data ([trade management](../16-risk-and-portfolio/trade-management.md)).

## How to use it in trading/investing
- Make alignment a filter in every style playbook; store the alignment score with each
  recommendation for later analysis.
- Do not mix timeframes for exits: if the entry logic is daily, exit on daily closes.

## Common mistakes
- "Timeframe shopping": looking at more charts until one confirms the trade you want.
- Look-ahead from unfinished HTF bars.
- Using an LTF stop with an HTF target and an HTF holding period: the noise will stop you out.

## Sources
- Elder, A. *Trading for a Living* (1993) / *The New Trading for a Living* (2014) — Triple Screen system.
- Murphy, J. *Technical Analysis of the Financial Markets* (1999) — time-frame relationships.
- Pandas documentation — `merge_asof` for as-of joins: https://pandas.pydata.org/docs/reference/api/pandas.merge_asof.html
