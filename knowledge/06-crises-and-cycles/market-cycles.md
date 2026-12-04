# Bull and Bear Market Cycles

## Summary
Markets move in cycles driven by earnings, interest rates, liquidity and emotion.
Common definitions: **bull market** = rise of ≥ 20% from a low; **bear market** = fall
of ≥ 20% from a high; **correction** = fall of 10–20%. Classic frameworks: **Dow Theory**
phases, **Wyckoff** (accumulation → markup → distribution → markdown), **Weinstein stages
1–4**, and the **psychology cycle** (optimism → euphoria → anxiety → panic → despair → hope).
Indian markets have had major bear phases in 1992–93, 2000–01, 2008, 2011, 2015–16,
2018 (small caps), 2020 and 2022 (mild), and long bull runs (2003–07, 2009–10, 2014–18,
2020–24).

## Detailed explanation

### Definitions (code-ready)
```
peak/trough detection on index closes:
  bear_start when close ≤ running_peak × 0.80 ; bear_end at lowest close before
       a +20% rise from that low ("bull_start")
  correction: 10% ≤ drawdown < 20%
drawdown_t = close_t / max(close_0..t) − 1
```

### Phases
| Framework | Phases |
|---|---|
| Dow Theory (primary trend) | Accumulation → public participation → distribution (excess) |
| Wyckoff | Accumulation (range after decline; "spring") → Markup → Distribution (range at top; "upthrust") → Markdown |
| Weinstein | Stage 1 basing (flat 30-week MA) → Stage 2 advancing (price > rising MA) → Stage 3 top → Stage 4 declining |
| Economic/sector | Recovery → expansion → slowdown → recession (see [sector rotation](../03-fundamental-analysis/sector-analysis.md)) |
| Sentiment | Disbelief → hope → optimism → euphoria → complacency → anxiety → denial → panic → capitulation → despair |

### Indian market major cycles (Sensex/Nifty, approximate) **[Fact — approximate levels]**
| Phase | Period | Approx. move | Driver |
|---|---|---|---|
| Bull | 1991–Apr 1992 | Sensex ~1,000 → 4,467 | Liberalisation + Harshad Mehta |
| Bear | 1992–93 | ~−55% | Scam exposure |
| Bull | 1999–Feb 2000 | to ~6,150 | Tech boom |
| Bear | 2000–Sept 2001 | ~−57% | Dot-com bust, Ketan Parekh, 9/11 |
| Bull | 2003–Jan 2008 | ~2,900 → ~21,000 (≈7×) | Global liquidity, India growth, infra boom |
| Bear | 2008–Mar 2009 | ~−60% | GFC |
| Bull | Mar 2009–Nov 2010 | ~8,000 → 21,000 | Stimulus |
| Bear/Range | 2011–2013 | ~−25% | Inflation, policy paralysis, taper tantrum |
| Bull | 2014–Jan 2018 | Sensex ~20,000 → ~36,000 | Election mandate, reforms, falling oil |
| Small-cap bear | 2018–2019 | Small caps −40% to −60% | IL&FS, LTCG, MF recategorisation |
| Crash | Feb–Mar 2020 | ~−38% | COVID |
| Bull | Mar 2020–Sept 2024 | Nifty ~7,500 → ~26,200 | Liquidity, retail inflows, earnings |
| Correction | Oct 2024–Mar 2025 | Nifty ~−15–16% | FPI selling, valuations, earnings slowdown **[Uncertain — verify exact levels]** |

### Indicators of cycle stage **[Opinion — commonly used, not precise]**
| Signal | Late bull / euphoria | Bear bottom / despair |
|---|---|---|
| Valuation | Nifty P/E high vs history (> ~24–25 trailing) | Low (< ~16–18) |
| Market breadth | Index rising, fewer stocks above 200 DMA (divergence) | Most stocks below 200 DMA, then breadth thrust |
| IPOs | Frenzy, very high subscriptions, weak-quality listings | Few IPOs |
| Retail activity | Surge in new demat accounts, F&O volumes, tips | Redemptions, low volumes |
| Media | "This time is different" | "Equity is dead" |
| India VIX | Low and complacent | Spike (> 30–40) then falling |
| Market cap / GDP | High (India > ~100–120% has been rich historically) | Low (< ~60–70%) |
| Rates | Rising rates | Rate cuts begun |

## Formulas / examples (INR)
```
breadth_200 = count(stocks with close > SMA200) / N × 100        # Nifty 500 universe
advance_decline_line_t = AD_{t−1} + (advances_t − declines_t)
mcap_to_gdp = total_listed_mcap / nominal_GDP × 100
regime = "bull" if nifty > SMA200 and SMA200 slope > 0 else "bear/caution"
```
Example: 410 of 500 stocks above 200 DMA → breadth 82% (strong bull); falling to 35% while
Nifty is near its high → weakening breadth (warning).

## How to use it in trading/investing
- **[Strategy]** Use a regime filter to switch strategies: trend-following and breakouts in
  bull regimes; smaller size, more cash, mean-reversion or hedges in bear regimes.
- **[Strategy]** Investors: add more in despair phases (valuation low, VIX high), trim or
  rebalance in euphoria (valuation high, IPO frenzy).
- Expect a 10% correction most years and a 20%+ bear market every few years.

## Common mistakes
- Calling tops/bottoms precisely — use gradual allocation changes.
- Assuming every 10% dip is a buying opportunity in a structural bear market (2008).

## Sources
- Murphy, J. *Technical Analysis of the Financial Markets*, Ch. 2 (Dow Theory)
- Weinstein, S. *Secrets for Profiting in Bull and Bear Markets* (1988)
- Wyckoff Analytics — The Wyckoff method: https://www.wyckoffanalytics.com/wyckoff-method/
- Marks, H. *Mastering the Market Cycle* (2018)
- NSE Indices — P/E, P/B, dividend yield historical data: https://www.niftyindices.com/reports/historical-data
- BSE — Sensex historical data: https://www.bseindia.com/indices/IndexArchiveData.html
- RBI — Handbook of Statistics on Indian Economy (GDP): https://www.rbi.org.in/Scripts/AnnualPublications.aspx?head=Handbook%20of%20Statistics%20on%20Indian%20Economy
