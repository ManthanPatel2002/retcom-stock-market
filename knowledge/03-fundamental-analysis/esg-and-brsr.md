# ESG and BRSR — Indian Sustainability Disclosure and How to Use It

## Summary
**ESG** (environmental, social, governance) is a set of non-financial risk factors. In India,
listed companies report them in the **Business Responsibility and Sustainability Report
(BRSR)**, mandatory for the **top 1,000 listed companies by market cap** since FY 2022-23 (SEBI,
May 2021). **BRSR Core** (SEBI, July 2023) is a short set of key indicators that must be
independently **assessed or assured**. It is phased in: top 150 (FY24), 250 (FY25), 500 (FY26),
**1,000 (FY27)**. ESG ratings come from **SEBI-registered ESG Rating Providers (ERPs)** under the
Credit Rating Agencies Regulations (amended 2023). **[Opinion]** For returns, the evidence for
"ESG alpha" is mixed. For Retcom, the useful parts are the **governance red flags** and
**regulatory/transition risk** in carbon-heavy sectors, used as **risk filters**, not as buy
signals.

## Detailed explanation

### 1. BRSR structure
| Part | Content |
|---|---|
| Section A | General disclosures: business, employees (gender, differently-abled), CSR, subsidiaries |
| Section B | Management and process: policies on the 9 NGRBC principles, governance of ESG |
| Section C | Principle-wise performance: "essential" (mandatory) and "leadership" (voluntary) indicators |
| BRSR Core | 9 attributes: GHG footprint, water footprint, energy footprint, circularity/waste, employee well-being and safety, gender diversity, inclusive development, fairness with customers and suppliers, openness of business |
| Value chain | Partners ≥ 2% of purchases or sales. Disclosure is phased; assessment/assurance is voluntary from FY 2026-27 **[Changes often]** |

### 2. Metrics the engine can compute (from BRSR XBRL)
```
ghg_intensity      = (scope1 + scope2 tCO2e) / revenue (₹ crore)      compare within sector only
energy_renewable%  = renewable energy / total energy
water_intensity    = water withdrawal (kl) / revenue (₹ crore)
safety             = LTIFR (lost-time injury frequency rate), fatalities (any fatality = flag)
gender_diversity   = women % of employees and of board/KMP
complaints         = consumer/investor complaints pending at year end / received
assurance_flag     = BRSR Core assured/assessed? (Y/N, provider)
```

### 3. Rules for use **[Strategy]**
```
governance red flags (hard filter, long-term playbook): link to [earnings quality](earnings-quality-red-flags.md)
    and [management quality](management-quality.md): auditor resignation, related-party issues,
    promoter pledge, regulatory penalties, fatalities in two consecutive years
transition risk (sector context): high ghg_intensity in cement, steel, power, aluminium →
    stress-test margins for a carbon price / CCTS (India's Carbon Credit Trading Scheme) [Uncertain: price path]
data quality: missing BRSR Core or no assurance when required → confidence −5 points
no return tilt from ESG scores unless backtested ([factor investing](../17-quant/factor-investing-india.md))
```

### 4. ESG funds
SEBI requires ESG schemes to state their strategy (exclusion, integration, best-in-class, impact,
etc.) and to invest at least 65% of AUM in companies that report BRSR with assurance on BRSR Core,
plus give voting and engagement disclosures **[Changes often — check the current SEBI MF master
circular]**.

## Formulas / examples (INR)
Cement company: scope 1 + 2 = 2,50,000 tCO2e, revenue ₹12,500 crore → **20 tCO2e per ₹ crore**. If a
peer runs at 15 (more blended cement, waste-heat recovery), a carbon cost of ₹1,000/t (illustrative)
costs the first company ₹25 crore a year vs ₹18.75 crore for the same revenue: ~0.05 pp of EBITDA
margin difference. Small today, larger if prices rise **[illustrative inputs]**.

## How to use it in trading/investing
- Long-term only: governance flags as hard filters, environment metrics as sector-relative context.
- Ignore ESG data for intraday/swing ideas.

## Common mistakes
- Comparing GHG intensity across sectors (cement vs IT is meaningless).
- Treating ESG rating differences between providers as precise. Ratings from different providers
  correlate poorly (Berg, Kölbel & Rigobon 2022).
- Assuming ESG scores predict returns.

## Sources
- SEBI — BRSR circular (May 2021): https://www.sebi.gov.in/legal/circulars/may-2021/business-responsibility-and-sustainability-reporting-by-listed-entities_50096.html
- SEBI — BRSR Core and ESG disclosures (12 Jul 2023): https://nsearchives.nseindia.com/web/sites/default/files/inline-files/SEBI_Circular_12072023.pdf
- KPMG India — Emerging trends in BRSR reporting (Feb 2026), glide path: https://assets.kpmg.com/content/dam/kpmgsites/in/pdf/2026/02/chapter-1-emerging-trends-in-brsr-reporting-by-listed-companies.pdf.coredownload.pdf
- SEBI — CRA Regulations amendment for ESG Rating Providers (Jul 2023): https://www.sebi.gov.in/legal/regulations/
- Berg, F., Kölbel, J., Rigobon, R. (2022), "Aggregate Confusion: The Divergence of ESG Ratings", *Review of Finance* 26(6).
