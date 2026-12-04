# Case-Study Data Spec — Fetching 10+ Years of Company Financials by Code

## Summary
The case studies ([India](case-studies-india.md), [global](case-studies-global.md)) use rounded
headline figures. For analysis and AI training, Retcom needs **complete, point-in-time,
source-tagged financial series**. This spec defines **which data, from which sources, in which
schema, with which validation rules**, so code can fetch and check it. Principles: prefer
**primary filings** (BSE/NSE XBRL for India, SEC EDGAR XBRL for US, company IR for Japan/
Korea/Taiwan/Europe); keep **standalone and consolidated** separately; tag every value with
**period, currency, unit, basis, restatement flag and source URL**; store values as
**Decimal**, never float; never overwrite — restatements become new versions.

## Detailed explanation

### Data sources (priority order)
| Market | Primary source | Format | Notes |
|---|---|---|---|
| India | **NSE/BSE corporate filings — Integrated Filing (Ind AS) XBRL** (from 2025), earlier financial results XBRL (SEBI LODR Reg 33) | XBRL/HTML | Quarterly + annual; standalone and consolidated |
| India | Annual reports (PDF) on BSE/company IR | PDF | Segment data, notes, MD&A |
| US | **SEC EDGAR XBRL "companyfacts" API** (`data.sec.gov/api/xbrl/companyfacts/CIK##########.json`) | JSON | 10-K/10-Q facts with fiscal period tags; requires descriptive User-Agent (use a generic project name, no personal email) and ≤10 requests/s |
| Taiwan | TSMC IR, TWSE MOPS | PDF/HTML | Monthly revenue too |
| Japan | TDnet / EDINET (XBRL) | XBRL | Toyota etc. |
| Korea | DART (Open DART API) | JSON/XBRL | Samsung etc. |
| Europe | ESEF iXBRL (filings.xbrl.org), company IR | iXBRL | LVMH etc. |
| Secondary (cross-check only) | Licensed data vendors / screeners | API | Respect terms of use; never primary |

### Schema (one row per fact)
| Field | Type | Example |
|---|---|---|
| `company_id` | str | `NSE:TCS`, `CIK:0000320193` |
| `statement` | enum | `PL`, `BS`, `CF`, `SEGMENT`, `KPI` |
| `item` | enum (standard taxonomy) | `revenue_from_operations`, `pat_attributable`, `cfo`, `capex`, `total_debt`, `cash`, `shares_diluted`, `gnpa_pct` |
| `value` | Decimal (string in files) | `"255324"` |
| `unit` | enum | `INR_crore`, `USD_million`, `JPY_million`, `TWD_thousand`, `KRW_billion`, `pct`, `count` |
| `currency` | ISO 4217 | `INR` |
| `period_type` | enum | `FY`, `Q`, `H1`, `9M` |
| `period_end` | date | `2025-03-31` |
| `fiscal_year_label` | str | `FY25` |
| `basis` | enum | `standalone`, `consolidated` |
| `gaap` | enum | `IndAS`, `IGAAP`, `USGAAP`, `IFRS`, `JGAAP`, `KIFRS`, `TIFRS` |
| `filed_at` | datetime UTC | when the filing became public (point-in-time use) |
| `source_url` | url | filing link |
| `restated` | bool | true if this value restates an earlier one |
| `version` | int | increments on restatement |

### Item mapping rules
- India: Ind AS from FY17 (large companies FY16/17); earlier years IGAAP — flag `gaap` and do not
  mix without a note (e.g., excise duty inside revenue before GST, July 2017).
- Banks/NBFCs: use `net_interest_income`, `pat`, `advances`, `deposits`, `gnpa_pct`, `nnpa_pct`,
  `casa_pct`, `crar_pct` instead of EBITDA/FCF.
- Mergers/demergers (HDFC–HDFC Bank 2023, Sun–Ranbaxy 2015): add `corporate_event` table and
  avoid computing growth across the event without a pro-forma flag.

## Formulas / examples (INR)
```
cagr(item, start, end) = (value_end / value_start) ** (1 / years) − 1      # Decimal with explicit context precision
growth_yoy = value_t / value_{t−1} − 1
unit conversion: INR_crore = INR_lakh / 100 = INR / 1e7 ; USD_million → INR_crore = × FX / 10
validation:
  assets == liabilities + equity (± rounding 0.5%)
  cfo + cfi + cff == Δcash (± FX effects)
  quarterly Q1+Q2+Q3+Q4 == FY (± 1%) for flow items
  restated values never overwrite; latest version used only if filed_at ≤ as_of (no look-ahead)
```
Example: TCS FY25 revenue 2,55,324 (INR crore, consolidated, IndAS, FY ending 2025-03-31) and
FY15 94,648 → CAGR = (2,55,324/94,648)^(1/10) − 1 = **10.4%**.

## How to use it in trading/investing
- Feed the [analysis method](analysis-method.md) scores (Piotroski, Altman, red flags) from this table.
- Use `filed_at` to build **point-in-time** datasets for backtests (results are only usable after
  they are public).
- Rebuild case-study tables automatically and replace the rounded numbers in Markdown.

## Common mistakes
- Mixing standalone and consolidated numbers across years.
- Using restated numbers in backtests as if known at the time.
- Ignoring the IGAAP → Ind AS and pre-/post-GST revenue changes in India.
- Storing money as float.

## Sources
- SEC — EDGAR APIs (XBRL frames/companyfacts): https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- NSE — Integrated filing (financials) iXBRL example: https://nsearchives.nseindia.com/corporate/ixbrl/INTEGRATED_FILING_INDAS_89821_08052025200224_iXBRL_WEB.html
- SEBI (LODR) Regulations, 2015 — Regulation 33 (financial results): https://www.sebi.gov.in/legal/regulations/
- Open DART (Korea) API: https://opendart.fss.or.kr/
- EDINET (Japan FSA): https://disclosure2.edinet-fsa.go.jp/
- TWSE Market Observation Post System: https://mops.twse.com.tw/
- filings.xbrl.org — ESEF filings index: https://filings.xbrl.org/
- MCA — Ind AS roadmap: https://www.mca.gov.in/
