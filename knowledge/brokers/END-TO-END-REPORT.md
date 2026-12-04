# How an Indian Broker Platform Works — End-to-End Report (one user's journey)

## Summary
This report follows one fictional user, **Asha** (Bengaluru, salaried, first-time investor),
through a discount-broker app in **Dec 2026**: install → account opening → adding ₹50,000 →
buying a share → buying a weekly Nifty option → selling both → withdrawing money. Each stage has
a Mermaid flow, the parties involved, the rules that apply, what it costs, and a link to the
detailed file. Key takeaways for Retcom are at the end.
Detailed files: [market ecosystem](market-ecosystem.md) · [account opening](account-opening.md) ·
[funds and ledger](funds-and-ledger.md) · [order lifecycle](order-lifecycle.md) ·
[F&O on brokers](fno-on-brokers.md) · [market data and charts](market-data-and-charts.md) ·
[technology](technology-architecture.md) · [revenue models](revenue-models.md) ·
[regulation](regulation-and-compliance.md).
Labels: **[Fact]** = public rule/source; **[typical practice]/[inferred]** = common industry design,
not confirmed for a named broker. All amounts are illustrative INR.

## The cast (who is involved)
```mermaid
flowchart LR
  Asha((Asha)) --> App[Broker app]
  App --> Broker["Stock broker: OMS, RMS, back office, DP"]
  Broker --> NSE["(NSE / BSE)"]
  NSE --> CC["Clearing corp: NSE Clearing / ICCL"]
  CC --> DEP["(CDSL / NSDL)"]
  Broker --> KRA["KRA / CKYC"]
  Broker --> Bank["Banks / UPI / payment gateway"]
  SEBI{{SEBI}} -.regulates.-> Broker & NSE & CC & DEP & KRA
```
Details: [market ecosystem](market-ecosystem.md).

## Stage 1 — Install and account opening (Day 0–1)
```mermaid
flowchart TD
  A["Install app → mobile + email OTP"] --> B[PAN → ITD validation]
  B --> C{KRA record?}
  C -->|none| D["Aadhaar e-KYC via DigiLocker / e-KYC Setu"]
  C -->|validated| E[Fetch KYC]
  D --> F["Bank: UPI reverse penny drop ₹1"]
  E --> F
  F --> G["Selfie + liveness IPV, signature"]
  G --> H["Nominee (or opt-out), segments: equity + F&O with bank statement"]
  H --> I["Risk disclosures incl. SEBI F&O loss data → Aadhaar eSign"]
  I --> J["Back office: AML/PEP screening, KRA upload, UCC at NSE/BSE"]
  J --> K[CDSL BO account → 16-digit demat ID]
  K --> L[Account active, login with 2FA]
```
- Asha has no KRA record, so she does Aadhaar e-KYC. Her account is live the next working day.
  F&O is activated after she uploads a 6-month bank statement and passes the suitability questionnaire.
- She signs **DDPI**, so sells will not need a TPIN each time (optional; otherwise eDIS with TPIN + OTP).
- From **24 Dec 2026**, more of her KYC data (occupation, income) will be reusable from the KRA at other
  intermediaries.
- Cost: ₹0 account opening (as of Dec 2026). → [account opening](account-opening.md)

## Stage 2 — Adding money (Day 2, 09:00)
```mermaid
sequenceDiagram
  Asha->>App: Add ₹50,000 via UPI
  App->>PG: Create payment (client-specific reference)
  PG->>Asha: UPI intent → approve in UPI app (own linked bank only)
  PG-->>Broker: Success callback
  Broker->>Ledger: Credit ₹50,000 (available instantly)
  Broker->>CC: EOD upstream client funds (cash / FD lien / MF overnight)
```
- The "wallet" is her **ledger balance** at the broker. The money sits in segregated client
  accounts and is upstreamed to the clearing corporation at end of day. No bank guarantees can be
  made from it **[Fact]**.
- Alternative: **UPI block** (money stays blocked in her bank until settlement), offered by
  qualified stock brokers since Feb 2025. → [funds and ledger](funds-and-ledger.md)

## Stage 3 — Research and charts (Day 2, 09:10)
- Live quotes come from the exchange feed under the broker's data licence, streamed to her app by
  **WebSocket**. Charts are drawn by a charting library (TradingView/ChartIQ/in-house), with
  indicators computed on her device. Fundamentals (P/E, ROE, shareholding) come from exchange
  filings via a data vendor **[inferred for named brokers]**. → [market data and charts](market-data-and-charts.md)

