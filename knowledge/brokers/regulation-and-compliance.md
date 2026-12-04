# Broker Regulation and Compliance — SEBI Stock Broker Rules, KYC/AML, Cyber, Audits, Grievances, Prohibitions

## Summary
Stock brokers are regulated at **three levels**: **SEBI** (Act, regulations, master circulars),
**exchanges and clearing corporations** (bye-laws, membership rules, inspections, penalties), and
**depositories** (for the DP business). Since **7 Jan 2026** the core law is the **SEBI (Stock
Brokers) Regulations, 2026**, which replaced the 1992 regulations. Its main themes are
governance (a resident designated director, a compliance officer), client-asset segregation
written into the regulations, the option to carry out other regulated financial activities, and
material-change reporting. Around it sit the **PMLA** (KYC/AML), the **CSCRF** (cyber security),
the **technical glitch framework**, **client-fund rules** (upstreaming, no bank guarantees,
running-account settlement), **audits** (internal, system, cyber, inspections), **grievance
redressal** (broker → exchange → **SCORES 2.0** → **ODR**), **advertising rules** (no
association with unregistered finfluencers, no performance promises), and investor-protection
funds. SEBI's general overview is in [SEBI overview](../02-official-sources/sebi-overview.md).
Rules for Retcom as an advice product are in [RA/IA compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md).
All points are as of Dec 2026 **[Changes often]**.

## Details

### 1. Registration and governance
| Requirement | Rule | Label |
|---|---|---|
| Registration | Membership of an exchange (trading member / clearing member) + SEBI registration; separate DP registration with SEBI via a depository | **[Fact]** |
| Net worth | Minimum net worth by activity (higher for clearing members, MTF ≥ ₹3 crore for corporate brokers) | **[Fact]**; amounts **[Changes often]** |
| Stock Brokers Regulations 2026 | ≥ 1 designated director resident in India ≥ 182 days/year (6-month transition); compliance officer; 2-year experience for applicants; may undertake other regulated activities (RBI, IRDAI, PFRDA, IFSCA…) with conditions; wider material-change reporting; broker can also be a clearing member with exchange/CC approval | **[Fact — secondary sources; confirm on gazette]** |
| Qualified Stock Brokers (QSB) | Large brokers designated by SEBI on client count, client assets, trading volume and end-of-day client balances. Extra obligations: governance, risk management, investor grievance systems, **UPI block / 3-in-1 facility** (Feb 2025) | **[Fact]** |
| Authorised persons (APs) | Sub-broker category abolished (2018–19). Agents now act as **APs** under a broker, who is responsible for them | **[Fact]** |

### 2. KYC / AML (PMLA)
- **[Fact]** Client due diligence under the PMLA 2002 and the SEBI AML master circular: KYC via
  KRA/CKYC, beneficial ownership for non-individuals, **PEP** screening, sanctions lists (UN, MHA), risk
  categorisation (low/medium/high), ongoing monitoring of transactions against the client's income
  profile, **STR** (suspicious transaction reports) to **FIU-IND**, record retention (8 years under
  PMLA as amended / SEBI rules **[Uncertain — check current period]**).
- **[Fact]** Periodic KYC updates; income/net-worth declaration updated yearly for derivatives clients.
- **[Fact]** Third-party fund receipts and payouts are prohibited (own linked bank account only).

### 3. Client assets
- **Funds**: segregation; end-of-day **upstreaming** to CCs; **no bank guarantees** on client funds; daily
  client-balance reporting reconciled by exchanges; **running-account settlement** monthly/quarterly
  ([funds and ledger](funds-and-ledger.md)).
- **Securities**: stay in the client's demat. Broker access only via **DDPI** (limited purposes) or
  **eDIS**. Collateral via **pledge/re-pledge** in the depository system (no transfer to the broker pool
  since 2020). Unpaid securities go to a client-specific unpaid-securities pledge **[Fact]**.
