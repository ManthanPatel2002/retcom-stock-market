# Account Opening — Trading + Demat Accounts at an Indian Broker

## Summary
Opening an account at an online broker takes about 10–30 minutes in the app. Behind it is a
regulated **KYC (know-your-customer)** pipeline: PAN check → KYC fetch from a **KRA** or
**CKYC**, or fresh **Aadhaar e-KYC** (OTP via a licensed KUA/sub-KUA, DigiLocker, or NPCI's
**e-KYC Setu**) → **in-person verification** (IPV, done by live **video** or geo-tagged selfie
plus liveness) → **bank account verification** (penny drop or reverse penny drop) →
**nomination** (or explicit opt-out) → **risk disclosures** and agreements, signed with
**Aadhaar eSign** → upload to the **KRA** → **UCC** registration at each exchange → **demat
account (BO ID)** creation at the DP's depository (CDSL or NSDL). Optional steps: **segment
activation** for F&O/commodities (needs income proof), **DDPI** (lets the broker debit shares
for sells and pledges without a TPIN each time), MTF, and API access. As of Dec 2026 the
rules keep changing. A SEBI KYC overhaul is effective **24 Dec 2026**: more data held
centrally at KRAs, and fewer repeat submissions across intermediaries.

## Details

### 1. Step-by-step flow (typical online resident individual)
```mermaid
flowchart TD
  A[Install app, mobile OTP, email OTP] --> B["PAN entry → PAN validation with ITD/Protean, name + DOB match"]
  B --> C{KRA / CKYC record exists?}
  C -->|Validated| D[Fetch KYC, confirm details]
  C -->|Not found / On hold| E["Aadhaar e-KYC: DigiLocker or OTP via KUA / e-KYC Setu"]
  D --> F["Personal details: occupation, income range, marital status, FATCA/PEP declarations"]
  E --> F
  F --> G["Bank account: IFSC + account no. → penny drop, or UPI reverse penny drop"]
  G --> H["Photo/selfie + liveness, signature capture, IPV / VIPV"]
  H --> I["Nominee details or opt-out (video/eSign)"]
  I --> J["Segments: equity default; F&O/commodity need income proof"]
  J --> K["Agreements + risk disclosure, Aadhaar eSign"]
  K --> L["Broker back office checks: PAN–name match, AML screening, duplicates"]
  L --> M["KRA upload, UCC registration with NSE/BSE/MCX"]
  M --> N["BO account opened at CDSL/NSDL → 16-digit demat ID"]
  N --> O["Welcome mail: client ID, DP ID, login → account active"]
```

### 2. Each step in detail
| Step | Rule / practice (as of Dec 2026) | Label |
|---|---|---|
| PAN | Mandatory for all securities-market accounts; verified with the Income Tax database; PAN must be linked to Aadhaar or the KYC can be put "on hold" | **[Fact]** |
| KRA status | **Validated** (PAN, Aadhaar, contact verified with the source) = portable across intermediaries; **Registered** = usable but not fully source-validated; **On hold** = cannot transact until fixed (e.g. unvalidated email/mobile, PAN–Aadhaar not linked). KRAs must independently validate records with the source (UIDAI, ITD) since Apr 2024 | **[Fact]**; exact status criteria differ between sources **[Uncertain]** |
| CKYC | Central KYC registry (CERSAI); intermediaries upload/download records with a 14-digit CKYC number | **[Fact]** |
| Aadhaar e-KYC | Only via a licensed **KUA** or **sub-KUA** (the SEBI KYC master circular lists eligible entities); alternatives: **DigiLocker** documents, **NPCI e-KYC Setu** (approved Jul 2025; verifies without the broker storing the Aadhaar number). The Aadhaar number itself must be masked/not stored except as allowed | **[Fact]** |
| IPV / VIPV | In-person verification can be done by **live video** with the broker's KYC agent, or by the app's own process (live photo + geo-location + random question) as permitted by SEBI's 2020 relaxations | **[Fact]**; app details **[typical industry practice]** |
| Bank | Account in the client's own name; verified by penny drop (₹1 credit with name match) or reverse penny drop (client pays ₹1 by UPI). Up to 5 bank accounts can be linked at most brokers; payouts go only to linked accounts | **[Fact]** own-name rule; count **[typical practice]** |
| Nomination | Demat accounts need nomination or a formal opt-out. Jan 2025 SEBI circular (effective 1 Mar 2025): **up to 10 nominees** with % shares and identifiers; some parts deferred (Dec 2025); a **Mar 2026 draft proposed reducing the cap to 4** to match banks **[Changes often — check current SEBI circular]**. From Sept 2026, single-holder demat accounts must nominate or opt out (press, May 2026) | **[Changes often]** |
| Risk disclosure | Must accept exchange/SEBI risk disclosure documents and rights & obligations; **F&O risk disclosure** with SEBI loss statistics is shown before F&O activation and on login | **[Fact]** |
| Segment activation | Equity cash by default. **F&O, currency, commodity** require **financial proof**: 6-month bank statement, ITR acknowledgement, Form 16, salary slip, net-worth certificate, or holdings statement. Brokers also run a suitability/experience questionnaire | **[Fact]**; questionnaire **[typical practice]** |
| DDPI (Demat Debit and Pledge Instruction) | Replaced the broad Power of Attorney in **2022** (effective dates reported as Jul–Nov 2022). Limited to: debit for settlement of the client's trades, margin pledge/re-pledge, MF transactions on exchange platforms, tendering in open offers/buybacks. **Optional**: without it, each sell needs **eDIS** authorisation with the depository **TPIN + OTP** | **[Fact]** |
| UCC registration | Broker registers the client's unique client code (PAN-based) with each exchange before the client can trade. The 6 KYC attributes (name, PAN, address, mobile, email, income range) must match the KRA | **[Fact]** |
| Demat creation | Broker as DP opens a **BO account** at CDSL (16 digits) or NSDL (`IN` + 14 characters). **BSDA** (basic services demat account) applies automatically if holdings ≤ ₹10 lakh (with lower or nil AMC); verify the threshold | **[Fact]** BSDA; threshold **[Changes often]** |
| Timelines | Most online accounts open in 24–72 hours after eSign (KRA and exchange registration batches) | **[typical practice]** |

