# Order Types and Product Types

## Summary
Exchanges match orders by **price-time priority** in a continuous order book. Basic order
types are **market, limit, stop-loss limit (SL) and stop-loss market (SL-M)**, with validity
**DAY** or **IOC**. Brokers add **products** (CNC delivery, MIS intraday, NRML carry-forward,
MTF) and convenience orders (AMO, GTT, bracket/cover, iceberg) that are managed by the
broker's system, not the exchange.

## Detailed explanation

### Exchange order types
| Order | Behaviour | Risk |
|---|---|---|
| **Market** | Executes immediately at best available prices | Slippage in illiquid stocks; brokers apply "market protection" (converted to a limit band) |
| **Limit** | Executes only at the limit price or better | May not fill |
| **Stop-loss limit (SL)** | Dormant until **trigger price** is hit, then becomes a limit order at the limit price | May not fill in a gap |
| **Stop-loss market (SL-M)** | Becomes a market order once triggered | Slippage; many brokers block SL-M for options **[Changes often]** |
| **Disclosed quantity** | Shows only part of the order in the book (NSE: min 10% of order qty) | |

- Validity: **DAY** (until end of session) or **IOC** (Immediate-or-Cancel: unfilled part is
  cancelled at once).
- **[Fact]** Buy SL rule: trigger ≤ limit price; Sell SL rule: trigger ≥ limit price.
  A buy SL trigger must be above LTP and a sell SL trigger below LTP at placement.
- **[Fact]** **Freeze quantity**: max quantity per single order in F&O (exchange-set);
  larger orders must be split ("iceberg"/slicing) **[Changes often]**.
- **[Fact]** **Price band / Limit Price Protection (LPP)**: orders far from the market are
  rejected (operating range for F&O; circuit bands for stocks).

### Broker products / special orders
| Product / order | Meaning |
|---|---|
| **CNC** (Cash and Carry) | Delivery equity; full payment |
| **MIS / Intraday** | Leverage per peak-margin rules; auto square-off before close (~3:15–3:25 pm, broker-set) |
| **NRML** | Carry-forward F&O position with full SPAN + exposure margin |
| **MTF** (Margin Trading Facility) | Broker funds part of delivery buy against pledged shares; interest charged |
| **AMO** (After Market Order) | Placed outside hours, sent to exchange at next session open/pre-open |
| **GTT** (Good-Till-Triggered) | Broker stores a trigger (often for up to 1 year) and places a limit order when hit |
| **Bracket order (BO)** | Entry + target + stop loss together (many brokers discontinued it) |
| **Cover order (CO)** | Entry + compulsory stop loss, intraday |
| **Iceberg** | Large order split into legs automatically |
| **Basket order** | Multiple orders submitted together (options strategies) |

### Short selling and SLBM
- **[Fact]** Short selling = selling a stock you do not own at the time of sale. SEBI's
  framework (circular of 5 Jan 2024) allows **all investor classes** to short sell, but
  **naked short selling is banned**: the seller must be able to deliver on settlement day.
- **[Fact]** In practice a retail **intraday** short in the cash segment (MIS) must be bought
  back the same day. If it is not, the seller fails to deliver → the exchange runs an
  **auction** and charges the auction price plus a penalty (see
  [auctions](../18-market-microstructure/auctions-sessions-closing-price.md)). Overnight
  shorts need borrowed shares (SLBM) or are taken through **stock futures / options** instead.
- **[Fact]** Disclosure: **institutional** investors must declare a trade as a short sale
  **upfront** when placing the order; **retail** investors may disclose by the **end of that
  trading day**. Institutions may not day-trade (square off intraday). Brokers report
  scrip-wise short positions to the exchange, which publishes them **[Changes often]**.
- **[Fact]** Short selling is permitted in stocks in the **F&O segment** (SEBI may revise
  the eligible list) **[Changes often]**.
- **[Fact]** **SLBM** (Securities Lending and Borrowing Mechanism) is an exchange-run market
  where holders **lend** shares for a fee and short sellers **borrow** them for a fixed tenure
  (up to 12 months). The clearing corporation guarantees return, so lenders do not face the
  borrower directly. Lenders earn a **lending fee** (an extra return on long-term holdings);
  corporate benefits during the loan are passed back per clearing-corporation rules.

