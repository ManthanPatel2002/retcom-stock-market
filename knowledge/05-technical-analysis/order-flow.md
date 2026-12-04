# Order Flow, Market Depth and Open Interest

## Summary
**Order flow** analysis studies the actual buying and selling activity behind price:
the **order book** (bids/asks, market depth), **trades** (who hit the bid or lifted the
offer — aggressor side), **delta** (aggressive buy volume − aggressive sell volume),
**footprint charts**, **volume profile**, and in derivatives **open interest (OI)** and
**option chain** data. It needs tick/level-2 data. In India, brokers' APIs typically give
**5-level depth** (top 5 bids/asks); NSE offers deeper (20-level) and tick-by-tick feeds
via paid products. **[Opinion]** Depth can be spoofed and HFTs dominate the top of book;
order-flow signals are short-lived.

## Detailed explanation

### Order book basics
- **Bid** = buy limit orders; **ask/offer** = sell limit orders. **Spread** = best ask − best bid.
- **Market depth** = quantity at each price level. Order book imbalance hints at short-term pressure.
- **Aggressor**: a market (or marketable limit) order that crosses the spread; buyer-initiated
  if trade price ≥ best ask, seller-initiated if ≤ best bid.
- **Iceberg orders**: only part visible (disclosed quantity).
- **[Fact]** Spoofing (placing orders with intent to cancel) is illegal under SEBI PFUTP.

### Formulas (code-ready)
```
spread = best_ask − best_bid ; spread_bps = spread / mid × 10,000 ; mid = (best_ask + best_bid)/2
book_imbalance (levels 1..N) = (Σ bid_qty − Σ ask_qty) / (Σ bid_qty + Σ ask_qty)     # −1..+1
microprice = (best_bid × ask_qty_1 + best_ask × bid_qty_1) / (bid_qty_1 + ask_qty_1)

trade classification (tick rule / Lee–Ready):
   if price > mid → buy ; if price < mid → sell ; if == mid → tick rule (compare with previous trade price)
delta_bar = Σ buy_volume − Σ sell_volume   (per bar)
CVD (cumulative volume delta)_t = Σ delta_bar up to t (reset per session)
absorption: large opposing volume at a level without price moving through it
```
Example: bid qty total (5 levels) 40,000, ask 25,000 → imbalance = 15,000/65,000 = **+0.23**
(buy pressure). Bar with 80k buy-initiated and 50k sell-initiated → delta **+30k**.

**Footprint chart**: for each price inside a bar, show sell volume × buy volume (bid × ask).
**Diagonal imbalance**: buy volume at price p vs sell volume at price p − tick, ratio ≥ 3:1
**[Opinion — common default]**.

**Divergences** **[Strategy]**: price makes a new high but CVD makes a lower high → weakening
buying; absorption at a high with negative delta → possible reversal.

### Derivatives flow (India-specific, end-of-day and intraday)
```
OI change per strike: ΔOI_k = OI_k,t − OI_k,t−1
PCR_OI = Σ put_OI / Σ call_OI
max call OI strike → often treated as resistance; max put OI strike → support [Opinion]
futures long/short build-up table: see ../01-history-and-basics/futures.md
participant-wise OI (NSE daily): FII / DII / Pro / Client net long-short index futures
FII_index_fut_long_ratio = FII_long / (FII_long + FII_short)
```
Example: FII index futures long 1,20,000 contracts, short 2,80,000 → long ratio **30%**
(bearish positioning; very low ratios have sometimes preceded short-covering rallies
**[Opinion]**).

**Other India flow data**: FII/DII daily cash flows (NSE provisional), bulk/block deals,
delivery %, SLB data, MWPL usage.

## How to use it in trading/investing
- **[Strategy]** Intraday: trade breakouts only when CVD confirms (rising with price) and
  book imbalance supports; fade breakouts with absorption and opposite delta.
- **[Strategy]** Positional: use FII positioning, PCR and OI build-up as sentiment features,
  not as standalone signals.
- Data needs: tick-by-tick trades + quotes with exchange timestamps; synchronised clocks.

## Common mistakes
- Trusting displayed depth (orders can be pulled instantly).
- Using 1-minute OHLCV to estimate delta (very rough; true delta needs tick data).
- Reading OI without price context (each contract has a buyer and a seller).

## Sources
- NSE — Participant-wise open interest reports: https://www.nseindia.com/all-reports-derivatives
- NSE — Tick-by-tick data products (NSE Data & Analytics): https://www.nseindia.com/market-data/real-time-data-subscription
- Lee, C. & Ready, M. (1991), "Inferring Trade Direction from Intraday Data", *Journal of Finance* 46(2)
- Harris, L. *Trading and Exchanges: Market Microstructure for Practitioners* (2003)
- Investopedia — Order flow / order book: https://www.investopedia.com/terms/o/order-book.asp
- SEBI (PFUTP) Regulations 2003 — prohibition of manipulative practices: https://www.sebi.gov.in/legal/regulations/
- Cont, R., Kukanov, A., Stoikov, S. (2014), "The Price Impact of Order Book Events", *Journal of Financial Econometrics* 12(1)
