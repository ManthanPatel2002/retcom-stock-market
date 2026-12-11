# US Indices and ETFs — S&P 500, Dow, Nasdaq, Russell 2000, VIX, Sectors, SPY/QQQ/IWM

## Summary
Five indices describe the US market: the **S&P 500** (500 large caps, float-adjusted market-cap
weighted, chosen by a committee; the main benchmark), the **Dow Jones Industrial Average** (30
stocks, **price-weighted**, oldest and least representative), the **Nasdaq Composite** (all
Nasdaq-listed stocks) and **Nasdaq-100** (100 largest non-financial Nasdaq stocks, modified
cap-weighted, tech-heavy), and the **Russell 2000** (small caps, rules-based, reconstituted twice a
year from 2026). The **VIX** is the 30-day implied volatility of S&P 500 options. Sectors follow
**GICS** (11 sectors). The most traded ETFs are **SPY**, **QQQ** and **IWM**, plus the eleven
**Select Sector SPDRs** (XLK, XLF…). India analogues: Nifty 50 ≈ S&P 500 role, Sensex ≈ Dow role
(30 stocks, but cap-weighted), India VIX ≈ VIX. See [Indian indices](../01-history-and-basics/segments-and-indices.md).

## Detailed explanation

### 1. S&P 500 (S&P Dow Jones Indices)
- **Method [Fact]**: float-adjusted market-cap weighting; level = Σ(price × shares × IWF) / divisor.
  The divisor changes on corporate actions and constituent changes so the level does not jump.
- **Eligibility for additions [Changes often]** (as of the July 2025 update, still cited mid-2026):
  US domicile; unadjusted company market cap **≥ US$22.7 billion**; security float-adjusted market
  cap ≥ 50% of that threshold; investable weight factor ≥ 0.10; annual float turnover ≥ 0.75 and
  ≥ 250,000 shares traded in each of the 6 prior months; **positive GAAP earnings** (sum of last 4
  quarters and the latest quarter); IPO seasoning ≥ 12 months. Existing members are not removed just
  for failing these. In June 2026 S&P DJI decided **not** to fast-track mega-cap IPOs (e.g., SpaceX).
- **Rebalancing**: quarterly (effective after the close on the third Friday of Mar/Jun/Sep/Dec);
  additions/deletions any time (usually announced after the close ~5 trading days ahead).
- **Concentration [Changes often]**: top 10 stocks ≈ 35–40% of the index in 2024–2026 (Nvidia,
  Microsoft, Apple, Amazon, Alphabet, Meta, Broadcom, Tesla…), higher than at the 2000 peak.
- **Levels [Changes often]**: all-time high on 6 Oct 2026; AI-led sell-off to **6,910.39** on 20 Nov
  2026 (a >10% correction), rebound to about 7,300 by end-November (see
  [market snapshot](../10-global-markets/market-snapshot-2026.md) — press figures, **[Uncertain]**).
- Variants: S&P 500 Equal Weight (RSP ETF), S&P MidCap 400, SmallCap 600 (also requires
  profitability → higher quality than Russell 2000), S&P 1500.

### 2. Dow Jones Industrial Average
- **[Fact]** 30 blue chips chosen by a committee; **price-weighted**: level = Σ prices / Dow divisor
  (divisor ≈ 0.16 → a $1 move in any member ≈ 6 Dow points **[Changes often]**).
- A high-priced stock has more influence than a larger company with a low share price. Recent changes:
  Nvidia and Sherwin-Williams replaced Intel and Dow Inc. (Nov 2024); Amazon added Feb 2024.
- Use: headline and history only (data back to 1896). Not used for derivatives positioning much (YM futures exist).

### 3. Nasdaq Composite and Nasdaq-100
- **Composite [Fact]**: all common stocks listed on Nasdaq (~3,000+), cap-weighted, includes
  financials and foreign issuers.
- **Nasdaq-100 (NDX) [Fact]**: the 100 largest **non-financial** Nasdaq-listed companies; modified
  market-cap weighting; **annual reconstitution in December**; quarterly rebalances. A special
  rebalance is triggered if the combined weight of companies above 4.5% exceeds 48% (then cut to
  40%) — this happened in July 2023. Tracked by QQQ; futures NQ/MNQ.
- Nasdaq-100 entered a **bear market (−20%)** on 20 Nov 2026 during the AI sell-off (press reports).

