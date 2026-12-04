# Economic Moat

## Summary
An **economic moat** (term popularised by Warren Buffett) is a durable competitive
advantage that lets a company earn returns above its cost of capital for many years and
protects it from competitors. Main sources: **intangible assets (brands, patents,
licences), switching costs, network effects, cost advantages, efficient scale**
(Morningstar's framework). Moats show up in numbers as **high and stable ROCE/ROE,
pricing power, high margins, and strong cash generation** over a full cycle.

## Detailed explanation and formulas (INR examples inline)

| Moat source | How it works | Indian examples **[Opinion — illustrative, not recommendations]** |
|---|---|---|
| **Brand / intangible** | Customers pay more or choose by habit | FMCG leaders (e.g., Asian Paints, Nestlé India, HUL), jewellery (Titan) |
| **Regulatory licence / patents** | Limited competition by law | Exchanges/depositories (BSE, CDSL), rating agencies |
| **Switching costs** | Costly or painful to change provider | Core banking/ERP software, paint dealer networks, B2B specialty chemicals with approvals |
| **Network effects** | Value grows with users | Payment networks, marketplaces, exchanges (liquidity begets liquidity) |
| **Cost advantage** | Lower unit costs from scale, process, location, captive inputs | Large cement players near limestone, scale retailers (DMart's low-cost model) |
| **Efficient scale** | Market supports only a few players | Gas distribution in a city, airports, ports |
| **Distribution reach** | Hard-to-copy reach into rural/retail India | FMCG, two-wheelers, paints |

### Strategy frameworks used in company and industry analysis
**[Fact — definitions]** These are checklists, not formulas. They structure the qualitative
part of research; the output is a short list of risks and advantages we can link to numbers.

| Framework | What it asks | What to record (link to a metric) |
|---|---|---|
| **Porter's Five Forces** | Rivalry among existing firms; threat of new entrants; threat of substitutes; bargaining power of buyers; bargaining power of suppliers | Each force rated low/medium/high + the evidence (e.g. buyer power high → watch receivable days and gross-margin trend) |
| **SWOT** | Strengths, Weaknesses (internal); Opportunities, Threats (external) | 3–5 bullets each; every Threat should map to a monitoring metric |
| **PESTLE** | Political, Economic, Social, Technological, Legal, Environmental factors | Mostly sector-level: link to [macro-sector matrix](../13-economics-macro/macro-sector-impact-matrix.md) and policy events |
| **Competitor benchmarking** | Same KPIs side by side for 4–8 peers | Revenue growth, EBITDA margin, ROCE, working-capital days, market share |
| **Substitution risk** | Can a different product/technology replace this? | E.g. EVs vs ICE auto parts; UPI vs card networks |

**[Strategy]** A moat claim is accepted only when the five-forces view and the numbers agree:
ROCE above cost of capital for 7–10 years, stable or rising gross margin, and market share not
falling.

### Quantitative moat tests (code-ready)
```
roce_spread_t = ROCE_t − WACC_t
moat_candidate = (median(ROCE over 10y) >= 15%) and (min(ROCE over 10y) >= 10%)
                 and (stdev(gross_margin over 10y) small, e.g. < 3 pp)
                 and (sum(CFO 10y) / sum(PAT 10y) >= 0.8)
pricing_power  = gross_margin stable or rising in years when input costs rose
reinvestment_rate = (capex − depreciation + ΔNWC) / NOPAT
intrinsic_growth ≈ reinvestment_rate × ROIC
```
Example: Company A ROCE 10-yr median 28%, min 21%, gross margin 44–48% → passes.
Company B ROCE median 14%, min 4% (cyclical) → fails.

### Moat trend (direction matters more than level)
- **Widening**: market share gains, rising margins, new adjacent products.
- **Narrowing**: disruptive tech (e.g., e-commerce vs distribution, UPI vs cards),
  regulation changes, new well-funded entrants, falling ROCE.

## How to use it in trading/investing
- **[Strategy]** Long-term investors: moat + reinvestment runway + fair price = compounding.
- **[Opinion]** Moat stocks rarely look "cheap" on P/E; Indian investors often accept high
  P/E for consistent 20%+ ROCE businesses, but overpaying lowers future returns.
- Trading: moat stocks tend to be lower-beta and recover faster after market falls.

## Common mistakes
- Confusing a good product or a temporary boom with a moat.
- Ignoring capital allocation — a moat company can destroy value with bad acquisitions.
- Assuming moats are permanent.

## Sources
- Morningstar — Economic moat methodology: https://www.morningstar.com/investing-definitions/economic-moat
- Dorsey, P. *The Little Book That Builds Wealth* (2008) — Morningstar moat framework
- Berkshire Hathaway shareholder letters (moat concept): https://www.berkshirehathaway.com/letters/letters.html
- Investopedia — Economic moat: https://www.investopedia.com/terms/e/economicmoat.asp
- Mauboussin, M. "Measuring the Moat" (Credit Suisse, 2002/2016)
- Porter, M. "The Five Competitive Forces That Shape Strategy", Harvard Business Review (2008): https://hbr.org/2008/01/the-five-competitive-forces-that-shape-strategy
