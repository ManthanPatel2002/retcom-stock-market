# Sector Guide — Banks, NBFCs, Insurance, AMCs and Capital-Market Firms

## Summary
Financials are the largest sector in Indian indices (roughly a third of Nifty 50 weight
**[Changes often — check NSE factsheet]**). Banks and NBFCs earn the **spread** between what they
lend at and what they borrow at, so the analysis is about **growth × margin × asset quality ×
capital**. Their "raw material" is money, which makes them **leveraged** (assets 8–12× equity)
and **cyclical through credit costs**. Non-financial ratios (EBITDA, D/E, Altman, Beneish) do
not apply. Insurers are valued on **embedded value** and new-business profitability, and AMCs
and brokers on **AUM and market activity**. Regulators: **RBI** (banks, NBFCs), **IRDAI**
(insurance), **SEBI** (AMCs, brokers, exchanges).

## Detailed explanation

### 1. Bank P&L logic
```
NII  = interest earned − interest expended
NIM  = NII / average interest-earning assets          (typ. private banks 3.5–4.5%, PSU 2.8–3.3% [Opinion, Changes often])
core PPOP = NII + fee income − operating expenses     (exclude treasury gains)
cost_to_income = opex / (NII + other income)
credit_cost = provisions for loan losses / average advances    (annualised)
ROA = PAT / avg total assets  ;  ROE = ROA × leverage (avg assets / avg equity)
ROA tree: NIM + fees/assets − opex/assets − credit cost − tax ≈ ROA
```

### 2. Balance-sheet and asset-quality KPIs
| KPI | Formula | Good **[Opinion]** | Warning |
|---|---|---|---|
| Loan growth | y/y advances | 1–1.5× nominal GDP | > 25% for years (risk build-up) |
| CASA ratio | (current + savings deposits) / total deposits | > 40% | Falling fast (cost of funds ↑) |
| CD ratio | advances / deposits | 75–85% | > 90% (funding strain; RBI scrutiny) |
| GNPA % | gross NPAs / gross advances | < 2% | Rising 2+ quarters |
| NNPA % | (GNPA − provisions) / net advances | < 0.7% | |
| PCR | specific provisions / GNPA | > 70% | < 50% |
| Slippage ratio | fresh NPAs / opening standard advances (annualised) | < 1.5% | > 3% |
| SMA-1/SMA-2 book | overdue 31–60 / 61–90 days | Small, stable | Rising (future NPAs) |
| Restructured book | % of advances | < 1% | |
| CRAR / CET1 | capital / risk-weighted assets | CET1 > 12% | Near Basel III minimums (CET1 5.5% + 2.5% CCB, CRAR 9% + CCB per RBI; D-SIB buffers extra) |
| LCR | HQLA / 30-day outflows | > 110% | Near 100% |
| Unsecured retail share | % of loans | Stable | Fast growth (RBI raised risk weights in Nov 2023) |
**NPA recognition [Fact]**: an account is NPA when interest/principal is overdue > 90 days.
Expected-credit-loss provisioning for banks is being introduced by RBI **[Changes often — check
the RBI ECL framework timeline]**.

### 3. NBFC / HFC specifics
| KPI | Note |
|---|---|
| AUM growth, disbursements | Segment mix (gold, vehicle, MSME, microfinance, housing, unsecured personal) |
| Spread = yield on loans − cost of funds | NBFCs fund from banks, bonds, CPs (no CASA) → rate-sensitive |
| GS3 / NS3 (stage-3 assets, Ind AS 109) | NBFC equivalent of GNPA/NNPA |
| ALM (asset–liability maturity) gaps | IL&FS/DHFL (2018–19) failed on short-funding long assets |
| Capital adequacy | RBI scale-based regulation (base / middle / upper / top layers) |
| Credit rating | Funding cost depends on it |

**Other lender types** **[Fact unless marked]**
| Type | What is different | Extra KPIs / risks |
|---|---|---|
| **Small finance banks (SFBs)** | Banks licensed (2015 onwards) to serve small borrowers; must lend a high share to priority sectors and keep a large share of loans small-ticket **[Changes often — RBI licensing guidelines]** | Higher yields and higher credit costs; deposit franchise building (CASA low at start); microfinance exposure; path to universal-bank licence |
| **Payments banks** | Take deposits (with a per-customer balance cap) and offer payments; **cannot lend** | Fee income, float yield on government securities; regulatory actions are a major risk (RBI restrictions on Paytm Payments Bank, Jan 2024) |
| **Microfinance (NBFC-MFI, SFBs)** | Unsecured group loans to low-income households | Collection efficiency, PAR 30/90 (portfolio at risk), borrower over-indebtedness, state-level events (elections, loan-waiver talk, floods); 2024–25 stress cycle raised credit costs |
| **Housing finance (HFCs)** | Regulated by RBI (supervised with NHB); long-tenure home loans | Spread, ALM, LAP (loan against property) share, builder-loan exposure |
| **Gold-loan NBFCs** | Loans against gold jewellery, short tenure | LTV cap, gold-price falls, auction losses |

