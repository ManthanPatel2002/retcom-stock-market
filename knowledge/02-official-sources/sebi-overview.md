# SEBI: Role, Key Regulations, Investor Protection

## Summary
The **Securities and Exchange Board of India (SEBI)** is the statutory regulator of the
securities market (SEBI Act, 1992). It regulates exchanges, clearing corporations,
depositories, brokers, mutual funds, research analysts, investment advisers, listed
companies' disclosures and insider trading. Its rules come as **Acts → Regulations →
Master Circulars → Circulars**. Investors complain via **SCORES** and resolve disputes via
**SMART ODR**.

## Detailed explanation

### Legal framework (hierarchy)
| Level | Examples |
|---|---|
| Acts of Parliament | SEBI Act 1992; Securities Contracts (Regulation) Act 1956 (SCRA); Depositories Act 1996; Companies Act 2013 |
| SEBI Regulations | LODR 2015; ICDR 2018 (issues/IPOs); PIT 2015 (insider trading); SAST 2011 (takeovers); PFUTP 2003 (fraud/manipulation); **Stock Brokers Regulations 2026** (notified 7 Jan 2026, replaced the 1992 regulations — see [broker regulation](../brokers/regulation-and-compliance.md)); Depositories and Participants 2018; Research Analysts 2014; Investment Advisers 2013; **Mutual Funds Regulations 2026** (replacing 1996; see [mutual funds](../07-other-instruments/mutual-funds-etfs.md)) **[Changes often]**; AIF 2012 (alternative investment funds: Cat I/II/III, min ₹1 crore ticket); PMS 2020 (portfolio managers, min ₹50 lakh); Buy-back 2018; Delisting 2021; KYC (via KRA) and PMLA (anti-money-laundering) rules |
| Proposed: **Securities Markets Code, 2025** | Bill introduced in Lok Sabha on **18 Dec 2025** to merge the SEBI Act, SCRA and Depositories Act into one code; referred to the Standing Committee on Finance, whose report was presented on **23 Jul 2026**. **Not yet law** as of the last check (Dec 2026) — until it passes, the three Acts apply **[Changes often]** |
| Master circulars | Consolidated rules per topic (e.g., for stock exchanges & clearing corporations, for stock brokers) |
| Circulars | Specific rule changes with effective dates |

### Key regulations every trading app must respect
- **[Fact]** **PFUTP Regulations** prohibit price manipulation, circular trading, spoofing,
  front-running, pump-and-dump and misleading statements.
- **[Fact]** **PIT Regulations**: trading on **Unpublished Price Sensitive Information
  (UPSI)** is banned; insiders face trading-window closures around results.
- **[Fact]** **LODR Regulations**: listed companies must file quarterly results within
  **45 days** of quarter-end (60 days for the annual/Q4 audited results), disclose
  material events, shareholding pattern quarterly, related-party transactions, etc.
- **[Fact]** **SAST (Takeover) Regulations**: crossing **25%** voting rights triggers an open
  offer; creeping acquisition up to 5% per year allowed for holders between 25% and 75%.
- **[Fact]** **Research Analyst (RA) and Investment Adviser (IA) regulations**: giving
  buy/sell recommendations or advice for a fee requires SEBI registration, disclosures,
  and (for RAs) segregation from distribution. **This matters for Retcom: an app that
  publishes stock suggestions may need RA registration** — get legal advice before launch.
- **[Fact]** **Algo trading for retail** (SEBI circular 4 Feb 2025; deadlines moved from
  1 Aug 2025 to 1 Oct 2025, then **fully applicable from 1 Apr 2026**): retail algos go through
  brokers' APIs, every algo order carries an exchange-issued algo ID, strategies above
  **10 orders per second** per client per exchange segment (NSE standard) must be registered, and algo providers are
  empanelled with exchanges **[Changes often]**. Details: [retail algo framework](../24-algo-trading/sebi-retail-algo-framework.md).
- **[Fact]** **Finfluencer rules (2024)**: regulated entities cannot associate with
  unregistered persons giving advice or claiming returns; using live/past price data in
  education content has limits (data at least 3 months old).