### 4. Russell 2000 (FTSE Russell, LSEG)
- **[Fact]** Russell 3000 = top 3,000 US companies by total market cap on **rank day**; Russell 1000 =
  top 1,000; **Russell 2000 = the next 2,000**. Float-adjusted cap weighting; banding (±2.5% of
  cumulative cap) reduces turnover at the 1000/2000 border.
- **[Fact]** Reconstitution became **semi-annual** from 2026: June and December. The December 2026
  recon takes effect after the close on **Fri 11 Dec 2026**; rank day = last business day of October.
- No profitability screen → ~40% of Russell 2000 companies have had negative earnings in recent
  years **[Uncertain — varies]**; very sensitive to interest rates and credit.

### 5. VIX ("fear gauge", Cboe)
- **[Fact]** Measures the market's expected 30-day volatility of the S&P 500, computed from a wide
  strip of SPX out-of-the-money calls and puts (variance-swap formula), interpolated between two
  expiries to 30 days; quoted in annualised % points.
- Readings: ~12–15 calm; 20–30 stressed; > 30 panic. Record close **82.69 (16 Mar 2020)**; spike to
  ~65 intraday on 5 Aug 2024 (yen carry unwind); close **35.89 on 20 Nov 2026** (AI sell-off).
- **VIX futures** (Cboe CFE) are usually in **contango** (later months higher). Inverted curve
  (front > back) = acute stress. **VVIX** = volatility of VIX. VIX cannot be bought directly; ETPs
  like VXX hold futures and lose value from roll in contango.
- India VIX uses the same Cboe method on Nifty options. See [implied volatility](../14-derivatives/implied-volatility.md).

### 6. GICS sectors and sector ETFs
| GICS sector | Select Sector SPDR | Typical behaviour |
|---|---|---|
| Information Technology | XLK | Growth, rate-sensitive (long duration) |
| Communication Services | XLC | Alphabet, Meta, Netflix; ad cycle |
| Consumer Discretionary | XLY | Amazon, Tesla; consumer credit |
| Financials | XLF | Yield curve, credit; Berkshire, JPMorgan, Visa |
| Health Care | XLV | Defensive; drug pricing policy |
| Industrials | XLI | Capex, defence, transports |
| Consumer Staples | XLP | Defensive |
| Energy | XLE | Crude oil |
| Utilities | XLU | Bond proxy; now also AI power demand |
| Real Estate | XLRE | Rates |
| Materials | XLB | Commodities, China |
Other common sector/thematic ETFs: **SMH/SOXX** (semiconductors; SOX index), **KRE** (regional banks),
**XBI** (biotech), **ITB/XHB** (homebuilders), **IYT** (transports), **GDX** (gold miners).

### 7. Major ETFs **[Changes often — expense ratios and AUM]**
| ETF | Tracks | Notes |
|---|---|---|
| **SPY** (SPDR S&P 500, 1993) | S&P 500 | Most liquid ETF in the world; unit investment trust (cannot lend securities or reinvest dividends); expense ~0.09%; options with daily expiries |
| IVV, VOO | S&P 500 | Cheaper (~0.03%) for buy-and-hold |
| **QQQ** (Invesco) | Nasdaq-100 | ~0.20%; QQQM cheaper version |
| **IWM** (iShares) | Russell 2000 | Main small-cap trading vehicle |
| DIA | Dow | Price-weighted |
| RSP | S&P 500 Equal Weight | Breadth vs mega-caps |
| TLT, IEF, SHY | Treasuries 20Y+, 7–10Y, 1–3Y | Rates view |
| GLD, SLV, USO | Gold, silver, oil futures | Commodities |
| TQQQ/SQQQ, SPXL/SPXS, SOXL | 3× / −3× daily | **Daily reset → decay in choppy markets**; for intraday/very short holding only |
| VXX, UVXY, SVXY | VIX futures | Decay; 2018 "Volmageddon" wiped out XIV |

- **[Fact]** ETF shares are created/redeemed **in kind** by authorised participants (APs), which keeps
  the price close to NAV and makes US ETFs tax-efficient for **US** taxpayers (not relevant to Indian
  tax). Indian residents: US-domiciled ETFs count as US-situs assets for **US estate tax** — see
  [investing-from-india](investing-from-india.md).

