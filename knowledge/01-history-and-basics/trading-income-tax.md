# Tax on Trading Income — Intraday, F&O, Losses, Audit, Advance Tax (India)

## Summary
Indian tax law splits market income into **capital gains** (delivery-based investing) and
**business income** (trading). **Intraday equity** is **speculative business income**.
**F&O** (equity, commodity, currency derivatives on recognised exchanges) is **non-speculative
business income**. Both are taxed at **slab rates**, filed in **ITR-3**, may need a **tax audit**
depending on "turnover" (computed under the ICAI method, not contract value), and must pay
**advance tax** in instalments. Losses have different set-off and carry-forward rules: F&O
losses carry forward 8 years, speculative losses 4 years (and set off only against
speculative income). From **1 Apr 2026** the **Income-tax Act, 2025** replaced the 1961 Act
with new section numbers. Mapping confirmed by several sources: tax audit 44AB → **Sec 63**,
presumptive 44AD/44ADA/44AE → **Sec 58**. Sections for speculative business and loss set-off /
carry-forward differ between secondary sources **[Uncertain — use the Income Tax Department's
old-to-new table]**. The substance (speculative vs non-speculative, 4/8-year carry-forward) carried over.
Capital-gains rates and transaction charges: [taxes and costs](taxes-and-costs.md).
**Not tax advice.** Retcom must say this, and refer users to a CA for filing.

## Detailed explanation

### 1. Classification **[Fact — 1961 Act terms; carried into the 2025 Act]**
| Activity | Head of income | Rate |
|---|---|---|
| Delivery equity held ≤ 12 months | STCG (old Sec 111A) | 20% (+ surcharge, cess) |
| Delivery equity held > 12 months | LTCG (old Sec 112A) | 12.5% above ₹1.25 lakh/yr |
| Intraday equity (no delivery) | Speculative business income (old Sec 43(5)) | Slab |
| F&O on recognised exchanges | Non-speculative business income (exempted from "speculative" by old Sec 43(5)(d)) | Slab |
| Very frequent delivery trading | Can be business income if trading is the main activity (CBDT Circular 6/2016: taxpayer's consistent choice for listed shares held > 12 months respected) | Slab |
| Buyback proceeds (from 1 Apr 2026) | Capital gains for shareholders (promoters: higher effective rate) | As per holding |
| Dividends | Other sources | Slab; TDS 10% above ₹10,000 per company |

### 2. Set-off and carry-forward
| Loss type | Same-year set-off | Carry forward | Against what later |
|---|---|---|---|
| F&O (non-speculative business) loss | Any income except **salary** (and except speculative-only restrictions) | **8 years** | Business income only |
| Intraday (speculative) loss | Only speculative income | **4 years** | Speculative income only |
| STCL | STCG and LTCG | 8 years | STCG/LTCG |
| LTCL | LTCG only | 8 years | LTCG only |
**[Fact]** Carry-forward is allowed only if the return is filed **by the due date** (31 July for
non-audit cases; 31 October for audit cases, usually; check the yearly notifications).

### 3. Turnover for tax audit (ICAI Guidance Note on Tax Audit, revised 2022)
```
for each squared-off trade (futures or options):  diff_i = sell_value − buy_value   (per trade)
turnover = Σ |diff_i|                        # absolute sum of profits and losses
(for options, the 2022 revision no longer adds premium on sale separately) [Uncertain — some practitioners still add it]
for delivery of stock options/futures: full sale value of the delivered shares is part of turnover
intraday equity turnover = Σ |profit or loss per scrip per day|
```
Audit thresholds (old Sec 44AB / new Sec 63) **[Changes often]**:
- Turnover > **₹10 crore** if cash receipts and payments are ≤ 5% (true for almost all traders), else > ₹1 crore.
- Presumptive scheme (old Sec 44AD): if a trader opted for it earlier and now declares profit
  below 6% of turnover (digital) **and** total income exceeds the basic exemption, an audit can
  be triggered. Many F&O traders with losses below the exemption limit need no audit.
**[Fact]** Broker "turnover" (contract value) is not tax turnover. Using it wrongly can push
users into unneeded audits or into notices.

### 4. Expenses deductible against business income
Brokerage, exchange charges, GST on charges, stamp duty, SEBI fees, data/software
subscriptions, internet/phone (portion), depreciation on computers, advisory fees, interest on
borrowed trading capital. **STT is not deductible** (it is not allowed as a business
expense under the old Sec 40(a)(ib)) **[Fact — check the 2025 Act equivalent]**.

### 5. Advance tax and interest
```
due by 15 June  : 15% of estimated annual tax
due by 15 Sept  : 45%
due by 15 Dec   : 75%
due by 15 March : 100%
interest: ~1% per month on shortfall (old Sec 234B for non-payment, 234C for deferment)
no advance tax needed if total tax liability after TDS < ₹10,000
```
Trading profits are uneven, so recompute after each quarter.

### 6. Returns and records
- ITR-3 for business income (intraday/F&O). Capital gains only → ITR-2.
- Keep the broker's **tax P&L** and **contract notes**, plus the ledger. The AIS (Annual
  Information Statement) shows the department's view of trades; reconcile it.