- **Prohibited**: using one client's funds/securities for another client or for the broker's own
  purposes; the 2019 Karvy case (client shares pledged for the broker's own loans) led to these rules **[Fact]**.

### 4. Technology, cyber and operations
| Area | Rule (as of Dec 2026) |
|---|---|
| **CSCRF** (SEBI Aug 2024; effective 2025, some deadlines extended to 30 Jun 2025) | Graded by entity category: governance (board-approved cyber policy, CISO), identify/protect/detect/respond/recover functions, **SOC** (own or market SOC), VAPT, periodic **cyber audit**, incident reporting (CERT-In within **6 hours**; SEBI/exchanges), **data localisation** in India, cloud-usage framework |
| Technical glitches | Brokers with > 10,000 clients: notify exchanges and clients within **2 hours**; RCA within **14 working days**; capacity planning (≥ 1.5× peak), BCP-DR drills (Jan 2026 revision) |
| Algos / APIs | Retail algo framework: broker approval of algos, exchange-issued algo IDs, static IP, OPS threshold 10/s, vendor empanelment; broker responsible for its API ecosystem (fully enforced 1 Apr 2026) |
| System audit | Annual (or half-yearly for larger brokers) system audit by a CISA/DISA-qualified auditor, submitted to exchanges |
| Records | Order/trade logs, call recordings for phone orders, contract notes, KYC: retained per exchange/SEBI rules (5–8 years) **[Changes often]** |

### 5. Audits and inspections
- **[Fact]** Internal audit (half-yearly) by an independent CA/CS/CMA firm; **exchange inspections**
  (risk-based, at least yearly for large brokers); **SEBI inspections**; DP **concurrent/internal audit**
  under depository rules; **net-worth certificates** and **client-fund reconciliation** certificates.
- Penalties: exchange penalties per violation (e.g. margin shortfall, client-fund misuse, UCC errors),
  SEBI adjudication, suspension/expulsion. Expulsion or default triggers the **IPF** claims process
  (NSE up to **₹35 lakh per investor per defaulting member**, since Aug 2024).

### 6. Investor grievance redressal
```mermaid
flowchart LR
  A["Complaint to broker: grievance desk / email"] -->|no reply or unsatisfied| B["SCORES 2.0 (SEBI) — auto-routed to broker + exchange"]
  B -->|Action Taken Report within 21 days| C{Satisfied?}
  C -->|No, within 15 days| D["First review by exchange (designated body)"]
  D -->|No| E[Second review by SEBI]
  B -.-> F["ODR portal: conciliation → online arbitration"]
  A -.-> F
```
- **[Fact]** SCORES 2.0 (launched Apr 2024): a complaint must be lodged within one year of the cause of action;
  the entity must respond within **21 calendar days**; two review levels.
- **[Fact]** **ODR** (Online Dispute Resolution, SEBI Jul–Aug 2023): market-wide portal for conciliation and
  online arbitration through empanelled ODR institutions. Timelines per SEBI circular (reported:
  conciliation 21 days + 10, arbitration 30 days + 30) **[Uncertain — check current circular]**.
- **[Fact]** Brokers must display the **investor charter**, grievance escalation matrix, and complaint data
  (monthly) on their websites.

### 7. What brokers are not allowed to do **[Fact]**
- Guarantee returns, or run "assured return" / profit-sharing schemes. Deal in **dabba** (off-exchange) trading.
- Associate with or pay **unregistered finfluencers** who give advice or make return claims (SEBI Aug 2024).
- Use client funds or securities for their own or other clients' purposes. Create bank guarantees from client funds.
- Accept funds from, or pay to, third parties. Accept cash beyond permitted limits.
- Trade on client accounts without explicit instructions (unauthorised trades). Execute discretionary
  trades unless registered for that (e.g. PMS).
- Provide **research/advice** without RA/IA registration (unless exempt). Show past or expected
  returns of algos/strategies in ads (exchange advertising code). Offer **"black-box" algos** to retail
  without exchange registration.
- Promote trading via games, leaderboards or contests with rewards linked to trading (exchange
  directions on gamification and referrals **[Changes often]**).
- Allow trading in banned F&O stocks beyond reduction of positions; ignore surveillance (ASM/GSM) rules.
- Front-run clients or misuse client order information.

## Flows / rules / examples (INR)
**A glitch on expiry day (illustrative)**: at 10:05 IST the order API fails for 40 minutes → broker
notifies NSE/BSE and clients by **12:05** (2-hour rule), switches to DR or the exchange's alternative
square-off arrangement, logs affected orders, and files the RCA within 14 working days. Client
compensation for losses is decided case by case (via grievance/ODR); it is not automatic.

## Relevance for Retcom
- Retcom is **not a broker**. Its obligations come from the RA/IA regulations (if it gives personalised
  advice), the **DPDP Act**, and the **algo-vendor** rules (if strategies auto-execute through broker APIs).
  It must not touch client funds or securities.
- Copy good practice: a grievance desk with SLA tracking, a published investor charter, an incident
  runbook with a 2-hour notification target, and no performance claims in marketing.

## Sources
- SEBI — Stock Brokers Regulations 2026 (commentary): https://blog.ipleaders.in/sebi-stock-brokers-regulations-2026-what-replaced-the-1992-framework/ ; Legal500: https://www.legal500.com/intelligence/india/corporate-commercial-law/sebi-stock-brokers-regulations-2026-governance-client-protection-and-new-business-opportunities ; KPMG: https://www.in.kpmg.com/taxflashnews/KPMG-Flash-News-SEBI-Notifies-Stock-Brokers-Regulations-2026-and-modification-of-Technical-Glitch-Framework.pdf
- SEBI — Technical glitch framework review (Jan 2026): https://www.sebi.gov.in/media-and-notifications/press-releases/jan-2026/ease-of-compliance-initiative-review-of-framework-to-address-the-technical-glitches-in-stock-brokers-electronic-trading-systems-_99003.html
- Angel One — CSCRF deadline extended to 30 Jun 2025: https://www.angelone.in/news/sebi-extends-deadline-for-cybersecurity-framework-compliance-to-june-30-2025
- SEBI — SCORES: https://investor.sebi.gov.in/sebi_scores.html ; SCORES 2.0 circular (Sep 2023): https://nsearchives.nseindia.com/web/sites/default/files/inline-files/SEBI_Circular_20092023.pdf ; Bar & Bench explainer: https://www.barandbench.com/law-firms/view-point/the-viewpoint-sebis-redressal-of-investor-grievance-through-scores-platform-and-online-dispute-resolution
- SEBI — ODR portal: https://smartodr.in/
- NSE — IPF ceiling ₹35 lakh (press release Aug 2024): https://nsearchives.nseindia.com/web/sites/default/files/2024-08/PR_cc_13082024.pdf
- Business Standard — QSBs to offer UPI block / 3-in-1 (Nov 2024): https://www.business-standard.com/amp/markets/stock-market-news/sebi-directs-qsbs-to-add-block-mechanism-or-3-in-1-trading-facilities-124111101467_1.html
- SEBI — Restrictions on association with unregistered persons (finfluencers), Aug 2024: https://www.sebi.gov.in/legal/circulars/
