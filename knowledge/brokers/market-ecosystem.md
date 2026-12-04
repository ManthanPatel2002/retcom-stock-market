# Market Ecosystem — Who Does What Between an Investor's Tap and a Settled Trade

## Summary
A retail order in India passes through a chain of separately regulated institutions. **SEBI**
regulates all of them. **Exchanges** (NSE, BSE, MCX) match orders. **Clearing corporations**
(NSE Clearing, ICCL for BSE, MCXCCL for MCX) become the counterparty to every trade and settle
it. **Depositories** (NSDL, CDSL) hold shares in electronic form through **depository
participants (DPs)**. **Stock brokers** (trading members, usually also clearing members and DPs)
own the client relationship. **Banks** move money. **RTAs** keep issuers' shareholder records.
**KRAs** and **CKYC** keep reusable KYC records. **Investor protection funds** at each exchange
and depository compensate investors when a member defaults. The basic infrastructure (T+1
cycle, short-delivery auctions, IPF basics) is already in
[market infrastructure](../01-history-and-basics/market-infrastructure.md). This file adds the
**broker-centric view**: which party each broker system talks to, and what flows between them
(as of Dec 2026).

## Details

### 1. Parties and their interfaces with a broker
| Party | Role | What the broker exchanges with it | Regulation (as of Dec 2026) |
|---|---|---|---|
| **SEBI** | Regulator of all market intermediaries | Registration, periodic reports, inspections, circulars | SEBI Act 1992; **SEBI (Stock Brokers) Regulations, 2026** (notified 7 Jan 2026, replaced the 1992 regulations) |
| **Exchanges** (NSE, BSE, MCX; MSE small) | Order matching, trading-member supervision, first-level regulator of brokers | Orders and trades (via exchange APIs/leased lines), client UCC registration, surveillance alerts, margin and compliance reports, inspections | Stock exchange bye-laws; SECC Regulations 2018 |
| **Clearing corporations** (NSE Clearing Ltd, Indian Clearing Corporation Ltd (BSE), MCX Clearing Corporation) | Central counterparty: novation, netting, margins, settlement, default fund (Core SGF) | Margin files (SPAN), obligations, pay-in/pay-out of funds and securities, **client-fund upstreaming** (cash/FD lien/MF-overnight pledge) | SECC Regulations; CC bye-laws |
| **Depositories** (NSDL, CDSL) | Hold securities in demat form; pledge/re-pledge; transfers | Account opening (BO ID), **eDIS/TPIN** debit authorisation, margin pledge, corporate-action credits, statements (CAS) | Depositories Act 1996; SEBI (Depositories and Participants) Regulations 2018 |
| **Depository participant (DP)** | Depository's agent that opens and services demat accounts | Most discount brokers are CDSL DPs (e.g. Zerodha, Groww, Upstox, Dhan); some use NSDL | Same |
| **Stock broker** | Client onboarding, order routing, risk management, client money and securities handling, contract notes | Everything above + the client | Stock Brokers Regulations 2026; exchange bye-laws; PMLA |
| **Clearing member (CM)** | Settles trades with the CC. A broker is either a **self-clearing member** or uses a **professional clearing member** | Obligations, margins | CC bye-laws |
| **Banks** | Client bank accounts; broker's **client-money** and own accounts; **clearing banks** for CC settlement; payment gateways/UPI; sponsor bank for IPO UPI | Fund transfers (pay-in to broker, payouts), UPI mandates/blocks, bank-account verification (penny drop) | RBI; NPCI (UPI) |
| **RTAs** (KFin Technologies, MUFG Intime, CAMS, …) | Shareholder registers for issuers; corporate actions; MF transfer agents | Indirect: corporate-action credits come via depository; MF orders via RTA/exchange platforms | SEBI (RTA) Regulations |
| **KRAs** (CVL, NDML, CAMS KRA, KFintech KRA, DotEx) | Store and validate KYC records reusable across intermediaries | Upload new KYC; fetch existing; status Validated / Registered / On hold | SEBI (KRA) Regulations 2011 |
| **CKYC (CERSAI)** | Central KYC registry across financial sectors | Upload/download KYC with CKYC number | PMLA Rules |
| **UIDAI / DigiLocker / NPCI e-KYC Setu** | Aadhaar-based identity verification | Aadhaar OTP e-KYC (via a KUA/sub-KUA), DigiLocker document fetch | Aadhaar Act |
| **Income Tax Dept / NSDL-Protean** | PAN verification, PAN–Aadhaar link status | PAN validation API | — |
| **Investor protection funds** | Exchange IPF (NSE: max **₹35 lakh per investor per defaulting member**, since Aug 2024), depository IPF, CC's Core SGF for member defaults | Broker pays contributions (part of exchange fees); claims only after default | Exchange/depository bye-laws |
| **SCORES / ODR / exchange IGRC** | Grievance escalation | Complaint handling with SLA (see [regulation](regulation-and-compliance.md)) | SEBI circulars |
| **Data vendors / NSE Data & Analytics** | Licensed market data | Real-time feed licence for display to clients (see [market data](market-data-and-charts.md)) | Exchange data policies |

