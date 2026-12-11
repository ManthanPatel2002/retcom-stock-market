# US Accounts, Margin (Reg T), Day-Trading Rules, Short Selling and T+1 Settlement

## Summary
A US brokerage customer opens either a **cash account** (pay in full; no borrowing) or a **margin
account** (borrow from the broker). **Regulation T** (Federal Reserve) sets **50% initial margin**
for stock purchases; **FINRA Rule 4210** sets **25% minimum maintenance** (brokers often use
30–40%) and a **$2,000 minimum equity** to trade on margin. The old **Pattern Day Trader (PDT)**
rule (4+ day trades in 5 business days → $25,000 minimum equity) was **replaced from 4 June 2026**
by intraday margin standards; firms may keep the old PDT treatment until **20 October 2027**
**[Changes often — see §3]**. Short selling is allowed for everyone with a margin account, subject
to **Reg SHO** (locate before selling, close out fails, Rule 201 price test after a 10% fall).
Stocks settle **T+1**.

India comparison: Indian equity delivery is cash-only unless you use broker MTF; intraday leverage
is capped by SEBI's peak-margin rules; retail cannot carry a cash-segment short overnight (only via
SLB or futures). See [margin rules (India)](../02-official-sources/margin-rules.md).

## Detailed explanation

### 1. Account types
| Account | What it allows | Notes |
|---|---|---|
| **Cash** | Buy with settled cash; sell what you own | No shorting, no margin. **Good-faith violation**: buying with unsettled sale proceeds and selling that new position before the original sale settles. **Free-riding**: buying and selling without ever paying → Reg T 90-day "cash up front" freeze |
| **Margin** | Borrow against securities; short selling; most option spreads | Needs ≥ $2,000 equity (FINRA) |
| **Portfolio margin** | Risk-based margin (scenario stress of the whole portfolio, like SPAN) | Brokers usually require ≥ $100,000–125,000 and options experience **[Changes often]** |
| Options approval levels (tiers 0–4/5) | Broker decides by experience/assets: covered calls → long options → spreads → naked writing | Indian brokers have no tiers; SEBI uses a risk disclosure + segment activation |
| Retirement (IRA, Roth IRA, 401(k)) | Tax-advantaged | **US taxpayers only** — not for Indian residents |
| Accounts for non-residents | Individual cash/margin with **Form W-8BEN** | See [investing-from-india](investing-from-india.md) |

### 2. Margin (Reg T + FINRA 4210)
- **[Fact]** Initial margin (Reg T): **50%** of purchase value for marginable stocks; **150%** of
  short-sale value (100% proceeds + 50%) for shorts.
- **[Fact]** Maintenance (FINRA): long stock **25%** of market value; short stock: price ≥ $5 → greater of **$5/share or 30%**; price < $5 → greater of
  **$2.50/share or 100%** — brokers set "house" requirements above these, often 30–50% and up to
  100% for volatile or concentrated positions **[Changes often]**.
- **[Fact]** Margin call → deposit cash/securities or the broker liquidates, **possibly without
  notice**. Brokers can raise house requirements at any time (they did for GameStop in Jan 2021).
- Interest on margin loans is charged daily at the broker's rate (benchmark + spread).
- Non-marginable: most stocks under $5 (house rules), recent IPOs (first 30 days at many brokers),
  OTC/pink sheets.

### 3. Day trading: old PDT rule and the 2026 replacement **[Changes often]**
- **Old rule (FINRA 4210(f)(8), until 3 June 2026)**: a **pattern day trader** = 4 or more day trades
  within 5 business days in a margin account (if they were > 6% of trades). Required **$25,000**
  minimum equity; day-trading buying power = 4× maintenance excess; breaking it → 90-day restriction.
- **New rule (SEC approved 14 Apr 2026; effective 4 June 2026; FINRA Regulatory Notice 26-10)**: the
  PDT designation and the $25,000 minimum are removed. Firms instead must apply **intraday margin
  standards** — margin is checked on the intraday exposure, not on a count of day trades. The
  general $2,000 margin minimum still applies, and brokers may set higher minimums. Firms may keep
  using the old PDT logic until **20 October 2027**.
- **[Uncertain]** The details above come from broker summaries of Notice 26-10; read the notice
  itself before encoding the rule, and check each broker's own policy (many kept $25,000 during the
  transition).
- **Cash accounts were never subject to PDT**: you can day-trade with settled cash; with T+1,
  sale proceeds are settled the next business day.

### 4. Short selling (Reg SHO)
| Rule | What it says |
|---|---|
| Locate (Rule 203(b)) | Before shorting, the broker must have reasonable grounds that shares can be borrowed |
| Close-out (Rule 204) | A fail-to-deliver on a short sale must be closed out by the start of trading on settlement date + 1 (T+2 with T+1 settlement) |
| Threshold list | Securities with persistent fails are published daily by exchanges |
| **Rule 201 (alternative uptick / short-sale restriction, SSR)** | If a stock falls **≥ 10% from the prior close**, short sales for the **rest of that day and the whole next day** may only be executed **above the current national best bid** |
| Borrow fees | "Hard-to-borrow" stocks can cost 10–100%+ a year; the lender can recall shares → forced buy-in |
| Disclosure | FINRA publishes **short interest** twice a month (settlement dates mid-month and month-end); daily short-sale *volume* files are also published. SEC Rule 13f-2 (Form SHO manager reports) compliance was postponed **[Uncertain — check date]** |

