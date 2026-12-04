# SEBI Rules for a Stock-Suggestion App (RA / IA / Algo / Finfluencer)

> **Not legal advice.** This file summarises public rules so the team knows what questions to
> ask. Before launch, Retcom must confirm its model with a securities lawyer / compliance
> officer. Everything here is **[Changes often]**.

## Summary
In India, giving **buy/sell/hold recommendations on specific securities** to the public for a
fee or as part of a business is regulated by SEBI. Two main licences apply:
**Research Analyst (RA)** — SEBI (Research Analysts) Regulations, 2014 — for research reports
and recommendations on securities; and **Investment Adviser (IA)** — SEBI (Investment
Advisers) Regulations, 2013 — for personalised advice on a client's portfolio and financial
planning. Since 2024–25 SEBI has also: barred regulated entities (brokers, exchanges, AMCs)
from associating with **unregistered finfluencers** giving advice or return claims; required
providers of **"black-box" retail algos** to register as RAs; capped RA/IA fees for individual
clients at **₹1.51 lakh per family per year**; required **disclosure of AI use**; and launched
**PaRRVA** to verify any past-performance claim. **[Opinion]** Retcom's planned "automatic
stock suggestions (intraday, swing, long-term)" almost certainly fall inside RA regulation
unless offered purely as education without specific actionable calls.

## Detailed explanation

### Which licence does each product feature need? **[Opinion — confirm with counsel]**
| Feature | Likely regime |
|---|---|
| Same stock ideas for all users (screeners with "buy" labels, target, stop-loss) | **RA** |
| Personalised portfolio advice based on user's risk profile, goals | **IA** |
| Rule-based signals whose logic is **not disclosed** and that can be auto-executed via a broker API | **Black-box algo → RA registration + exchange empanelment via broker** (Feb 2025 framework) |
| Rule-based tool where user sets parameters and logic is fully disclosed ("white box") | Exchange-empanelled algo provider via broker; RA not needed **[Uncertain]** |
| Education content, historical charts, explaining indicators | Allowed without RA, but **no specific recommendations, no live-price-based calls**, no return claims |
| Screener showing data without buy/sell opinion | Generally not advice **[Uncertain — depends on presentation]** |
| Showing past performance of signals | Only via **PaRRVA**-verified metrics (from May 2026), prospective from opt-in |

### Research Analyst essentials
- **[Fact]** Registration with SEBI; can be individual, partnership or body corporate.
  Applicants must hold **NISM Series XV (Research Analyst)** certification (renewed periodically).
- **[Fact]** Qualification relaxed (notified Nov 2025, per press): **graduate in any discipline +
  NISM certification**, or CFA + NISM, or NISM PGP (Research Analysis) **[Uncertain — exact
  notification date and whether experience requirement is fully removed]**.
- **[Fact]** Dec 2024 amendments (notified 16 Dec 2024; guidelines 8 Jan 2025):
  - Fee cap for individual/HUF clients **₹1,51,000 per family per year** (revised every 3 years by CII); non-individuals by contract.
  - Advance fees: SEBI later allowed advance billing of up to **1 year** (Apr 2025) — earlier 3 months.
  - **AI disclosure**: RA remains fully responsible for output; extent of AI use must be disclosed to clients.
  - **Deposit** with a bank (lien to SEBI-recognised body), scaled by number of clients **[Uncertain — amounts]**.
  - Mandatory **"most important terms and conditions" (MITC)** to clients; client-level consent.
- **[Fact]** Obligations: research reports with disclosures (holdings/conflicts in the stock,
  compensation), **no guaranteed returns**, record keeping (5 years), annual compliance audit,
  grievance redressal via **SCORES** and ODR, separation of research from distribution/trading,
  personal trading restrictions around recommendations (no trading 30 days before / 5 days after
  a recommendation in the same direction rules **[Uncertain — check current regulation 16/24]**).
- **[Fact]** RA must belong to/enlist with the **RAASB** (RA Administration and Supervisory Body — BSE) for supervision.

### Investment Adviser essentials
- **[Fact]** Fee modes per family: **AUA-based ≤ 2.5% per year** or **fixed ≤ ₹1,51,000 per year**; one mode at a time.
- **[Fact]** Must do **risk profiling and suitability**; cannot also distribute products to advisory clients (segregation).
- **[Fact]** IA can also register as RA.

### Algo framework (SEBI circular 4 Feb 2025, MIRSD-PoD/P/CIR/2025/0000013)
- **[Fact]** Algo providers must be **empanelled with exchanges**; brokers are principals; every algo order tagged with an exchange-given algo ID.
- **[Fact]** **Black-box algos** (logic not disclosed/replicable): provider must be **SEBI RA**,
  keep a research report per algo; any logic change = new algo registration.
- **[Fact]** Effective 1 Aug 2025 with phased extensions; NSE implementation standards circular NSE/INVG/67858 (5 May 2025).

### Finfluencers and education
- **[Fact]** Aug 2024 amendments + Oct 2024 circular: regulated entities may not associate
  (money, referrals, tech integration) with persons giving advice/recommendations or making
  return claims without registration.