### 3. KYC changes to track **[Changes often]**
- **24 Dec 2026**: SEBI KYC overhaul (Nov 2026 circular, as reported). Occupation and income range
  are held centrally at KRAs, investors do not resubmit the same data to each intermediary, KYC
  data sharing is restricted after account closure, and verification of an Aadhaar-seeded mobile
  number is optional for intermediaries reading it from a KRA. Read the circular before
  implementing.
- **3 Dec 2026**: easier digital onboarding for NRIs/OCIs from FATF-compliant countries (press).
- Nomination cap (10 → 4 proposal) still pending as of the Dec 2026 check.

## Flows / rules / examples (INR)
**A typical new user (illustrative)**: KRA "Validated" (fast path) → no Aadhaar step → bank by
UPI reverse penny drop (₹1 refunded) → selfie IPV → one nominee at 100% → equity only → eSign →
account live the next working day. Adding F&O later: upload a 6-month bank statement showing an
average balance (brokers often use ≥ ₹10,000 **[typical practice]**) → F&O questionnaire and risk
disclosure → activation in 24–48 hours.

**Fees**: account opening is free at most discount brokers (as of Dec 2026). AMC varies
(see [revenue models](revenue-models.md)).

## Relevance for Retcom
- Retcom does not need its own KYC unless it becomes a regulated intermediary (RA/IA/broker).
  For personalised advice as an RA/IA, SEBI requires KYC of advisory clients (via KRA), risk
  profiling and suitability ([SEBI RA/IA](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md)).
- Use broker-side **segment activation status** (available from broker APIs as the user's
  enabled segments) to hide F&O ideas from users without F&O enabled.
- Never store Aadhaar numbers. PAN and bank details are sensitive data (DPDP Act; encrypt at rest).

## Sources
- SEBI — Investor education: KYC procedure (presentation): https://investor.sebi.gov.in/pdf/reference-material/ppt/PPT-2%20KYC%20Procedure%20%28Opening%20of%20Trading%20and%20Demat%20Account%29.pdf
- SEBI — KYC FAQs (May 2024): https://www.sebi.gov.in/sebi_data/faqfiles/may-2024/1715694256793.pdf
- Angel One — SEBI approves e-KYC Setu (Jul 2025): https://www.angelone.in/news/sebi-approves-e-kyc-setu-to-simplify-digital-onboarding-in-securities-market
- Kotak Neo — SEBI new KYC rules from 24 Dec 2026: https://www.kotakneo.com/news/regulations/sebi-new-kyc-rules-from-december-24-2026-ease-demat-account-opening-with-six-key-changes/
- Upstox — SEBI overhauls investor KYC process (Nov 2026): https://upstox.com/news/personal-finance/financial-regulations/sebi-overhauls-investor-kyc-process-aims-to-cut-paperwork-and-simplify-onboarding/article-203997/
- Fyers — KRA statuses explained: https://support.fyers.in/portal/en/kb/articles/what-is-a-kra-and-what-does-it-mean-if-my-kyc-status-is-on-hold-rejected-or-under-process
- Moneylife — Up to 10 nominees (Jan 2025): https://moneylife.in/article/sebi-allows-up-to-10-nominees-in-mutual-funds-demat-accounts/76086.html ; SEBI draft (Mar 2026): https://www.sebi.gov.in/sebi_data/attachdocs/mar-2026/1773726375550.pdf
- Business Today — single holders must nominate or opt out from Sept 2026: https://www.businesstoday.in/amp/markets/story/new-sebi-rules-single-demat-account-holders-must-nominate-or-formally-opt-out-from-sept-534051-2026-05-29
- Zerodha support — DDPI: https://support.zerodha.com/category/your-zerodha-account/your-profile/ddpi/articles/activate-ddpi ; Groww — What is DDPI: https://groww.in/blog/what-is-demat-debit-and-pledge-instruction