```
slbm_fee_income = shares_lent * lending_fee_per_share        # fee quoted in ₹ per share for the tenure
annualised_yield = (lending_fee_per_share / price) * (365 / tenure_days)
# edge cases: tenure_days > 0; price > 0; recall/early-return rules vary by contract
```
Example: lend 1,000 shares at ₹4/share fee for 30 days, price ₹800 →
income ₹4,000, annualised ≈ (4/800)×(365/30) = 6.1 %.

### Order matching
- **[Fact]** Continuous session: best price first; at the same price, earliest order first.
- **[Fact]** **Pre-open call auction** (9:00–9:08 order entry, then matching): one
  **equilibrium price** is chosen where the maximum quantity can be traded.

## Formulas / examples (INR)

**Pre-open equilibrium price (call auction) — algorithm**
```
for each candidate price p in all limit prices entered:
    demand(p) = Σ qty of buy orders with limit >= p  (+ market buys)
    supply(p) = Σ qty of sell orders with limit <= p (+ market sells)
    tradable(p) = min(demand(p), supply(p))
choose p* with max tradable(p)
tie-break 1: minimum unmatched quantity |demand - supply|
tie-break 2: price closest to previous close (base price)
if nothing matches: first trade price in continuous session becomes open price
```

**Slippage**
```
slippage_per_share = |fill_price - expected_price|
slippage_cost = slippage_per_share * qty
```
Example: market buy of 1,000 shares expected at ₹250.00, average fill ₹250.40 →
slippage ₹400.

**Valid stop-loss order checks (code-ready)**
```
BUY  SL : trigger > LTP  and  limit >= trigger
SELL SL : trigger < LTP  and  limit <= trigger
```
Example: long at ₹500, stop at ₹480 → SELL SL trigger ₹480, limit ₹478 (2-rupee buffer).

## How to use it in trading/investing
- **[Strategy]** Use limit orders for illiquid/small-cap stocks; market orders only in
  highly liquid large caps and even then with protection.
- **[Strategy]** Always place the stop-loss order on the exchange (or GTT) right after entry;
  mental stops fail under stress.
- **[Strategy]** For SL limit, leave a buffer between trigger and limit (e.g., 0.3–1% or a
  few ticks) so the order fills in fast moves.
- Tick size: price must be a multiple of the tick size (₹0.05 for most stocks; NSE moved to
  price-linked tick sizes in 2025 for some price bands **[Changes often]**).

## Common mistakes
- SL order with limit = trigger in a fast market → not filled, loss grows.
- Placing market orders in pre-open or illiquid stocks → bad fills.
- Assuming GTT/bracket orders are guaranteed — they are broker-side and can fail.
- Forgetting MIS auto square-off timing.
- Carrying a cash-segment short overnight → short delivery → auction at an unknown price.

## Sources (short selling / SLBM)
- SEBI circular — Framework for short selling (5 Jan 2024, SEBI/HO/MRD/MRD-PoD-3/P/CIR/2024/1), summarised: https://taxguru.in/sebi/sebi-circular-short-selling-framework-indian-securities-market.html
- Report on the circular (retail end-of-day disclosure, institutions upfront): https://www.business-standard.com/markets/news/institutional-investors-need-to-disclose-about-short-sale-of-shares-sebi-124010501110_1.html
- NSE Clearing — SLBM: https://www.nseindia.com/products-services/slbm-introduction

## Sources
- NSE — Trading system / order types (NEAT): https://www.nseindia.com/static/trade/equity-market-order-types
- NSE — Pre-open market FAQs: https://www.nseindia.com/static/products-services/equities-pre-open-market
- BSE — Equity FAQs (order types, sessions): https://www.bseindia.com/markets/equity/FAQS.aspx
- Zerodha support — Order types: https://zerodha.com/varsity/module/introduction-to-stock-markets/
- SEBI — Investor education (investor charter for stock brokers): https://www.sebi.gov.in/