### Market abuse patterns (PFUTP / PIT) — what they look like in data
| Abuse | Pattern | Signal our engine should notice **[Strategy]** |
|---|---|---|
| **Insider trading** | Trades on UPSI before results, M&A, orders | Unusual volume/price move days before an announcement; disclosed insider trades (PIT Form C) |
| **Front running** | Broker/dealer trades ahead of a big client order (SEBI cases against fund-house dealers, 2023–25) | Not visible to retail; matters only for compliance of our own systems |
| **Circular / synthetic trading** | Group of related accounts trade among themselves to fake volume | Volume spikes with no news, high trade count, low delivery %, often SME/illiquid stocks |
| **Pump and dump** | Promote a small stock (Telegram/YouTube/"tips"), sell into retail buying | Price up many-fold with weak fundamentals, social-media hype, stock in ASM/GSM; SEBI orders against such schemes |
| **Spoofing / layering** | Large orders placed and cancelled to move price | High order-to-trade ratio; not visible in retail data |
| **Price rigging / ramping** | Coordinated buying near close to push the closing price | Last-30-minute moves without news; repeated in SME counters |

**[Fact]** Exchange surveillance answers these with **ASM/GSM** frameworks, price bands and
trade-for-trade settlement (see [circuit limits and surveillance](circuit-limits-and-surveillance.md)).
**[Strategy]** Our app must never suggest a stock that is in GSM, ESM or a high ASM stage, and
should warn when a stock shows 3+ of the signals above.

### SEBI investor-protection tools
- **SCORES** (SEBI Complaints Redress System) — online complaints against listed companies
  and intermediaries.
- **SMART ODR** (since 2023) — online conciliation and arbitration for disputes.
- **Investor charters** — every intermediary must display one.
- **Saa₹thi app** and **investor.sebi.gov.in** — investor education.
- **Validated UPI handles** (`@valid`) for payments to registered intermediaries (2025).

### Where to find SEBI rules
- `sebi.gov.in → Legal → Regulations / Master Circulars / Circulars` (filter by date and department).
- `sebi.gov.in → Reports & Statistics → Research` for studies (e.g., F&O loss studies).
- Consultation papers show proposed future changes.

## Formulas / examples (INR)
Not formula-heavy. Useful code-ready checks:
```
results_due_date(quarter_end) = quarter_end + 45 days   (Q1–Q3, standalone & consolidated)
annual_results_due(fy_end)    = fy_end + 60 days
open_offer_trigger(holding_before, holding_after) = holding_before < 25% <= holding_after
```
Example: Q2 ends 30 Sep 2026 → results due by **14 Nov 2026**.

## How to use it in trading/investing
- Track SEBI circulars as a data feed; many affect strategy parameters (margins, lot
  sizes, expiry days, position limits).
- **[Strategy]** Results calendar (via exchange announcements) drives event-risk filters:
  avoid fresh positions right before results or widen stops.
- Compliance for Retcom: suggestions = advice → RA/IA registration, disclaimers, risk
  disclosures, record keeping. **[Uncertain]** exact obligations depend on the business
  model — legal review needed.

## Common mistakes
- Relying on news summaries instead of the actual circular text and effective date.
- Treating a consultation paper as a final rule.

## Sources
- SEBI — Home / Legal (Acts, Regulations, Circulars): https://www.sebi.gov.in/
- SEBI (LODR) Regulations 2015: https://www.sebi.gov.in/legal/regulations/
- SEBI (Research Analysts) Regulations 2014: https://www.sebi.gov.in/legal/regulations/
- SEBI SCORES: https://scores.sebi.gov.in/
- PRS Legislative Research — The Securities Markets Code, 2025 (bill tracker and committee report summary): https://prsindia.org/billtrack/the-securities-markets-code-2025
- SEBI circular — Extension of timeline for retail algo trading circular (30 Sep 2025): https://www.sebi.gov.in/legal/circulars/sep-2025/extension-of-timeline-for-implementation-of-sebi-circular-dated-february-04-2025-on-safer-participation-of-retail-investors-in-algorithmic-trading-_96979.html
- SEBI (AIF) Regulations 2012, (PMS) Regulations 2020, (PFUTP) Regulations 2003: https://www.sebi.gov.in/legal/regulations/
- SMART ODR: https://smartodr.in/
- SEBI investor website: https://investor.sebi.gov.in/
- SEBI circular — Safer participation of retail investors in algorithmic trading (Feb 2025): https://www.sebi.gov.in/legal/circulars/feb-2025/safer-participation-of-retail-investors-in-algorithmic-trading_91614.html
