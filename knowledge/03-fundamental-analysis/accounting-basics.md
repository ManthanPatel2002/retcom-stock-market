# Accounting Basics for Investors (Ind AS)

## Summary
Financial statements are built on a few principles: the **accounting equation**
(`Assets = Liabilities + Equity`), **double entry** (every transaction changes two
accounts), **accrual accounting** (revenue when earned, expenses when incurred, not when
cash moves) and **matching** (expenses booked in the same period as the revenue they
produce). Indian listed companies follow **Ind AS** (converged with IFRS) and report under
Schedule III of the Companies Act, 2013. Most earnings manipulation lives in the judgement
areas: **revenue recognition, capitalisation vs expensing, depreciation, inventory,
provisions, impairment, deferred tax and related parties**. Understanding them is a
prerequisite for [financial statements](financial-statements.md),
[ratios](key-ratios.md) and [earnings quality](earnings-quality-red-flags.md).

## Detailed explanation

### 1. Core principles **[Fact]**
| Principle | Meaning | Investor check |
|---|---|---|
| Accounting equation | A = L + E at every date | Balance sheet always balances; a "plug" item (e.g. huge "other assets") deserves a look |
| Double entry | Debit one account, credit another | Every P&L profit must show up as an asset increase or liability decrease somewhere |
| Accrual | Revenue/expense when earned/incurred | Profit ≠ cash; compare with CFO |
| Matching | Costs matched with related revenue | Capitalising costs pushes expense to the future |
| Going concern | Business assumed to continue | Auditor's "material uncertainty related to going concern" = serious red flag |
| Conservatism/prudence | Do not overstate assets/income | Weakened by aggressive estimates |
| Consistency | Same policies each year | Policy changes (depreciation life, revenue timing) = check impact |
| Materiality | Only significant items need separate disclosure | Many small "one-offs" every year are not one-off |

### 2. Debits and credits (enough to read notes)
- Asset ↑ = debit; liability/equity ↑ = credit; expense = debit; income = credit.
- Example: credit sale of ₹100 → debit trade receivables 100, credit revenue 100. Profit rises
  today; cash comes later (or never → bad-debt provision).

### 3. Key Ind AS standards for analysts
| Standard | Topic | What to watch |
|---|---|---|
| **Ind AS 115** | Revenue from contracts (5-step model: contract → performance obligations → price → allocate → recognise) | Percentage-of-completion (infra, EPC, real estate per project), bill-and-hold, channel stuffing; "contract assets" (unbilled revenue) rising faster than revenue |
| **Ind AS 116** | Leases: lessee books right-of-use asset + lease liability (since FY20) | EBITDA rises (rent → depreciation + interest); compare pre/post FY20 carefully; retail, airlines, QSR |
| **Ind AS 16 / 38** | PPE / intangibles; capitalisation, useful life | Capitalised R&D or interest (CWIP) inflates profit; check depreciation life vs peers |
| **Ind AS 36** | Impairment of assets / goodwill | Delayed impairment overstates assets; big write-offs follow later |
| **Ind AS 2** | Inventories (lower of cost or NRV; FIFO/weighted average — LIFO not allowed) | Inventory days rising + margins rising = check |
| **Ind AS 12** | Income taxes, deferred tax | Large deferred tax asset from losses depends on future profits |
| **Ind AS 37** | Provisions, contingent liabilities | Big contingent liabilities (tax disputes, guarantees) vs net worth |
| **Ind AS 109** | Financial instruments; expected-credit-loss (ECL) | For banks/NBFCs: stage 1/2/3 assets; provisioning cover |
| **Ind AS 110 / 28** | Consolidation / associates & JVs | Profit from associates without cash; standalone vs consolidated gaps |
| **Ind AS 24** | Related-party disclosures | Sales/purchases/loans to promoter entities |
| **Ind AS 33** | EPS (basic, diluted) | Dilution from ESOPs, convertibles, warrants |
| **Ind AS 108** | Operating segments | Which segment makes the money; unallocated costs |
**[Fact]** Banks follow RBI's own formats; Ind AS for banks has been deferred repeatedly, while
NBFCs above thresholds use Ind AS **[Changes often — check RBI notifications]**.

### 4. Depreciation methods
```
straight_line_per_year = (cost − residual_value) / useful_life_years
WDV (written-down value) rate r: dep_t = r × opening_book_value_t
units_of_production    = (cost − residual) × units_this_year / total_expected_units
```
Schedule II of the Companies Act gives indicative useful lives; companies may justify others.
Example: machine ₹10 crore, residual 5%, life 10 years → SLM depreciation ₹0.95 crore/year.
Extending the life to 15 years cuts depreciation to ₹0.633 crore and raises EBIT by ₹0.317
crore, with no change in cash.

### 5. Inventory valuation (Ind AS 2)
FIFO or weighted-average cost. In rising input prices, FIFO shows lower COGS and higher profit
(inventory gains). Commodity users (metals, oil refiners, edible oil) report **inventory
gains/losses**. Strip them out to see the core margin.

### 6. Other judgement areas
- **Capitalised borrowing cost** (Ind AS 23): interest during construction goes into CWIP, not P&L.
- **Exceptional items**: should be rare; recurring "exceptional" losses are operating costs.
- **Other comprehensive income (OCI)**: fair-value changes, actuarial gains, FX translation.
  They bypass the P&L but change equity.
- **Goodwill**: not amortised under Ind AS; tested for impairment yearly.
- **Treasury/ESOP costs**: ESOP expense is real dilution even if non-cash.

### 7. EPS and share counts
```
basic_EPS   = (PAT attributable to equity holders − preference dividend) / weighted_avg_shares
diluted_EPS = (same + interest saved on convertibles × (1 − t)) / (weighted_avg_shares + dilutive potential shares)
after bonus/split: restate all prior-period EPS (retrospective) — use adjusted EPS series
```

## Formulas / examples (INR)
**Capitalise vs expense**: a company spends ₹50 crore on software development. If expensed:
PAT falls by ₹37.5 crore (25% tax). If capitalised and amortised over 5 years: this year's
expense is ₹10 crore, so PAT is only ₹7.5 crore lower. Reported profit is ₹30 crore higher
today with **identical cash flow**. Check intangible additions vs revenue each year.

## How to use it in trading/investing
- Read the **accounting policies** and **significant estimates** notes once per company, and
  re-read when the auditor or a policy changes.
- Normalise earnings: remove exceptional items, inventory gains, OCI-type swings, one-off
  tax credits. Use **adjusted PAT** for valuation and **reported** numbers for the red-flag scan.

## Common mistakes
- Comparing EBITDA across the Ind AS 116 change (FY20) without adjusting for leases.
- Treating profit from associates or fair-value gains as cash earnings.
- Ignoring the gap between standalone and consolidated results (losses parked in subsidiaries).

## Sources
- Ministry of Corporate Affairs — Indian Accounting Standards (Ind AS): https://www.mca.gov.in/content/mca/global/en/acts-rules/ebooks/accounting-standards.html
- ICAI — Ind AS resources: https://www.icai.org/
- Companies Act 2013 — Schedule II (useful lives) and Schedule III (format): https://www.mca.gov.in/
- IFRS Foundation — IFRS 15, IFRS 16 (equivalents of Ind AS 115/116): https://www.ifrs.org/
- RBI — Ind AS implementation for NBFCs/banks (notifications): https://www.rbi.org.in/
