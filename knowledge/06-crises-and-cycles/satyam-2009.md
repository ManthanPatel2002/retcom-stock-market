# Satyam Computer Services Fraud (2009)

## Summary
On **7 January 2009**, B. Ramalinga Raju, chairman of Satyam Computer Services (then
India's fourth-largest IT company), confessed in a letter to the board that the company's
accounts had been falsified for years — about **₹7,136 crore** of inflated items, including
**₹5,040 crore of non-existent cash and bank balances**. The stock fell about **78% in a day**
(₹179 → ~₹40) and fell further to ~₹6 intraday days later. The government superseded the board;
**Tech Mahindra** acquired Satyam in April 2009 (merged 2013). Called "India's Enron", it led
to major corporate-governance and audit reforms.

## Detailed explanation

### What happened **[Fact]**
- Fake invoices inflated revenue; fake bank statements and fixed deposits showed cash that
  did not exist; understated liabilities; overstated debtors.
- Trigger: in **Dec 2008**, Satyam announced a US$1.6 bn plan to buy **Maytas Properties
  and Maytas Infra** (Raju family companies) — shareholders revolted, the deal was withdrawn
  within a day. Raju later said it was an attempt to fill the fictitious cash hole with
  real assets.
- Promoter holding had fallen to ~8% and much of it was **pledged**; falling prices triggered
  pledge sales.
- Auditor: **PwC** affiliates — later penalised (SEBI in 2018 barred PwC network firms from
  auditing listed companies for 2 years; later set aside/modified on appeal
  **[Uncertain — check SAT outcome]**; US SEC/PCAOB fines in 2011).
- Raju and others convicted by a CBI court in 2015 (7 years); SEBI disgorgement orders.

### Market impact
- Satyam stock −78% on 7 Jan 2009; Sensex −7.3% that day (amid the global crisis).
- Wider fear about accounting quality in Indian mid-caps; IT peers fell briefly.
- Government-nominated board (Deepak Parekh, Kiran Karnik, others) ran an auction;
  Tech Mahindra won with ₹58 per share bid.

### Reforms
- **Companies Act 2013**: auditor rotation (5 years for individuals, 10 for firms), stricter
  independent-director rules, SFIO statutory powers, class-action suits.
- SEBI: disclosure of promoter pledges (2009), LODR governance norms, enhanced audit-committee roles.
- NFRA (National Financial Reporting Authority) set up in 2018 to regulate auditors.

## Formulas / examples (INR)
Accounting red-flag checks that would have flagged Satyam (code-ready):
```
implied_interest_yield = other_income_interest / avg(cash + bank_deposits)
flag if implied_interest_yield < 0.5 × prevailing_FD_rate        # "cash" earning too little
flag if receivable_days rising 3 years in a row
flag if CFO / PAT < 0.7 over 3 years while reporting high cash balances
flag if promoter_holding < 10% and pledge_pct > 50%
Beneish M-score > −1.78 → possible manipulator (8-variable model)
```
Example: reported cash ₹5,000 crore earning interest of ₹100 crore → yield 2% when FD
rates were ~8–9% → strong red flag.

**Beneish M-score (8-variable)**
```
M = −4.84 + 0.920·DSRI + 0.528·GMI + 0.404·AQI + 0.892·SGI + 0.115·DEPI − 0.172·SGAI + 4.679·TATA − 0.327·LVGI
```
(DSRI = days sales receivable index, GMI = gross margin index, AQI = asset quality index,
SGI = sales growth index, DEPI = depreciation index, SGAI = SG&A index,
TATA = total accruals to total assets, LVGI = leverage index — definitions in Beneish 1999.)

## How to use it in trading/investing
- **[Strategy]** Run forensic filters (cash yield, accruals, M-score, pledge) on every company
  before it enters a recommendation list.
- **[Opinion]** Related-party acquisitions announced suddenly are a governance warning.

## Common mistakes
- Trusting large audited cash balances without checking interest income.
- Holding a stock after shareholders/independent directors resign in protest.

## Sources
- Wikipedia — Satyam scandal: https://en.wikipedia.org/wiki/Satyam_scandal
- US SEC — Satyam to pay $10 million to settle fraud charges (2011): https://www.sec.gov/news/press/2011/2011-82.htm
- SEBI — Final order in the matter of Satyam Computer Services (2014): https://www.sebi.gov.in/enforcement/orders/
- Beneish, M. (1999), "The Detection of Earnings Manipulation", *Financial Analysts Journal* 55(5)
- Ministry of Corporate Affairs — Companies Act 2013: https://www.mca.gov.in/
- NFRA: https://nfra.gov.in/
