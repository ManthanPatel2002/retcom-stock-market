# IPO Cycles and Sector Rotations in India — Patterns from History

## Summary
Indian markets repeat two patterns. **IPO cycles**: issuance booms near the top of bull markets
(1994–96, 2007–08, 2017–18, 2021, 2024–25), when promoters and private-equity sellers find the best
prices. Listing gains, record subscriptions and grey-market premiums mark the late stage, and many
"hot" IPOs underperform for years after. **Sector rotations**: each bull market has new leaders —
infrastructure and real estate in 2003–08, consumption and pharma/IT defensives in 2009–13, private
banks/NBFCs and mid caps in 2014–17, a narrow "quality" market in 2018–20, metals/IT/small caps after
COVID, and PSUs, defence, railways, capital goods and power in 2021–24. Leaders of one cycle are rarely
the leaders of the next, and the last cycle's leaders often fall the hardest. **[Fact unless marked;
amounts are approximate and rounded]**. Not investment advice.

## Detailed explanation

### 1. IPO cycles
| Period | Market setting | What happened | Lesson |
|---|---|---|---|
| 1993–96 | Post-liberalisation boom, free pricing after CCI abolition | Thousands of small issues; many companies later "vanished" (promoters disappeared) | Quality and governance checks; led to stricter SEBI disclosure rules |
| 2007–Jan 2008 | Peak of 2003–08 bull run | Reliance Power IPO (Jan 2008) heavily oversubscribed, then **listed below issue price** as markets fell | Late-cycle mega IPOs priced for perfection |
| 2010 | Recovery | Coal India IPO (Oct 2010), then the largest Indian IPO at the time | Government disinvestment uses strong markets |
| 2017–18 | Small-cap boom | Many mid/small IPOs; small-cap crash in 2018 hit them | Supply surge = late-cycle sign |
| 2021 | Post-COVID liquidity, retail account boom | Record fund-raising year; new-age tech listings: Zomato (strong listing), **Paytm (Nov 2021, fell ~27 % on listing day)**, Nykaa, PB Fintech; then 2022 tech sell-off | Loss-making platform IPOs re-priced when rates rose |
| May 2022 | Bear phase | LIC IPO (largest at the time) listed at a discount | Size ≠ returns |
| 2024–25 | Strong domestic flows | Records in money raised; Hyundai Motor India (Oct 2024) became India's largest IPO; very high SME IPO activity → SEBI tightened SME rules in 2025 ([IPO analysis](../07-other-instruments/ipo-analysis.md)) | Watch SME froth and grey-market hype |

**Signals of a late IPO cycle [Strategy — combine, do not use alone]:**
```
ipo_count_and_amount_12m  at multi-year high
median_subscription (retail/NII)  > 50–100×
median_listing_gain > 30 % and share of IPOs listing at a gain > 80 %
SME IPO count at record ; OFS share of issue size rising (existing holders selling)
```
**[Fact]** Academic work (Ritter 1991, and Indian studies) finds IPOs on average underperform comparable
stocks over 3–5 years after listing, especially those issued in hot markets.

### 2. Sector rotations (bull-market leaders)
| Cycle | Leaders | What drove it | How it ended |
|---|---|---|---|
| 2003–08 | Infrastructure, capital goods, real estate, metals, power | Capex boom, global liquidity | 2008 crash; real-estate and infra stocks fell 80–90 % and many never recovered |
| 2009–13 | FMCG, pharma, IT, private banks ("quality defensives") | Slow growth, high inflation, policy paralysis | Re-rating to high multiples |
| 2014–17 | Private banks, NBFCs (e.g. Bajaj Finance), mid & small caps, consumer | Political stability, falling rates | 2018 IL&FS and small-cap crash |
| 2018–20 | Narrow market: a few large "quality" names | Risk aversion, NBFC stress | COVID crash Mar 2020 |
| 2020–22 | IT, pharma, metals, chemicals, small caps | Rate cuts, digital demand, commodity boom, retail inflows | 2022 global rate shock |
| 2021–24 | PSUs (incl. PSU banks), defence, railways, capital goods, power, real estate | Government capex, PSU re-rating from low multiples, domestic flows | Sharp correction in late 2024–25 for several high-valuation themes **[Changes often]** |

**[Fact]** Leadership changes are visible in **relative strength** of sector indices vs Nifty
([breadth and RS](../05-technical-analysis/breadth-and-relative-strength.md)) and are linked to the macro
phase ([macro-sector matrix](../13-economics-macro/macro-sector-impact-matrix.md)).

### 3. Historical volatility spikes (India VIX) — reference list
2008 (GFC), May 2009 (election-result upper circuit), Aug 2013 (taper tantrum), Nov 2016
(demonetisation, US election), Mar 2020 (COVID — VIX above 80), Jun 2024 (election result day).
See crisis files in this folder.

## Formulas / examples (INR)
```
sector_RS_t = (sector_index_t / nifty_t) / (sector_index_{t−N} / nifty_{t−N})    # > 1 = outperforming over N
leadership_change = sign(RS_6m) flips for ≥ 2 consecutive months
```
Example: Nifty PSU Bank rises 60 % while Nifty rises 20 % over 12 months → RS = 1.60/1.20 = **1.33**.

## How to use it in trading/investing
- **[Strategy]** Treat record IPO supply and frothy listing gains as a reason to raise quality and cash
  levels, not as a timing signal alone.
- New-leader detection: sectors with RS turning up from a long base, plus improving earnings revisions.
- Avoid anchoring on the last cycle's leaders.

## Common mistakes
- Buying every hot IPO for listing gains late in a cycle.
- Assuming the last cycle's winners will lead again.

## Sources
- Ritter, J. (1991), "The Long-Run Performance of Initial Public Offerings", *Journal of Finance* 46(1).
- SEBI annual reports — primary-market resource mobilisation by year: https://www.sebi.gov.in/reports-and-statistics/publications/
- NSE — Past issues / IPO data: https://www.nseindia.com/market-data/all-upcoming-issues-ipo
- Chittorgarh — IPO listing performance database: https://www.chittorgarh.com/
- NSE Indices — sector index histories: https://www.niftyindices.com/
- Other files in this folder: [market cycles](market-cycles.md), [2008](global-financial-crisis-2008.md), [COVID 2020](covid-2020.md), [IL&FS](ilfs-2018.md).