## Stage 4 — Buying a share (Day 2 = T, 10:02)
```mermaid
sequenceDiagram
  Asha->>App: BUY 10 XYZ, LIMIT ₹2,400, CNC (delivery), DAY
  App->>OMS: Order (auth token)
  OMS->>RMS: Funds ₹24,000 + charges? price band? ASM/GSM? 
  RMS->>NSE: Route with UCC
  NSE-->>OMS: Ack → OPEN → filled at ₹2,399.50
  OMS-->>App: Push/WebSocket "Executed"
  Note over App: Evening: contract note e-mailed (≤ 24h)
  NSE->>CC: Trade → netting
  CC->>CDSL: T+1 pay-out: 10 XYZ directly to Asha's demat
```
- Ledger: ₹50,000 − ₹23,995 − ~₹28 statutory charges (STT ₹24, stamp ₹3.6, exchange ~₹0.7, GST) − ₹0
  brokerage (free-delivery broker) ≈ **₹25,977**.
- Shares appear as "T1" holdings on Day 3 and are fully credited to her CDSL demat. She can see them in
  the depository CAS **[Fact]**. → [order lifecycle](order-lifecycle.md)

## Stage 5 — Buying a weekly Nifty option (Day 5 = Monday, 11:30)
```mermaid
flowchart LR
  A["Option chain: Nifty weekly (Tuesday expiry)"] --> B["BUY 1 lot = 65 × 25,000 CE @ ₹120, NRML, LIMIT"]
  B --> C["RMS: full premium ₹7,800 upfront + charges; F&O risk disclosure shown"]
  C --> D[NSE match → position]
  D --> E["MTM / Greeks live in app"]
```
- Buyers pay the **full premium upfront** (SEBI, from Feb 2025). No leverage. Weekly expiry exists
  only for **Nifty 50 (Tuesday)** on NSE and **Sensex (Thursday)** on BSE **[Fact, Dec 2026]**.
- Ledger after buy: ₹25,977 − ₹7,800 − ₹20 brokerage − small charges ≈ **₹18,150**.
- Risk note: SEBI data show ~91% of individual F&O traders lost money in FY25. The app shows this
  disclosure. → [F&O on brokers](fno-on-brokers.md), [options playbook](../20-recommendation-playbooks/options-playbook.md)

## Stage 6 — Selling (Day 6 = Tuesday, expiry day)
```mermaid
sequenceDiagram
  Asha->>App: SELL 1 lot 25,000 CE @ ₹160 (10:15)
  App->>RMS: Position exists → OK
  RMS->>NSE: Order → filled
  Asha->>App: SELL 10 XYZ @ ₹2,520 (CNC)
  App->>RMS: Holdings? DDPI on file → early pay-in block at CDSL
  RMS->>NSE: Order → filled
  Note over NSE,CC: T+1 option premium credit, shares debited via early pay-in, sale proceeds credited
```
- Option: gross ₹2,600 profit; after brokerage (₹20 × 2), STT (0.15% of the ₹10,400 sell premium), exchange
  charges and GST ≈ **₹2,530 net**. Had she held it to expiry, an in-the-money index option would be
  **cash-settled** at the final settlement price (15:00–15:30 VWAP from the Dec 2026 revision **[Changes often]**).
- Share: 10 × (2,520 − 2,399.5) = ₹1,205 gross; sell charges: STT ₹25.2, DP ~₹15–24, exchange, GST → ≈ **₹1,160 net**.
  Short-term capital gain, taxed at 20% ([taxes](../01-history-and-basics/taxes-and-costs.md)).
- Sale proceeds can be reused immediately for new buys but are **withdrawable only after T+1**.

## Stage 7 — Withdrawal (Day 7 = Wednesday)
```mermaid
flowchart LR
  A["Withdraw request: full withdrawable balance"] --> B["Broker checks: settled credits, no margin blocked, no debits"]
  B --> C["Payout batch → NEFT/IMPS to linked bank"]
  C --> D[Credit by next working day]
  D --> E["Idle funds otherwise returned at monthly/quarterly running-account settlement"]
```
- Final ledger ≈ ₹18,150 + ₹10,400 (option sale less charges ≈ ₹10,360) + ₹25,200 (share sale less ≈ ₹45 charges)
  ≈ **₹53,660** withdrawable after T+1 → bank credit within 1 working day **[Fact: payout rule]**.