- Books of accounts are required above prescribed income/turnover limits (old Sec 44AA).
- **Which ITR form** (FY 2025-26 / AY 2026-27 forms; check each year) **[Changes often]**:
  | Situation | Form |
  |---|---|
  | Salary + capital gains (delivery trades, MFs), no business income | ITR-2 |
  | Any intraday or F&O income (business) | ITR-3 |
  | Presumptive business income (Sec 44AD) with small 112A LTCG and no other capital gains | ITR-4 — but speculative (intraday) income cannot use 44AD; many advisers keep F&O on ITR-3 **[Uncertain — take CA advice]** |
  | Salary/one house/other sources only, LTCG 112A ≤ ₹1.25 lakh | ITR-1 |
- **Tax documents to reconcile**: broker **tax P&L** and **capital-gains statement**, contract
  notes, ledger; **AIS** (Annual Information Statement — every reported transaction: sales of
  shares/MF units, dividends, interest); **TIS** (Taxpayer Information Summary — AIS totals by
  category); **Form 26AS** (TDS/TCS credits, e.g. TDS on dividends). Mismatches between AIS and
  the return trigger notices — fix the AIS through its feedback option.

## Formulas / examples (INR)
**F&O trader, FY 2026-27**: 300 option trades: profitable trades total +₹6,40,000; losing trades
total −₹7,10,000 → net loss **−₹70,000**; turnover = 6,40,000 + 7,10,000 = **₹13,50,000** (well below
₹10 crore → no audit on turnover; check the 44AD-history condition). Salary ₹12 lakh. The F&O loss
**cannot** be set off against salary → carry forward ₹70,000 (file by the due date). Next year F&O
profit ₹1,50,000 → taxable F&O income = 1,50,000 − 70,000 = ₹80,000 at slab.

**Intraday + F&O mix**: intraday loss −₹40,000, F&O profit +₹90,000 → the intraday (speculative)
loss cannot reduce F&O income → taxable F&O ₹90,000; speculative loss carried forward 4 years.

**After-tax expectancy (for strategy evaluation)**:
```
net_after_tax = (gross_PnL − costs) × (1 − marginal_slab_rate)     # business income, profitable year
delivery LT  = (gain − costs) − 0.125 × max(0, LTCG_year − 125,000)
```
At a 30% slab (+cess ≈ 31.2%), a short-term trader keeps ~69% of net profit. A long-term investor
keeps ~87.5% or more. That is a structural edge for holding periods over 12 months.

## How to use it in trading/investing
- Show users an estimated tax category for each closed trade (intraday / F&O / STCG / LTCG) and
  a running turnover figure computed the ICAI way.
- Strategy comparison should use **after-cost, after-tax** returns for the user's slab.
- Remind users of advance-tax dates in the [event calendar](../19-events/event-calendar.md).

## Common mistakes
- Treating F&O profits as capital gains (wrong head, wrong rate, wrong ITR form).
- Using notional/contract value as turnover.
- Missing the due date and losing the right to carry forward losses.
- Setting off F&O losses against salary.

## Sources
- Income Tax Department — Income-tax Act 2025 (text and mapping): https://www.incometaxindia.gov.in/income-tax-act-2025
- Upstox — Income-tax Act 2025: F&O turnover, set-off and carry-forward: https://upstox.com/news/personal-finance/tax/income-tax-act-2025-f-and-o-taxation-turnover-calculation-loss-set-off-and-carry-forward-explained/article-200609/
- Income Tax Department — Income-tax Act, 2025 (in force 1 Apr 2026): https://www.incometaxindia.gov.in/en/income-tax-act-2025
- Income Tax Department — Salient features of the new Act: https://www.incometaxindia.gov.in/documents/d/guest/english-salient-features-of-new-income-tax-act-pdf
- ICAI — Guidance Note on Tax Audit (turnover for derivatives, 2022 revision): https://www.icai.org/
- Taxmann — How to calculate turnover for derivatives: https://www.taxmann.com/post/blog/tax-audit-how-to-calculate-the-turnover-in-the-case-of-derivatives/
- Income Tax Department — AIS / TIS and Form 26AS help pages: https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/annual-information-statement
- CBDT Circular 768 (1998) — FIFO for securities held in demat: https://incometaxindia.gov.in/
- Taxmann — FAQs ITR filing for F&O, AY 2026-27: https://www.taxmann.com/post/blog/itr-filing-fo-crypto-foreign-assets-ay-2026-27
- CBDT Circular 6/2016 — shares: capital gains vs business income: https://incometaxindia.gov.in/
- ClearTax — Tax filing for F&O traders: https://cleartax.in/s/tax-filing-security-traders