India comparison: retail intraday shorts must be squared off the same day; overnight short only
through SLB borrowing or futures; no SSR-type rule, but stock price bands and F&O ban lists apply.

### 5. Settlement (T+1)
- **[Fact]** T+1 since 28 May 2024 for stocks, ETFs, corporate/municipal bonds, UITs.
  US Treasuries settle T+1 (often T+0); options settle T+1; futures are marked to market daily.
- **[Fact]** With T+1, the **ex-dividend date = record date** (buy before the ex-date to get the
  dividend).
- Corporate-action timing, dividend dates and buyback mechanics: see
  [filings-and-fundamentals](filings-and-fundamentals.md).

## Formulas / examples (USD)
```
equity            = market_value_long − margin_loan                       # long-only account
margin_ratio      = equity / market_value_long
initial_purchase_power (Reg T) = cash_equity / 0.50                       # 2× for marginable stock
margin_call_price = margin_loan / (shares × (1 − maintenance_ratio))      # long position
short_margin_call_price = (short_proceeds + initial_margin_deposit) / (shares × (1 + short_maintenance))
SSR_trigger       = last_price ≤ prior_close × 0.90
```
Worked example (long on margin): $20,000 cash; buy 400 shares at $100 = $40,000 using a
$20,000 loan (Reg T 50%). House maintenance 30%.
- Margin call price = 20,000 / (400 × 0.70) = **$71.43**. A 28.6% fall triggers the call (with 25%
  FINRA minimum it would be $66.67).
- At $71.43: market value $28,571, equity $8,571 = 30%.

Worked example (short): short 100 shares at $50 → proceeds $5,000 + deposit $2,500 (Reg T 150%
total = $7,500). Short maintenance 30% → call when 7,500 / (100 × 1.30) = **$57.69** (+15.4%).

Worked example (SSR): prior close $40.00; trigger at $36.00 or lower. Triggered at 11:05 ET on Tuesday →
short sales must be above the national best bid for the rest of Tuesday and all of Wednesday.

## How to use it in trading/investing
- **[Strategy]** The advisor must know the user's **account type** before suggesting a US day trade:
  cash account → only settled cash; margin account → check broker policy on intraday margin
  (old PDT may still apply until Oct 2027).
- **[Strategy]** Flag **SSR** names: a stock with SSR active has less short pressure the next day;
  some traders treat it as a bounce context, but our engine must test this before using it.
- **[Strategy]** For short ideas, check borrow availability and fee; avoid hard-to-borrow names
  with high short interest (squeeze risk; see GameStop in [history-and-crashes](history-and-crashes.md)).
- Indian residents investing via LRS normally use **cash accounts**; borrowing abroad for margin
  trading under LRS has restrictions — see [investing-from-india](investing-from-india.md).

## Limitations and common mistakes
- Assuming the broker must give time to meet a margin call (it does not).
- Assuming the $25,000 PDT rule still applies everywhere — or that it disappeared everywhere on
  4 June 2026 (transition to Oct 2027).
- Forgetting good-faith violations in cash accounts.
- Ignoring borrow recall and fee changes on shorts.
- Treating Reg T 50% as the only limit: house requirements are often higher and change in volatile markets.

## Sources
- FINRA — Margin rule 4210 overview: https://www.finra.org/rules-guidance/rulebooks/finra-rules/4210
- FINRA — Pattern day trading (investor insight): https://www.finra.org/investors/investing/investment-products/stocks/day-trading
- E*TRADE — Pattern day trading rule change (2026 summary of Notice 26-10): https://us.etrade.com/knowledge/library/margin/pattern-day-trading-rule-change
- tastytrade — Pattern day trading (2026 update): https://tastytrade.com/learn/markets/industry/pattern-day-trading/
- Federal Reserve — Regulation T (12 CFR 220): https://www.ecfr.gov/current/title-12/chapter-II/subchapter-A/part-220
- SEC — Key points about Regulation SHO: https://www.sec.gov/investor/pubs/regsho.htm
- SEC — Rule 201 (alternative uptick rule) FAQ: https://www.sec.gov/divisions/marketreg/mrfaqregsho1204.htm
- FINRA — Short interest reporting: https://www.finra.org/finra-data/browse-catalog/equity-short-interest
- SEC Investor.gov — Margin accounts: https://www.investor.gov/introduction-investing/investing-basics/how-stock-markets-work/margin-accounts
- SEC Investor.gov — Cash account trading and freeriding: https://www.investor.gov/introduction-investing/investing-basics/glossary/freeriding
- SEC — T+1 settlement: https://www.sec.gov/newsroom/press-releases/2023-29