## Formulas / examples (USD)
```
cap_weighted_level  = Σ(P_i × Shares_i × IWF_i) / divisor
new_divisor         = old_divisor × (index_mcap_after_change / index_mcap_before_change)   # level unchanged
price_weighted_level (Dow) = Σ P_i / dow_divisor ;  dow_points_per_$1 = 1 / dow_divisor
VIX_implied_1m_move ≈ VIX / sqrt(12)        # % 1-sigma move of S&P 500 over ~1 month
VIX_implied_1d_move ≈ VIX / sqrt(252)
leveraged_ETF_value(after 2 days) = (1 + L·r1)(1 + L·r2)      # vs index (1 + r1)(1 + r2)
```
Worked example (VIX): VIX = 24 → expected 1-month 1σ move ≈ 24/3.46 = **±6.9%**; daily ≈ 24/15.87 =
**±1.5%**. With S&P 500 at 7,000: ±105 points a day (1σ).

Worked example (leveraged ETF decay): index +10% then −9.09% (back to start). 3× ETF: 1.30 × 0.7273
= **0.9455 → −5.5%** while the index is flat.

Worked example (Dow price weighting): divisor 0.163 → a $10 move in a $500 stock = **≈ 61 Dow points**,
same as a $10 move in a $50 stock, even if the second company is 10× bigger.

## How to use it in trading/investing
- **[Strategy]** Use the **S&P 500** (or ES futures) as the US regime index; use **RSP vs SPY**
  (equal vs cap weight) and **IWM vs SPY** as breadth/risk-appetite gauges.
- **[Strategy]** For Indian next-day models, Nasdaq-100 (NQ) moves matter most for Indian IT;
  financials (XLF, KRE) for global risk; XLE/crude for OMCs. See
  [global factors](../10-global-markets/global-factors-india.md).
- **[Strategy]** Index events (S&P 500 additions, Nasdaq-100 December recon, Russell recon) create
  forced buying at the close of the effective date; the price effect on announcement has shrunk over
  decades **[Uncertain — test on our data]**.
- **[Strategy]** VIX term structure (VIX vs VIX3M, or front vs second VIX future) as a risk-off
  switch: inversion → reduce position sizes in both US and Indian books.
- For long-term Indian investors: low-cost broad ETFs (VOO/IVV or a non-US-domiciled equivalent) beat
  stock picking for most; check estate-tax and TCS effects first.

## Limitations and common mistakes
- Treating the Dow as "the market".
- Comparing Russell 2000 and S&P SmallCap 600 as if identical (profitability screen differs).
- Holding leveraged or VIX ETPs for weeks and expecting index-like returns.
- Ignoring concentration: an "index" bet is now a large bet on 7–10 mega-caps.
- Using VIX levels across decades without considering regime (VIX was structurally lower in 2017).

## Sources
- S&P Dow Jones Indices — S&P 500 index page and methodology: https://www.spglobal.com/spdji/en/indices/equity/sp-500/
- S&P DJI — S&P Composite 1500 market-cap guideline update (July 2025): https://press.spglobal.com/2025-07-01-S-P-Dow-Jones-Indices-Announces-Update-to-S-P-Composite-1500-Market-Cap-Guidelines
- S&P DJI — Consultation on MegaCap companies, results (4 June 2026): https://press.spglobal.com/2026-06-04-S-P-Dow-Jones-Indices-Consultation-on-Treatment-of-MegaCap-Companies-Results
- S&P DJI — Dow Jones Industrial Average: https://www.spglobal.com/spdji/en/indices/equity/dow-jones-industrial-average/
- Nasdaq — Nasdaq-100 index methodology: https://indexes.nasdaqomx.com/docs/Methodology_NDX.pdf
- FTSE Russell — Russell US indexes construction and methodology: https://www.lseg.com/en/ftse-russell/indices/russell-us
- FTSE Russell — Russell US indexes move to semi-annual reconstitution: https://lseg.com/en/ftse-russell/research/russell-us-indexes-move-to-semi-annual-reconstitution
- Cboe — VIX white paper: https://cdn.cboe.com/api/global/us_indices/governance/VIX_Methodology.pdf
- MSCI — GICS structure: https://www.msci.com/our-solutions/indexes/gics
- SSGA — Select Sector SPDRs and SPY: https://www.ssga.com/us/en/intermediary/etfs
- SEC Investor.gov — Leveraged and inverse ETFs: https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins-14
- NPR/AP — S&P 500 sinks, Nasdaq negative for 2026 (20 Nov 2026): https://www.npr.org/2026/11/20/g-s1-154797/nasdaq-sp500-stock-market-ai-sink-negative