- **[Fact]** 29 Jan 2025 clarification: education is allowed, but educators **must not use live
  market prices** or recommend specific securities; use of **price data with a 3-month lag**
  is allowed **[Uncertain — verify exact wording in circular]**.

### Performance claims — PaRRVA
- **[Fact]** Care Ratings (CRA) acts as PaRRVA, NSE as data centre; services from **4 May 2026**.
  Opt-in is voluntary, but without it a RA/IA/algo provider **cannot advertise past returns**;
  verification is prospective from the opt-in date; claims must carry a PaRRVA link/QR.

### Other rules that touch Retcom
- **[Fact]** Mandatory risk disclosure before F&O trading (SEBI 2023): "9 out of 10 individual traders in equity F&O incurred net losses".
- **[Fact]** DPDP Act 2023 + Rules 2025: consent, purpose limitation, data minimisation, breach reporting.
- **[Fact]** Advertisement code for RAs/IAs (no testimonials, no guaranteed/assured returns).

## Formulas / examples (INR)
Fee-cap checker (code-ready):
```
family_fees_12m = Σ fees charged to all clients in the same family (individual/HUF) over the fee period
allowed = family_fees_12m ≤ 151_000         # RA fixed cap; IA: ≤ max(151_000, 0.025 × AUA) per mode
advance_period_months ≤ 12
```
Example: two family members each subscribe to a ₹9,999/month plan → ₹2,39,976/year →
**breaches** the ₹1.51 lakh cap; must bill at family level or cap plan at ₹12,583/month total.

Compliance gate for each suggestion (code-ready):
```
suggestion must carry: rationale, entry, stop, target, horizon, risk level, RA reg no.,
    disclosures (RA/associates holding, conflicts), AI-use disclosure, generated_at (UTC),
    model/rule version, data timestamp; store immutably ≥ 5 years
block publication if: F&O and user hasn't accepted risk disclosure; performance claim without PaRRVA link
```

## How to use it in trading/investing
- **Decision for the team** (before building the suggestion engine for public users):
  1. Register Retcom (or a founder) as **RA**; or
  2. Partner with a registered RA who owns and signs off the recommendations; or
  3. Launch as **education + screener only** (no specific calls, delayed data) until registered.
- Log every suggestion with inputs and versions (audit trail), which also feeds the
  [backtesting registry](../05-technical-analysis/evidence-and-backtesting.md).

## Common mistakes
- Calling paid signals "educational" — SEBI looks at substance, not labels.
- Showing screenshots/claims of past profits (needs PaRRVA).
- Charging each family member separately above the cap.
- Using AI to generate calls without disclosure.

## Sources
- SEBI (Research Analysts) Regulations, 2014 (and amendments): https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListingAll=yes&search=Research%20Analysts
- SCC Online — SEBI RA (Third Amendment) Regulations 2024: https://www.scconline.com/blog/post/2024/12/19/sebi-research-analyst-third-amendment-regulations-2024/
- Taxguru — SEBI clarifies ₹1.51 lakh fee cap for RAs: https://taxguru.in/sebi/sebi-clarifies-rs-1-51-lakh-fee-cap-research-analysts.html
- Business Standard — SEBI allows advance fees for up to a year (Apr 2025): https://www.business-standard.com/amp/markets/news/sebi-allows-investment-advisers-analysts-to-charge-advance-fees-for-a-year-125040201085_1.html
- Taxmann — SEBI master circular for IAs (fees, AUA): https://www.taxmann.com/post/blog/sebi-master-circular-for-investment-advisers-fees-aua-disclosures/
- Taxmann — Revised minimum qualification for RAs: https://www.taxmann.com/post/blog/sebi-revises-minimum-qualification-requirements-for-research-analysts
- NISM — Prerequisites for SEBI-registered RA: https://www.nism.ac.in/prerequisites-for-becoming-a-sebi-registered-research-analyst/
- SEBI — Retail algo trading framework document (Sep 2025 PDF; framework circular dated 4 Feb 2025): https://www.sebi.gov.in/sebi_data/attachdocs/sep-2025/1759232056254.pdf
- Taxguru — SEBI circular on retail algo trading: https://taxguru.in/sebi/sebi-circular-safer-participation-retail-investors-algorithmic-trading.html
- Business Standard — SEBI finfluencer circular on live data and education (Jan 2025): https://www.business-standard.com/markets/news/sebi-finfluencer-circular-live-stock-data-market-education-rules-125013000571_1.html
- Legal500 — SEBI restrictions on intermediaries and finfluencers: https://www.legal500.com/developments/thought-leadership/securities-law-update-sebi-imposes-restrictions-on-intermediaries-and-finfluencers/
- SEBI — PaRRVA operationalisation circular (Apr 2026): https://www.sebi.gov.in/sebi_data/attachdocs/apr-2026/1777472194521.pdf
- Business Standard — PaRRVA explained (Dec 2025): https://www.business-standard.com/finance/personal-finance/parrva-explained-sebi-s-verification-tool-to-check-performance-claims-125121000535_1.html
