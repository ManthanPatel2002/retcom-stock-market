# Market Segments and Indices

## Summary
Indian exchanges run separate **segments** (cash/capital market, equity derivatives,
currency, commodity, debt, SME, SLB, mutual fund platform). Within the cash segment, stocks
are grouped by **series** (NSE) or **groups** (BSE) that decide whether intraday trading is
allowed. **Indices** like **Nifty 50** (NSE) and **Sensex** (BSE) are free-float market-cap
weighted baskets used as benchmarks and as underlyings for derivatives, ETFs and index funds.

## Detailed explanation

### Segments (NSE names; BSE has equivalents)
| Segment | What trades | Notes |
|---|---|---|
| Capital Market (CM) | Shares, ETFs, REITs/InvITs, bonds listed in CM | T+1 settlement |
| Equity Derivatives (F&O) | Index and stock futures/options | Daily MTM; NSE Clearing |
| Currency Derivatives | USD-INR, EUR-INR, GBP-INR, JPY-INR futures/options | RBI + SEBI rules |
| Commodity Derivatives | Gold, silver, crude, etc. (MCX is the main commodity exchange) | |
| Debt / RFQ | Corporate bonds, G-secs (also RBI Retail Direct) | |
| SME platform | NSE **Emerge**, **BSE SME** — small company IPOs, larger lot sizes | Higher risk |
| SLB | Securities Lending & Borrowing — borrow shares to short beyond intraday | |
| MF platform | NSE MFSS / BSE StAR MF for mutual fund units | |

### Stock series (NSE) and groups (BSE)
- **[Fact]** NSE **EQ**: normal rolling segment, intraday allowed. **BE / BZ**: *trade-for-trade*
  — every trade must be settled by delivery (no intraday netting); BZ = non-compliant
  companies. **SM/ST**: SME. **GS/GB**: government securities / SGBs.
- **[Fact]** BSE groups: **A** (large, liquid), **B**, **T** (trade-for-trade), **X/XT**,
  **Z** (non-compliant or with investor complaints), **M/MT** (SME), **R** (rollover) etc.
- **[Fact]** Stocks move into trade-for-trade or surveillance frameworks (ASM/GSM) for
  unusual price/volume — see [circuit limits & surveillance](../02-official-sources/circuit-limits-and-surveillance.md).

### Market-cap categories (SEBI / AMFI)
- **[Fact]** SEBI's Oct 2017 MF categorisation circular: **Large cap = top 100** companies by
  full market cap, **Mid cap = 101st–250th**, **Small cap = 251st onward**. AMFI publishes
  the list every six months (Jan & Jul).

### Major indices
| Index | Exchange | Constituents | Base | Notes |
|---|---|---|---|---|
| **Sensex** | BSE | 30 | 1978-79 = 100 | Launched 1986; free-float since 2003 |
| **Nifty 50** | NSE (NSE Indices Ltd) | 50 | 3 Nov 1995 = 1000 | Launched 1996; weekly F&O |
| Nifty Bank | NSE | 12 (banks, up to 14 under revised rules **[Changes often]**) | 1 Jan 2000 = 1000 | Monthly F&O only since Nov 2024 |
| Nifty Next 50 | NSE | 50 (ranked 51–100) | | |
| Nifty Midcap 150 / Smallcap 250 | NSE | | | Broad market |
| Nifty 500 | NSE | 500 | | ~90%+ of free-float mcap |
| Sectoral: Nifty IT, Pharma, Auto, FMCG, Metal, Realty, PSU Bank… | NSE | | | Sector rotation analysis |
| India VIX | NSE | from Nifty options | | Volatility index |

### Full index map (what each family is for)
| Family | Main indices | Use in our app |
|---|---|---|
| Broad (NSE) | Nifty 50, Nifty Next 50, Nifty 100, Nifty 200, Nifty 500, Nifty Total Market | Benchmark, universe filter (e.g. "only Nifty 200 stocks") |
| Size (NSE) | Nifty Midcap 50 / 100 / 150, Nifty Smallcap 50 / 100 / 250, Nifty Microcap 250, Nifty LargeMidcap 250 | Size-bucket benchmarks; mid/small breadth vs large caps |
| Sectoral (NSE) | Nifty Bank, Financial Services, Private Bank, PSU Bank, IT, Auto, Pharma, Healthcare, FMCG, Metal, Realty, Energy, Oil & Gas, Media, Consumer Durables | Sector relative strength, sector rotation |
| Thematic (NSE) | Nifty CPSE, PSE, Infrastructure, Commodities, India Consumption, MNC, India Defence, India Manufacturing, EV, etc. | Theme baskets; check overlap with sectoral |
| Strategy / factor (NSE) | Nifty 200 Momentum 30, Nifty Alpha 50, Nifty Low Volatility 50, Nifty200 Quality 30, Nifty50 Value 20, Nifty Dividend Opportunities 50, equal-weight indices | Factor benchmarks (see [factor investing](../17-quant/factor-investing-india.md)) |
| BSE | Sensex, Sensex 50, BSE 100 / 200 / 500, BSE MidCap / SmallCap (S&P BSE names dropped in 2024), BSE Bankex, sector indices | Second benchmark set; Sensex weekly options |
| Volatility | India VIX | Regime and option-pricing input (see [implied volatility](../14-derivatives/implied-volatility.md)) |