### 4. Insurance
| Type | KPIs | Valuation |
|---|---|---|
| Life | APE (annualised premium equivalent), **VNB** and **VNB margin** = VNB / APE, product mix (ULIP vs protection vs non-par), persistency (13th/61st month), **EV** and RoEV (operating return on EV), solvency ratio (IRDAI min 150%) | **P/EV** (price / embedded value); multiple of VNB |
| General / health | GDPI (gross direct premium), **combined ratio** = loss ratio + expense ratio (< 100% = underwriting profit), investment yield, solvency | P/E, P/B |
**[Fact]** Life-insurer accounting profit understates value creation (new-business strain), so use EV.

### 5. AMCs, brokers, exchanges, depositories
| Business | Drivers | KPIs |
|---|---|---|
| AMCs | Equity AUM share, SIP flows, market levels | QAAUM, equity mix, yield (bps of AUM, falling with TER cuts), operating profit/AUM |
| Brokers | Market volumes, F&O activity, client additions | Active clients, F&O share of revenue, interest on MTF/float |
| Exchanges (BSE listed; NSE IPO pending [Uncertain]) | Options premium turnover, cash ADTV | Transaction revenue per crore, market share |
| Depositories (CDSL, NSDL) | Demat accounts, transactions, IPOs | Accounts, revenue per account |
**[Fact]** SEBI's F&O curbs (Nov 2024 onwards) and the STT increase (Apr 2026) reduce F&O
volumes, which matters most for discount brokers and exchanges.

### 6. Valuation
```
justified P/B = (ROE − g) / (Ke − g)
example: ROE 16%, g 11%, Ke 13.5% → P/B = 5/2.5 = 2.0×
adjusted book (ABV) = book value − NNPA × (1 − provision haircut) ... use for PSU banks with stressed books
residual income value = BV₀ + Σ (ROE_t − Ke) × BV_{t−1} / (1+Ke)^t
```
**[Opinion]** Market convention: banks on P/ABV vs sustainable ROE; NBFCs on P/B and P/E;
life insurers on P/EV; AMCs/brokers/exchanges on P/E with cyclicality.

### 7. Cycle and macro
- Hiking cycle: banks with high EBLR loans + high CASA gain NIM first; NBFCs lose (cost of
  funds ↑). Cutting cycle: the reverse ([rates](../13-economics-macro/monetary-policy-and-rates.md)).
- Credit cycle: credit costs bottom late in an upcycle. Rising slippages in one segment
  (microfinance 2024–25, unsecured personal loans) are the early warning.
- PSU banks: bond-portfolio MTM gains/losses swing profits with yields; government
  recapitalisation, mergers and disinvestment are event risks.

### 8. Red flags
Loan growth far above peers with low yields (mispricing risk); falling PCR while GNPA rises;
large "other assets"/"security receipts"; evergreening hints (restructuring, refinancing of
stressed borrowers); frequent capital raises; divergence between RBI-assessed and reported NPAs
(disclosed in notes when material); deposit growth lagging loan growth for years; regulatory
actions (RBI business restrictions on lenders or payment banks).

## Formulas / examples (INR)
**ROA tree (₹ crore, avg assets 1,00,000)**: NII 3,800 (NIM-ish 3.8%), fees 1,200, opex 2,500,
credit cost 600 → PBT 1,900 → PAT 1,420 (25.2% tax) → **ROA 1.42%**; leverage 11× → **ROE ≈ 15.6%**.
If credit cost rises to 1.6% of assets (₹1,600), PAT falls to ₹673 → ROA 0.67%, ROE ≈ 7.4%. Credit
cost is the swing factor in the cycle.

## How to use it in trading/investing
- Screen: ROA > 1.3%, GNPA stable/falling, PCR > 65%, CET1 > 13%, CASA > 35%, loan growth 12–22%.
- Results day focus: NIM change vs guidance, slippages, credit cost, deposit growth.
- Bank Nifty options react to RBI policy and large-bank results. Use the event calendar.

## Common mistakes
- Using EBITDA, D/E, current ratio or Altman Z for lenders.
- Valuing life insurers on P/E.
- Ignoring treasury gains in "beats" (non-core).

## Sources
- RBI — Report on Trend and Progress of Banking; Financial Stability Report: https://www.rbi.org.in/Scripts/AnnualPublications.aspx
- RBI — Master Circular on IRAC norms (NPA classification): https://www.rbi.org.in/
- RBI — Basel III capital regulations; scale-based regulation for NBFCs (Oct 2021): https://www.rbi.org.in/
- IRDAI — Solvency, annual reports: https://irdai.gov.in/
- AMFI — industry AUM, SIP data: https://www.amfiindia.com/
- Damodaran, A. — valuing financial service firms (excess-return models): https://pages.stern.nyu.edu/~adamodar/
- RBI — Guidelines for licensing of small finance banks and payments banks: https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx
- RBI press release — Action against Paytm Payments Bank (31 Jan 2024): https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=57224
- RBI — Regulatory framework for microfinance loans (Mar 2022): https://www.rbi.org.in/Scripts/NotificationUser.aspx
