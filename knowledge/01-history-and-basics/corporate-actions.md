# Corporate Actions

## Summary
Corporate actions change a company's share count, price or cash paid to shareholders:
**dividends, stock splits, bonus issues, rights issues, buybacks, mergers/demergers**.
Prices and historical data must be **adjusted** for them, otherwise indicators and backtests
give false signals. Eligibility depends on the **record date**; under T+1 the
**ex-date equals the record date**.

## Detailed explanation
| Action | What happens | Price effect on ex-date | Shareholder wealth |
|---|---|---|---|
| **Cash dividend** | Cash per share paid | Price drops ≈ dividend | Same (cash moves out of company), taxed |
| **Stock split** (e.g., ₹10 FV → ₹2 FV, 1:5) | More shares, lower FV | Price ÷ split ratio | Same |
| **Bonus issue** (e.g., 1:1) | Free shares from reserves | Price ÷ (1 + bonus ratio) | Same |
| **Rights issue** | Right to buy new shares at a discount | Drops toward TERP | Same if rights exercised or sold |
| **Buyback** | Company buys back shares (tender offer or open market) | Usually supportive | From **1 Apr 2026** taxed as **capital gains** for shareholders (Budget 2026-27); promoters pay a higher effective rate. 1 Oct 2024 – 31 Mar 2026 it was taxed as dividend. **[Changes often]** |
| **Demerger** | Part of business spun off; shareholders get new company's shares | Parent price drops by spun-off value | Same |
| **Merger / amalgamation** | Shares exchanged in a swap ratio | | |
| **Reverse split / consolidation** (e.g. 10 shares of ₹1 → 1 of ₹10) | Fewer shares, higher FV | Price × consolidation ratio | Same; often a sign of a low-priced, struggling stock |
| **Open offer** (SAST) | Acquirer crossing the takeover threshold must offer to buy more shares from the public | Price moves toward the offer price | Optional exit at offer price |
| **Delisting** | Promoter buys out the public; shares stop trading | Price moves toward expected exit price | Exit price set by SEBI Delisting Regulations process **[Changes often]** |
| **ESOP allotment** | New shares to employees | Small dilution | Slight dilution; check ESOP cost in P&L |

- **[Fact]** Dates: **announcement → ex-date → record date → payment date**. Under T+1,
  buy on or before the trading day before the record date to be eligible.
- **[Fact]** Dividend types: **interim** (declared by the board during the year), **final**
  (recommended by the board, approved at the AGM), **special** (one-off, often after an asset
  sale). Payout ratio = dividends / PAT. Dividends are taxed at slab rate for shareholders;
  companies deduct TDS above a threshold **[Changes often]**.
- **[Fact]** **Takeover Code (SEBI SAST 2011)**: crossing **25 %** voting rights (or acquiring
  control) triggers a mandatory **open offer** for at least **26 %** more; creeping acquisition
  above 25 % is limited to 5 % per financial year without an offer **[Changes often]**.
- **[Fact]** Events that are not "actions" but move prices and must be stored the same way:
  promoter **pledge creation / release** and stake sales (SAST disclosures), **credit rating
  upgrades / downgrades** (rating agencies must publish; companies disclose under LODR),
  **change in CEO/CFO/auditor** (auditor resignation needs reasons disclosed), and large
  orders/contracts. See [event calendar](../19-events/event-calendar.md) and
  [red flags](../03-fundamental-analysis/earnings-quality-red-flags.md).
- **[Fact]** Under SEBI LODR, listed companies must disclose corporate actions to exchanges
  and give advance notice of record dates.
- **[Fact]** Exchanges also adjust F&O contracts (strike and lot size) for splits, bonus and
  special (extraordinary) dividends.

## Formulas / examples (INR)

**Split / bonus price adjustment factor**
```
split:  factor = old_FV / new_FV                 # e.g., 10/2 = 5
bonus a:b (a new for every b held): factor = (a + b) / b      # 1:1 → 2
adjusted_hist_price = hist_price / factor
adjusted_hist_volume = hist_volume * factor
```
Example: ₹1,500 stock, 1:1 bonus → adjusted price ₹750; 100 shares become 200.

**Dividend adjustment (back-adjust history; total-return style)**
```
adj_ratio = (close_prev_day - dividend) / close_prev_day
adjusted_hist_price (for all dates before ex-date) = hist_price * adj_ratio
```

**Rights issue — Theoretical Ex-Rights Price (TERP)**
```
TERP = (N_old * P_cum + N_new * P_issue) / (N_old + N_new)
value_of_right = P_cum_or_TERP - P_issue   (per new share)
```
Example: 4 shares @ ₹200 + 1 right @ ₹150 → TERP = (4×200 + 1×150)/5 = **₹190**.

**Dividend yield**
```
dividend_yield = dividend_per_share_annual / price * 100
```

**Buyback acceptance ratio (tender offer)**
```
acceptance_ratio = shares_bought_back_in_category / shares_tendered_in_category
# small shareholders (holding ≤ ₹2 lakh on record date) have a 15% reservation
```

**Event record (data spec)** — one row per event:
```
event_id, isin, symbol, event_type (dividend_interim|dividend_final|dividend_special|split|bonus|rights|
  buyback_tender|buyback_open_market|merger|demerger|consolidation|open_offer|delisting|pledge_create|
  pledge_release|rating_up|rating_down|auditor_change|mgmt_change),
announcement_ts (UTC), ex_date, record_date, payment_date, ratio_or_amount (Decimal), currency,
source_url (exchange filing), adjustment_factor, expected_impact (text), actual_impact_1d/5d (computed later)
```
Adjustment factors and their maths are in [corporate-action adjustments](../19-events/corporate-action-adjustments.md).

## How to use it in trading/investing
- Always run indicators on **adjusted** OHLCV. Keep raw and adjusted series separately.
- **[Opinion]** Splits/bonus don't create value but often improve liquidity and retail interest.
- **[Strategy]** "Dividend stripping" (buy before ex-date, sell after) rarely works after
  tax and price drop.

## Common mistakes
- Detecting a fake 50% "crash" on a bonus ex-date in unadjusted data.
- Forgetting to adjust F&O strikes/lot sizes for corporate actions in historical data.
- Using the wrong buyback tax regime for the date: dividend-style 1 Oct 2024 – 31 Mar 2026, capital gains from 1 Apr 2026 (check the Finance Act text for promoter rates).

## Sources
- Business Standard — Budget 2026: buyback proceeds to be treated as capital gains: https://www.business-standard.com/budget/news/budget-2026-buyback-proceeds-to-be-treated-as-capital-gains-126020101050_1.html
- NSE — Corporate actions: https://www.nseindia.com/companies-listing/corporate-filings-actions
- BSE — Corporate actions: https://www.bseindia.com/corporates/corporate_act.aspx
- SEBI (LODR) Regulations, 2015: https://www.sebi.gov.in/legal/regulations/
- SEBI (Buy-back of Securities) Regulations, 2018: https://www.sebi.gov.in/legal/regulations/
- SEBI (Substantial Acquisition of Shares and Takeovers) Regulations, 2011 and SEBI (Delisting of Equity Shares) Regulations, 2021: https://www.sebi.gov.in/legal/regulations/
- NSE Clearing — Adjustment of F&O contracts for corporate actions: https://www.nseindia.com/static/products-services/equity-derivatives-corporate-actions
- Investopedia — Theoretical ex-rights price: https://www.investopedia.com/terms/t/terp.asp
