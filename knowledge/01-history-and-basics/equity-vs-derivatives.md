# Equity vs Derivatives (F&O)

## Summary
**Equity (cash segment)** = buying/selling actual shares; you own part of the company,
pay the full value, can hold forever, and get dividends and voting rights.
**Derivatives (F&O)** = contracts whose value comes from an underlying (index or stock).
They have **expiry**, trade in fixed **lot sizes**, need only **margin** (leverage), and give
no ownership. Futures carry symmetric profit/loss; options give asymmetric payoffs.
**[Fact]** SEBI studies show ~**91%** of individual F&O traders lost money in FY25 (net loss
about ₹1.06 lakh crore) and ~87.7% in FY26.

## Detailed explanation

| Feature | Equity (cash) | Futures | Options |
|---|---|---|---|
| Ownership | Yes (shareholder) | No | No |
| Capital needed | 100% of value (delivery) | Margin (SPAN + exposure), often 12–25% | Buyer: full premium; Seller: margin like futures |
| Holding period | Unlimited | Until expiry (monthly) | Until expiry (weekly index / monthly) |
| Quantity | Any whole number of shares | Multiples of lot size | Multiples of lot size |
| Daily settlement | None (only on trade) | Daily MTM in cash | Premium only; no MTM for buyer |
| Dividends | Received | Not received (priced into futures) | Not received |
| Max loss (long) | Amount invested | Unlimited-ish (price to zero) | Premium paid (buyer); unlimited (seller) |
| Time decay | None | None (but basis converges) | Yes (theta) — hurts buyer, helps seller |
| Settlement at expiry | — | Index: cash; Stock: physical delivery | Index: cash; Stock: physical delivery |
| Tax (individual) | Capital gains (STCG/LTCG) | Non-speculative business income | Non-speculative business income |

**[Fact]** Only selected stocks are in F&O — SEBI sets eligibility criteria based on
market cap, average daily turnover, MWPL and delivery value **[Changes often]**.

### Key derivative terms
- **Underlying**: the asset (Nifty 50, Bank Nifty, RELIANCE…).
- **Lot size / market lot**: fixed number of units per contract, set so contract value is
  within SEBI's band (₹15–20 lakh for index derivatives since Nov 2024) **[Changes often]**.
- **Contract value** = price × lot size.
- **Expiry**: last day of the contract. NSE: Tuesday (from 1 Sept 2025); BSE: Thursday.
  Monthly contracts expire on the last Tuesday (NSE). Only **one weekly index expiry**
  per exchange (NSE: Nifty 50; BSE: Sensex).
- **Open interest (OI)**: number of outstanding (not squared-off) contracts.
- **Margin**: money blocked as collateral (SPAN + exposure/ELM). See
  [margin rules](../02-official-sources/margin-rules.md).
- **Leverage** = contract value ÷ margin.

## Formulas / examples (INR)
```
contract_value = underlying_price * lot_size
leverage       = contract_value / margin_required
pnl_futures    = (exit_price - entry_price) * lot_size * lots * direction   # direction = +1 long, -1 short
```
Example: Nifty futures at 25,000, lot 65 → contract value = ₹16,25,000. If margin is
about ₹2,00,000 (≈12.3%), leverage ≈ 8.1×. A 1% move (250 pts) = ₹16,250 P&L ≈ 8.1% of
margin. **[Uncertain]** — actual margin varies daily; check NSE SPAN files / broker.

Equity comparison: buying ₹16,25,000 of Nifty ETF needs the full amount; a 1% move = 1% P&L.

## How to use it in trading/investing
- **Investors**: equity delivery for long-term compounding. Use derivatives only for
  hedging (e.g., buy Nifty puts to protect a portfolio) if understood well.
- **Traders**: futures for directional leveraged trades; options to define risk (buyer)
  or earn time decay (seller with strict risk control).
- **[Strategy]** For an AI suggestion engine, recommend equity first; any F&O suggestion
  must include lot size, margin, max loss and expiry from live exchange data.

## Common mistakes
- Treating leverage as "extra capital"; a small adverse move can wipe out the margin.
- Ignoring time decay when buying options; ignoring tail risk when selling them.
- Holding stock F&O into expiry without the cash/shares for **physical settlement**.
- Hard-coding lot sizes (they change several times a year).

## Sources
- NSE — Equity derivatives: https://www.nseindia.com/products-services/equity-derivatives
- SEBI study on F&O losses FY25 (July 2025, PDF): https://www.sebi.gov.in/sebi_data/attachdocs/jul-2025/1751900271726.pdf
- Business Standard — Net losses of traders in F&O widened in FY25: https://www.business-standard.com/markets/news/net-losses-of-traders-in-fo-widens-in-fy25-sebi-study-125070701221_1.html
- Open Magazine — SEBI F&O loss study FY26: https://openthemagazine.com/business/sebi-fo-loss-study-explained-why-9-in-10-retail-traders-lost-91685-crore-in-fy26
- NISM — Equity derivatives certification material: https://www.nism.ac.in/
- Zerodha Varsity — Futures Trading: https://zerodha.com/varsity/module/futures-trading/