- Net result for Asha: ~₹3,660 profit on ₹50,000 in a week, about ₹140 of it lost to charges and taxes
  paid at trade time (income tax is separate). Most of those charges are statutory (STT, stamp, GST),
  not broker revenue. → [revenue models](revenue-models.md)

## Behind the screens (all stages)
| Concern | What the broker runs | File |
|---|---|---|
| Scale & latency | API gateway, OMS, RMS, exchange gateways, WebSocket fan-out, back-office batches | [technology](technology-architecture.md) |
| Regulation | Stock Brokers Regulations 2026, PMLA, CSCRF, glitch reporting (2 h), algo framework, SCORES 2.0/ODR | [regulation](regulation-and-compliance.md) |
| Revenue | ₹20/order F&O, intraday, MTF interest, DP/AMC, subscriptions | [revenue models](revenue-models.md) |

## Key findings
1. **The broker never holds the shares.** They sit in the client's demat at CDSL/NSDL. Client cash is
   segregated and upstreamed to the clearing corporation daily. These rules followed the Karvy case
   (2019) and have been tightened repeatedly up to the 2026 regulations **[Fact]**.
2. **Most "fees" are statutory.** On a delivery trade at a free-delivery broker, STT, stamp duty and GST
   are larger than brokerage.
3. **Discount-broker revenue depends on active F&O traders.** SEBI's 2024–25 F&O measures and
   "true to label" pricing pushed brokers toward MTF, distribution and price increases.
4. **The tech core (OMS/RMS) is often licensed.** Differentiation is in the app, the data/charting
   experience, pre-OMS filtering and reliability. Exchange data licensing is a real cost and constraint.
5. **APIs are now regulated.** Static IP, order-rate thresholds and algo registration apply from
   1 Apr 2026, and that affects any third-party app (like Retcom) that places orders.

## Relevance for Retcom (recommendations)
- **Integrate, don't become a broker.** Use broker APIs (OAuth; orders in the user's own account) for
  holdings, margins and execution. Keep Retcom's role as analysis/advice (RA/IA rules apply for
  personalised advice).
- **Respect the broker's view of the user**: enabled segments, available margin, holdings, T1 status,
  DDPI/eDIS needs, MIS square-off times, expiry days, physical settlement.
- **Costs and taxes in every idea.** Keep a broker pricing config ([revenue models](revenue-models.md)) and
  reject ideas whose expected edge is below costs.
- **Data licensing.** Showing real-time prices to many users needs a licensed source. Plan for it before launch.
- **If auto-execution is ever offered**: algo-vendor empanelment, exchange algo IDs, static IP, ≤ 10 orders/s,
  per-user consent, kill switch, and glitch reporting.

## Open questions (not resolved from public sources, Dec 2026)
- Exact delivery brokerage/AMC for Groww, Upstox and Angel One (pricing pages and aggregators conflict).
- Which OMS and fundamentals-data vendors each named broker uses (not public).
- Final status of the nominee cap (10 vs proposed 4) and the full list of 24 Dec 2026 KYC changes.
- Whether SEBI will remove weekly expiries (reported as under study, Aug 2026).
- Running-account retention limits and record-retention periods in the 2026 master circular.

## Sources
See each linked file's Sources section. Key primary sources:
- SEBI — circulars and regulations: https://www.sebi.gov.in/legal/circulars/ ; press release on the glitch framework (Jan 2026): https://www.sebi.gov.in/media-and-notifications/press-releases/jan-2026/ease-of-compliance-initiative-review-of-framework-to-address-the-technical-glitches-in-stock-brokers-electronic-trading-systems-_99003.html
- NSE — Members' FAQs on settlement: https://www.nseindia.com/static/trade/members-faqs-actual-settlement-of-funds-and-securities ; IPF: https://www.nseindia.com/static/complaints/investor-protection-fund-trust ; real-time data: https://www.nseindia.com/static/market-data/real-time-data-subscription
- Zerodha — Charges: https://zerodha.com/charges ; Kite Connect: https://zerodha.com/products/api ; Zerodha Tech blog: https://zerodha.tech/
- Groww — Pricing: https://groww.in/pricing ; Upstox — https://upstox.com/brokerage-charges/ ; Angel One — https://www.angelone.in/angel-one-brokerage-charges ; Dhan — https://dhan.co/pricing/
