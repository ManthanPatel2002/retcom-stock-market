---
id: ai.governance.regulation-licensing-and-authorization
title: Regulation of AI in Indian Securities Markets, Data Licensing, Real-money Authorization Controls and Compliance Awareness
domain: governance
subdomain: governance
topics: [ai-regulation, sebi-ai-ml, intermediaries-regulations, exchange-reporting, data-licensing, market-data-terms, authorization-controls, real-money-trading, compliance, dpdp]
markets: [IN, US]
asset_classes: [multi]
tech_stack: [n/a]
doc_type: policy
sources: [reg-sebi-ai-consultation-2025, reg-sebi-intermediaries-16c, reg-nse-ai-reporting-85-2026, reg-sebi-ai-cyber-advisory-2026, ex-nse-data-policy, ex-nse-non-display, ex-sec-edgar-api, law-india-dpdp-2023, std-nist-ai-rmf, std-fed-sr11-7]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-03-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [all]
related: [provenance-audit-and-security.md, explainability-calibration-uncertainty.md, ../trading-systems/execution-costs-paper-and-live-safety.md, ../../08-behaviour-and-compliance/sebi-ra-ia-compliance.md, ../../24-algo-trading/sebi-retail-algo-framework.md]
tags: [sebi, consultation-2025, reg-16c, nse-circular, ai-reporting, research-analyst, investment-adviser, algo-framework, data-licence, non-display, redistribution, dpdp, personal-use-phase, changes-often, uncertain]
---

# Regulation, Data Licensing and Authorization

> **[Changes often] [Uncertain]** AI rules for Indian securities markets are still being written. Status below was
> checked by web search on **2026-12-12**; several primary texts were **not read in full** (marked). This is
> engineering awareness, **not legal advice** — confirm with counsel before any public launch.

## Summary
Retcom is in a **personal-use phase** (compliance work deferred until public launch, per project decision) and runs
**paper only**. Even so, the architecture must be ready for: SEBI's licensing rules for advice/research (RA/IA, covered
in `../../08-behaviour-and-compliance/sebi-ra-ia-compliance.md`), the retail algo framework
(`../../24-algo-trading/sebi-retail-algo-framework.md`), emerging **AI/ML-specific** obligations, market-data licence
terms, and India's DPDP Act. Design for **accountability, human oversight, explainability, audit trails and kill
switches** now — these appear in every draft framework.

## AI/ML regulation status (India, as of 2026-12-12)
| Item | Status | Verification |
|---|---|---|
| SEBI consultation paper on responsible usage of AI/ML in securities markets (2025-06-20) | Consultation issued; proposes governance, disclosure to clients when AI is used in client-facing services, testing, fairness, data/privacy and risk controls **[Uncertain — summary from secondary reports]** | Web search; final guidelines **not issued** as of 2026-11-14 (SEBI Chairman said they will come, with emphasis on human oversight and kill switches) |
| SEBI (Intermediaries) (Amendment) Regulations 2025 — Reg. 16C | Makes regulated entities **responsible for outputs of AI/ML tools they use**, whatever the source **[Uncertain — full text not read]** | Web search |
| NSE circular 85/2026 (2026-10-01) | Reporting of AI/ML applications by members **[Uncertain — snippet only]** | Web search snippet |
| SEBI advisory on AI-enabled cyber risks (2026-05-05) | Advisory on vulnerability-detection AI tools; patch and harden | Web search; not read in full |
| Earlier SEBI AI/ML reporting circulars (2019 for intermediaries/MIIs/mutual funds) | Existed before the consultation | Not re-checked here |
**Action:** before public launch, read the then-current final guidelines and circulars in full and update this doc
(`review_by` set to 3 months).

## Implications for Retcom's design (regardless of final text) **[Strategy]**
1. **Human oversight:** the user approves strategy changes and promotions; no autonomous real-money actions.
2. **Kill switches:** per agent/strategy pause (drawdown rule), global pause of recommendations.
3. **Explainability:** every recommendation has rule/driver explanations and evidence (`explainability-calibration-uncertainty.md`).
4. **Audit trail:** append-only decision records with inputs and versions (`provenance-audit-and-security.md`).
5. **Testing and monitoring:** gates, holdout discipline, paper evidence, drift monitoring.
6. **Disclosure readiness:** be able to tell users which parts are AI-generated and their limitations.
7. **Model inventory and governance:** owner, purpose, validation, approval (SR 11-7-style, NIST AI RMF).

## Advice/research licensing (summary; details in the existing compliance doc)
Giving buy/sell recommendations to the public typically requires SEBI RA (or IA) registration, with record-keeping,
disclosures and performance-claim restrictions. Personal use is outside this; **public launch is not**. Algo/API order
placement for retail runs through brokers under the 2025 retail algo framework.

## Data licensing
| Source | Key terms (awareness) |
|---|---|
| NSE market data | Governed by NSE data policy and NSE Data & Analytics agreements; real-time and delayed data redistribution/display needs licences; **non-display use** (algorithms consuming data) has its own policy and fees; 2026 tariff documents exist (`ex-nse-data-policy`, `ex-nse-non-display`) — terms not read in full |
| Broker APIs (e.g. SmartAPI) | Personal use under the broker's API terms; redistribution of broker-fed data to other users is generally not allowed **[Uncertain — read the terms]** |
| Exchange public files (bhavcopy, circulars) | Public download for information; bulk redistribution may still be restricted — check the website terms |
| Yahoo Finance via `yfinance` | Unofficial; Yahoo terms restrict use — research only, never in a public product **[Strategy]** |
| SEC EDGAR | Public, with fair-access rules (declared User-Agent, request rate limits) (`ex-sec-edgar-api`) |
| News | Copyrighted: store headline/URL/metadata and our own summaries; respect robots and terms; no full-text redistribution |
| Research papers | Cite and summarise; respect licences (many arXiv papers are not CC-licensed) |
| Open-weight models | Licence per model card (commercial limits, acceptable-use policies) |
Keep the licence of every source in the source registry and block a source from public features if its licence is
unknown.

## Personal data (DPDP Act 2023)
Collect the minimum; purpose limitation; consent; security safeguards; breach handling; user rights. Implementation
rules (DPDP Rules) were notified later — **check current dates and obligations** before launch **[Changes often]**.

## Real-money authorization controls
Live trading is **not enabled**. Any proposal to enable it requires: explicit written user authorisation for that
specific change, a compliance review (RA/IA status, retail algo framework, broker terms), and the controls in
`../trading-systems/execution-costs-paper-and-live-safety.md`. Agents and code generators must refuse to add order
placement paths otherwise (AGENT-INSTRUCTIONS rule; Bash hook blocks order words).

## References
SEBI AI/ML consultation (2025-06-20), Intermediaries Amendment 2025 (Reg. 16C), NSE circular 85/2026, SEBI AI cyber
advisory (2026-05-05), NSE data and non-display policies, SEC EDGAR API, DPDP Act 2023, NIST AI RMF, SR 11-7 — see the
source registry for URLs and verification status.

## Related
[Provenance & security](provenance-audit-and-security.md) · [Explainability](explainability-calibration-uncertainty.md) · [Paper & live safety](../trading-systems/execution-costs-paper-and-live-safety.md) ·
[SEBI RA/IA compliance](../../08-behaviour-and-compliance/sebi-ra-ia-compliance.md) · [SEBI retail algo framework](../../24-algo-trading/sebi-retail-algo-framework.md)
