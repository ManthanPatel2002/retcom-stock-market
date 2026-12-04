# Porinju Veliyath — small-cap contrarian

## Summary
Kochi-based investor and fund manager (born 1962), founder of **Equity Intelligence India**
(2002), a PMS focused on value investing in **small and micro-cap** companies. Nicknamed
the "small-cap czar" by the media. Known for **contrarian bets on neglected, under-researched
companies, turnarounds and special situations**. His funds also suffered heavily in the
**2018 small/mid-cap crash**, after which he said he became more conservative with client
money — a useful lesson in the risks of the style.

## Detailed explanation

### Biography
- **[Fact]** Born 1962 in Kerala. LLB from **Government Law College, Ernakulam**.
- **[Fact]** Began in **1990** as a **floor trader at Kotak Securities**, Mumbai (consistent
  across Wikipedia and profiles).
- **[Fact]** From **1994 to 1999** research analyst and fund manager at **Parag Parikh
  Securities** (Wikipedia and most profiles; one profile names Geojit instead —
  **[Uncertain]** minority account).
- **[Fact]** Returned to Kochi in 1999; founded **Equity Intelligence India Pvt Ltd** in 2002
  (PMS and later other products).
- **[Fact]** Featured by Forbes India and Economic Times as a wealth creator; some of his
  picks became multi-baggers while others were deep losers.

### Investment method **[Opinion — his stated approach]**
| Principle | Explanation |
|---|---|
| Under-researched small caps | Less analyst coverage → more mispricing |
| Positive change / turnaround | Companies with a trigger: new management, debt reduction, demerger, capacity, sector upturn |
| Contrarian | Buy when sentiment is terrible; avoid crowded trades |
| Value focus | Cheap on assets or earnings relative to potential |
| Market cap doesn't matter if the business is good | Focus on business, not size label |
| Risk awareness (post-2018) | More diversification, liquidity awareness |

## Formulas / examples (INR)
Liquidity risk check for small caps (code-ready):
```
days_to_exit = position_shares / (adv_shares_20d * max_participation)   # max_participation ≈ 0.10–0.20
```
Example: holding 5,00,000 shares; 20-day average volume 50,000; participation 20% →
5,00,000 / 10,000 = **50 trading days** to exit without moving the price too much — too
illiquid for a large fund.

Turnaround screen idea:
```
turnaround = (PAT_ttm > 0 and PAT_prev_year_ttm <= 0) or (net_debt falling > 30% YoY)
             and promoter_holding stable and no governance flags
```

## How to use it in trading/investing
- **[Strategy]** Small/micro caps: cap position size, require liquidity, expect drawdowns
  of 50%+ in bear phases.
- **[Strategy]** Use special-situation triggers (demergers, debt reduction, new management)
  as event features.

## Common mistakes (when copying him)
- Following public tweets/picks without understanding the thesis or exit.
- Ignoring liquidity — selling small caps in a crash is very hard.
- Confusing "cheap" with "value" in businesses with governance problems.

## Sources
- Wikipedia — Porinju Veliyath: https://en.wikipedia.org/wiki/Porinju_Veliyath
- Research 360 (Motilal Oswal) — Porinju V Veliyath profile: https://www.research360.in/superstar-investors/porinju-v-veliyath/53777
- Motilal Oswal — Investment insights from Porinju Veliyath's portfolio: https://www.motilaloswal.com/learning-centre/2023/9/investment-insights-from-porinju-veliyath-s-expertly-curated-portfolio
- Mint (via Magzter) — Why Porinju Veliyath is betting big on small and microcaps: https://www.magzter.com/en/stories/newspaper/Mint-Mumbai/WHY-PORINJU-VELIYATH-IS-BETTING-BIG-ON-SMALL-AND-MICROCAPS
- Equity Intelligence India: https://www.equityintelligence.co.in/