### 2. How an end-user order reaches the exchange
```mermaid
flowchart LR
  U["Investor app / web"] -->|HTTPS + auth token| GW[Broker API gateway]
  GW --> OMS[Order management system]
  OMS --> RMS{Pre-trade risk checks}
  RMS -->|reject| U
  RMS -->|pass| CTCL["Exchange gateway / trading terminal interface"]
  CTCL -->|leased line / co-location| EX["(NSE / BSE matching engine)"]
  EX -->|order ack / trade| CTCL --> OMS --> U
  EX -->|trade file| CC[Clearing corporation]
  CC -->|obligations, margins| BK[Broker back office]
  CC <-->|securities pay-in/out| DEP["(NSDL / CDSL)"]
  CC <-->|funds pay-in/out| CB[Clearing bank]
  DEP --> DEMAT[Investor's demat account]
```
Sequence: the app authenticates and sends the order → the broker's OMS validates it → the RMS
checks margin, holdings, price band, quantity freeze, order-rate limits and surveillance blocks
(ASM/GSM, F&O ban) → the order goes over the exchange's member interface (leased line or
co-location) with the client's **UCC** (unique client code) → the exchange matches it by
price-time priority and returns acks/trades → the CC novates the trade, and at end of day computes
each clearing member's obligations → on **T+1** the CC takes pay-in (funds from the clearing bank,
shares via the depository) and makes pay-out **directly to the client's demat account** (direct
pay-out since 2023). Details: [order lifecycle](order-lifecycle.md),
[technology](technology-architecture.md).

### 3. Money vs securities: who holds what
| Asset | Where it sits | Broker's control |
|---|---|---|
| Client cash for trading | Broker's **client bank accounts** (segregated), with the bulk **upstreamed to the CC** at end of day (cash / FD lien / MF overnight pledge). Bank guarantees on client funds are prohibited (since May 2023). | Limited; daily reporting, audits |
| Client shares | Client's own demat account at NSDL/CDSL | Can debit only with **eDIS/TPIN** or **DDPI** authorisation for settlement or pledges |
| Collateral (pledged shares) | Stays in client demat, **pledged** to broker then **re-pledged** to CC | Cannot be sold or used for another client |
| Funds blocked via UPI (optional) | Client's bank account (block mechanism) | Debited only on settlement |

## Flows / rules / examples (INR)
**Who earns what on a ₹1,00,000 delivery buy** (illustrative, as of Dec 2026; rates in
[taxes and costs](../01-history-and-basics/taxes-and-costs.md)): exchange transaction charge
(~₹3) → exchange; SEBI turnover fee (₹0.10) → SEBI; stamp duty (₹15) → state government; STT (₹100) →
central government; GST 18% on broker and exchange charges → government; brokerage (₹0 at many
discount brokers for delivery) → broker; DP charge on the later sell (~₹15–24 incl. GST) →
depository + DP. Most of the cost is taxes, not broker fees.

## Relevance for Retcom
- Retcom as an **advice/analytics app** sits outside this chain. It cannot hold client money or
  route orders itself unless it registers as a broker. The practical integration is a **broker
  API** (OAuth login, orders placed in the user's broker account): see
  [technology](technology-architecture.md) and [regulation](regulation-and-compliance.md).
- Any feature that "executes" trades must respect the broker's RMS rejections (show them to the
  user as they are), the static-IP/algo rules for API orders, and the T+1 settlement timing.

## Sources
- SEBI — Stock Brokers Regulations 2026 (commentary): https://blog.ipleaders.in/sebi-stock-brokers-regulations-2026-what-replaced-the-1992-framework/ ; KPMG flash news: https://www.in.kpmg.com/taxflashnews/KPMG-Flash-News-SEBI-Notifies-Stock-Brokers-Regulations-2026-and-modification-of-Technical-Glitch-Framework.pdf
- SEBI — Bank guarantees on client funds prohibited (Business Standard, Apr 2023): https://www.business-standard.com/markets/news/sebi-bars-brokers-from-creating-bank-guarantees-using-client-funds-123042500894_1.html
- SEBI — Upstreaming client funds to CCs (Business Standard, Jun 2023): https://www.business-standard.com/markets/news/sebi-makes-rule-for-upstreaming-of-client-funds-by-brokers-to-clear-corps-123060801106_1.html
- NSE — Investor Protection Fund Trust (₹35 lakh ceiling): https://www.nseindia.com/static/complaints/investor-protection-fund-trust
- NSDL https://nsdl.co.in/ ; CDSL https://www.cdslindia.com/ ; NSE Clearing https://www.nseclearing.in/ ; ICCL https://www.icclindia.com/
- Zerodha Z-Connect / In the Money — From your phone to the exchange: https://inthemoneybyzerodha.substack.com/p/from-your-phone-to-the-exchange-journey
