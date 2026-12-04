# Call Auctions — Pre-open, Closing Auction Session (CAS), Special Pre-open, and the Official Close

## Summary
Indian exchanges use **call auctions** (all orders collected, then matched at one price) at
three points: the **pre-open session** every morning (09:00–09:15), the **special pre-open** for
IPOs and re-listed or relaxed-band stocks (09:00–10:00), and, since **3 Aug 2026**, a **Closing
Auction Session (CAS)** for F&O-eligible stocks. The CAS replaced the 30-minute VWAP close for
those stocks. Its timings were revised from **7 Dec 2026** (CAS 15:30–15:40, matching 15:40–15:45,
stock derivatives until 15:45). The auction price becomes the **official closing price**, which
drives indicators, index values, F&O settlement and MTM. Session table:
[trading hours](../02-official-sources/trading-hours-and-sessions.md). **[Changes often]**
Some CAS details come from secondary sources; confirm on NSE's CAS page.

## Detailed explanation

### 1. Equilibrium-price algorithm (pre-open and CAS) **[Fact — standard NSE call auction]**
```
for each candidate price p (every limit price in the book):
    demand(p) = Σ buy qty with limit ≥ p   (+ all market buy orders)
    supply(p) = Σ sell qty with limit ≤ p  (+ all market sell orders)
    tradable(p) = min(demand(p), supply(p))
equilibrium = p with MAX tradable quantity
tie-break 1: minimum unmatched quantity |demand − supply|
tie-break 2: price closest to the reference/previous close
matching: price-time priority; market orders first; unmatched pre-open orders move to the normal market
          (unmatched market orders → limit at equilibrium price)
```

### 2. Pre-open session (cash; 09:00–09:15) **[Fact]**
| Phase | Time | Detail |
|---|---|---|
| Order entry / modify / cancel | 09:00–09:08 (random close in last minute) | Limit and market orders; indicative price disseminated live |
| Matching | ~09:08–09:12 | At equilibrium price |
| Buffer | until 09:15 | Transition to continuous trading |
Applies to all stocks in the cash market. F&O pre-open for futures was added under SEBI's May
2025 circular (current-month futures; check go-live).
**Use**: the indicative equilibrium price and imbalance (buy qty − sell qty) at 09:07 are early
gap signals. **[Opinion]** Large pre-open imbalances often fade in the first 15 minutes in
liquid stocks.

### 3. Special pre-open (IPO listing day, re-listed, suspended stocks resuming)
09:00–10:00 call auction (order entry 09:00–09:45, then matching and buffer). Normal trading
starts at 10:00. The discovered price sets the base for the day's price band. IPO listing-day
price = equilibrium price, so listing gains are measured from it.

### 4. Closing Auction Session (CAS) **[Fact unless marked]**
| Item | Detail |
|---|---|
| Legal basis | SEBI circular 16 Jan 2026; NSE operational guidelines/SOP Mar 2026 |
| Scope | **F&O-eligible stocks** in the cash market (other stocks keep the VWAP close) |
| Go-live | 3 Aug 2026 (schedule 15:15–15:35; order entry 15:20–15:30; derivatives until 15:40) |
| Revised from 7 Dec 2026 | Reference price 15:30–15:31; market + limit entry 15:31–15:36; limit-only 15:36–15:40 (random close near the end); matching/confirmation 15:40–15:45; stock derivatives trade until 15:45; expiring index contracts stop at 15:30 |
| Reference price | VWAP of a pre-close window (15:00–15:15 under the August schedule) **[Uncertain — window under the Dec 2026 schedule; check NSE]** |
| Price band | ±3% around the reference price (within the stock's daily band) |
| Close fallback (if no equilibrium) | 1) CAS equilibrium price → 2) reference price (if traded intraday) → 3) previous close/settlement **[Uncertain — secondary sources differ]** |
| Market-wide halt before CAS | Session abandoned; close reverts to 30-minute VWAP **[Uncertain]** |
| Post-close session | Trades at the closing price only (15:50–16:00 per Oct 2026 revision) **[Uncertain]** |

**Why it matters for strategies**
- Index-fund, ETF and F&O-hedging flows concentrate in the auction, and closes can move
  sharply in the last minutes (press reports of large CAS swings in Aug 2026).
- Stocks with derivatives now trade until 15:45, **after** the cash auction ends, so hedges can
  be adjusted on the known closing price.
- **Series break**: closes before 3 Aug 2026 are VWAP-based, closes after are auction-based. For
  F&O stocks, close-to-close volatility and gap statistics may change. Flag the date in the
  data and test strategies separately on each side.

### 5. Official prices used by other processes
| Price | Use |
|---|---|
| Closing price (cash) | Index close, indicators, next-day price band base, MTF/pledge valuation |
| Daily settlement price (DSP) of futures | F&O MTM; for futures = VWAP of the last 30 minutes of the futures contract **[Uncertain whether changed with CAS — check]** |
| Final settlement price (FSP) | Expiry settlement. From the 7 Dec 2026 revision, expiring equity derivatives settle on the **VWAP of the last 30 minutes of continuous cash trading (15:00–15:30)**, not on the CAS close **[Changes often — press reports Oct 2026; confirm in NSE circular]** |
| Previous close (adjusted) | Corporate-action ex-date base price |

## Formulas / examples (INR)
**Equilibrium example** — buy orders: 500 @ ₹101, 300 @ ₹100, 400 @ ₹99, market 200; sell
orders: 300 @ ₹98, 400 @ ₹100, 600 @ ₹101, market 100.

| p | demand(p) | supply(p) | tradable |
|---|---|---|---|
| 98 | 1,400 | 400 | 400 |
| 99 | 1,400 | 400 | 400 |
| 100 | 1,000 | 800 | **800** |
| 101 | 700 | 1,400 | 700 |
→ **equilibrium ₹100, 800 shares**; unmatched demand 200 (moves into the normal market).

## How to use it in trading/investing
- Intraday systems: do not place market orders before 09:15. Use the pre-open indicative price
  as the gap estimate for the open.
- Closing-price strategies (EOD signals executed at the close) must now model the CAS: submit
  orders inside the auction window, or accept next-day-open execution.
- Data pipeline: store which close method produced each closing price (`close_method` field =
  `VWAP30` / `CAS` / `fallback`).

## Common mistakes
- Assuming the last traded price at 15:29:59 is the close.
- Backtesting EOD strategies across 3 Aug 2026 without accounting for the new closing mechanism.
- Ignoring that unmatched pre-open market orders become limit orders at the equilibrium price.

## Sources
- SEBI circular — Introduction of CAS (16 Jan 2026): https://www.sebi.gov.in/sebi_data/attachdocs/jan-2026/1768576287344.pdf
- NSE — Closing Auction Session page: https://www.nseindia.com/static/products-services/closing-auction-session
- NSE circular CMTR73362 (CAS operational guidelines): https://nsearchives.nseindia.com/content/circulars/CMTR73362.pdf
- BW Businessworld — NSE revises CAS and F&O hours from 7 Dec 2026: https://www.businessworld.in/article/nse-revises-closing-auction-extends-f-o-trading-hours-from-7-december-632608
- Zerodha support — Closing auction session FAQ: https://support.zerodha.com/category/trading-and-markets/trading-faqs/general/articles/closing-auction-session
- Business Today — CAS triggering sharp swings (5 Aug 2026): https://www.businesstoday.in/markets/stocks/story/explained-why-closing-auction-session-is-triggering-sharp-market-swings-547396-2026-08-05
- NSE — Pre-open call auction FAQ (equilibrium price): https://www.nseindia.com/