**[Fact]** Sectoral indices use **free-float market-cap weighting**, are reviewed
**semi-annually** on six-month data ending January and July, and cap a single constituent at
about **20 % at rebalancing** — the weight can drift above the cap between reviews
**[Changes often]**. Many sectoral and thematic indices are "child" indices that draw stocks
from a parent universe (usually Nifty 500); the exact eligibility (minimum listing history,
trading frequency, F&O availability for some) is in each index's methodology document.

**[Fact]** For every index we store, record: constituents with effective dates, weights,
IWF, sector mapping, rebalancing calendar, base date/value, and the methodology version.
Index constituents must be stored **point-in-time**, not as today's list.

**[Fact]** Nifty 50 and Sensex are reviewed **semi-annually** (data cut-offs Jan/Jul,
changes effective end-Mar/end-Sep). Stock weight is capped (e.g., single stock ≤ 33%,
top 3 ≤ 62% for Nifty 50 — part of SEBI's 2019 norms for index-based products)
**[Changes often]**.

## Formulas / examples (INR)

**Free-float market capitalisation**
```
free_float_mcap = price * shares_outstanding * IWF
IWF (investible weight factor) = free_float_shares / shares_outstanding   (excludes promoter, govt strategic holdings, etc.)
```

**Index value (Laspeyres-style, with divisor)**
```
index_t = (Σ free_float_mcap_i,t / base_mcap_adjusted) * base_value
# base_mcap_adjusted (divisor) is changed for corporate actions/constituent changes
# so that the index level does not jump because of non-market events
```

**Stock weight**
```
weight_i = free_float_mcap_i / Σ free_float_mcap
```
Example: A: price ₹2,000, 100 cr shares, IWF 0.5 → FF mcap = ₹1,00,000 cr.
B: ₹500, 200 cr shares, IWF 0.8 → ₹80,000 cr. Weights: A = 55.6%, B = 44.4%.

**Contribution to index move**
```
points_contribution_i ≈ index_prev * weight_i * stock_return_i
```

**Index P/E (as published by NSE)**: `Σ FF mcap / Σ FF earnings (trailing 4 quarters)`
— NSE publishes daily P/E, P/B, dividend yield for its indices.

## How to use it in trading/investing
- Use Nifty 50/Sensex as the benchmark; measure strategy alpha against **TRI** (total return).
- **[Strategy]** Relative strength: compare stock vs Nifty and vs its sectoral index to find
  leaders (see [sector analysis](../03-fundamental-analysis/sector-analysis.md)).
- **[Opinion]** Nifty 50 P/E above ~24–25 has historically come near expensive zones and
  below ~16–18 near cheap zones — not a timing rule; earnings growth matters.
- Index inclusion/exclusion causes passive fund flows around the effective date.

## Common mistakes
- Using total market cap instead of free-float mcap for weights.
- Backtesting on today's index constituents (**survivorship bias**) — use point-in-time lists.
- Trading BE/T-group stocks intraday (not allowed; every buy becomes delivery).

## Sources
- NSE Indices — Nifty 50 methodology: https://www.niftyindices.com/indices/equity/broad-based-indices/nifty--50
- NSE Indices — Methodology documents: https://www.niftyindices.com/methodology
- BSE — About Sensex: https://www.bseindia.com/sensex/IndexHighlight.html
- SEBI circular — Categorization of mutual fund schemes (Oct 2017): https://www.sebi.gov.in/legal/circulars/oct-2017/categorization-and-rationalization-of-mutual-fund-schemes_36199.html
- AMFI — Market cap categorisation list: https://www.amfiindia.com/
- NSE — Sectoral indices (methodology summary, 20% cap, semi-annual review): https://nseindia.com/products/content/equities/indices/sectoral_indices.htm
- NSE Indices — Methodology document for sectoral indices: https://archives.nseindia.com/content/indices/Method_Nifty_Sectoral.pdf
- NSE Indices — Thematic indices methodology: https://www.niftyindices.com/Methodology/Method_Nifty_Thematic_Indices.pdf
- NSE — Equity market segments / series: https://www.nseindia.com/market-data/legend-of-series
