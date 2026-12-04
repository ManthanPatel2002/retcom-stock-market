# Market Breadth and Relative Strength

## Summary
**Breadth** measures how many stocks take part in a move. An index can rise on a few heavy
stocks while most stocks fall (narrow, fragile), or rise with broad participation (healthy).
The main measures are the advance-decline line, % of stocks above their 50/200-DMA, new
52-week highs vs lows, the McClellan oscillator and breadth thrusts. **Relative strength
(RS)** compares a stock (or sector) with a benchmark. Strong-RS stocks in strong-RS sectors
are the core of momentum stock selection, and the momentum effect is one of the best-
documented anomalies, including in India ([factor investing](../17-quant/factor-investing-india.md)).
Breadth feeds the [regime classifier](../20-recommendation-playbooks/recommendation-framework.md);
RS feeds stock ranking.

## Detailed explanation

### 1. Breadth measures (universe: Nifty 500, or all NSE EQ-series stocks; compute from bhavcopy)
```
A_t, D_t = advancers, decliners (close vs previous close) ; U = unchanged
AD_ratio      = A / D
AD_line_t     = AD_line_{t−1} + (A_t − D_t)
pct_above_200 = count(close > SMA200) / N × 100         (also 50-DMA for the short term)
NH_NL         = new 52-week highs − new 52-week lows ;  NH_ratio = NH / (NH + NL)
McClellan Osc = EMA19(RANA) − EMA39(RANA),  RANA = (A − D)/(A + D) × 1000   (ratio-adjusted)
McClellan Summation Index = cumulative sum of the oscillator
Arms index (TRIN) = (A / D) / (Vol_A / Vol_D)            (< 1 bullish volume, > 1 bearish)
Zweig breadth thrust: EMA10( A/(A+D) ) rises from < 0.40 to > 0.615 within 10 sessions
```
**[Fact]** Use a survivorship-free universe (include stocks later delisted) for history.
Adjust for corporate actions so that a split day is not counted as a "decline".

### 2. Breadth readings **[Opinion — tendencies; thresholds are for the Nifty 500 universe]**
| Signal | Reading |
|---|---|
| Index at new high, AD line / % above 200-DMA falling (divergence) | Narrow rally, higher risk of correction |
| % above 200-DMA < 15–20% | Washed-out; long-term buying zone historically, but can stay low in bear markets |
| % above 200-DMA > 80% | Strong, but stretched; poor time for new aggressive leverage |
| Breadth thrust (Zweig) | Rare; historically followed by above-average forward returns (US evidence) |
| NH − NL turns positive after a long negative spell | Early sign of a new uptrend |

### 3. Relative strength (RS)
```
RS_line_t  = close_stock_t / close_benchmark_t                (plot; rising = outperforming)
Mansfield RS = (RS_line / SMA(RS_line, 52 weeks) − 1) × 100   (> 0 outperforming its own average)
Return-based RS score (O'Neil-style, 12-month weighted):
   score = 0.4·R_3m + 0.2·R_6m_excl_3m + 0.2·R_9m_excl_6m + 0.2·R_12m_excl_9m
   RS_rating = percentile rank of score across the universe (1–99)
Academic momentum (12-1): R_{t−12m → t−1m} (skip last month to avoid short-term reversal)
```
### 4. Sector rotation and RRG-style view
```
RS_ratio_proxy   = 100 × RS_line / SMA(RS_line, 10w)         # trend of relative strength (JdK RS-Ratio is proprietary; this is an approximation)
RS_momentum_proxy= 100 × RS_ratio_proxy / SMA(RS_ratio_proxy, 10w)
quadrant: leading (>100,>100), weakening (>100,<100), lagging (<100,<100), improving (<100,>100)
```
Typical rotation is clockwise: improving → leading → weakening → lagging **[Opinion]**.
Benchmarks: Nifty 500 for stocks, Nifty 50 for sector indices (Nifty Bank, IT, Pharma, Auto,
FMCG, Metal, Realty, PSU Bank, Energy, Infra, Media, Private Bank etc.).

## Formulas / examples (INR)
**Mansfield RS**: stock ₹1,250, Nifty 500 = 23,000 → RS_line = 0.05435; its 52-week SMA = 0.0500
→ Mansfield RS = (0.05435 / 0.05 − 1) × 100 = **+8.7** (outperforming).
**Breadth snapshot** (illustrative): Nifty 500 with 210 stocks above 200-DMA → 42% (neutral);
A = 180, D = 310 → AD ratio 0.58 on an index up day → **negative divergence** note in the regime record.
**RS rating**: 3-month +18%, previous quarters +6%, −2%, +10% → score = 0.4×18 + 0.2×(6 − 2 + 10)
= 7.2 + 2.8 = **10.0** → percentile among the universe → e.g. 88.

## How to use it in trading/investing
- **[Strategy]** Long setups only in stocks with RS rating ≥ 70 (or Mansfield RS > 0) whose
  sector is "leading" or "improving". Shorts are the mirror.
- Breadth in the regime: healthy (> 60% above 200-DMA) allows full size; weak (< 40%) means
  half size and no new breakout longs in small caps.
- Rank and log RS daily so backtests can use point-in-time rankings.

## Common mistakes
- Computing breadth on today's index constituents for past dates (survivorship bias).
- Treating breadth divergences as timing signals: they can last months.
- Ignoring dividends in RS over long periods (use total-return indices where possible).

## Sources
- Jegadeesh, N. & Titman, S. (1993), "Returns to Buying Winners and Selling Losers", *Journal of Finance* 48(1).
- O'Neil, W. *How to Make Money in Stocks* (4th ed., 2009) — RS rating concept.
- McClellan, S. & T. *Patterns for Profit* (1970/2004) — McClellan oscillator.
- Zweig, M. *Winning on Wall Street* (1986) — breadth thrust.
- Arms, R. *The Arms Index (TRIN)* (1989).
- de Kempenaer, J. — Relative Rotation Graphs (RRG Research): https://www.relativerotationgraphs.com/
- NSE — Market statistics / advances-declines and bhavcopy: https://www.nseindia.com/all-reports
