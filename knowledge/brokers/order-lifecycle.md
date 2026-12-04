# Order Lifecycle on a Broker Platform — App → OMS/RMS → Exchange → Contract Note → T+1 → Demat

## Summary
An order moves through **eight stages**: (1) the client builds it in the app; (2) the broker's
**OMS** validates it; (3) the **RMS** checks margin and holdings and applies regulatory blocks;
(4) it is routed to the exchange through the broker's member interface (leased line /
co-location); (5) the exchange **matches** it by price-time priority, or it waits in the book;
(6) trade confirmations flow back by **WebSocket/push**, and the **contract note** follows the
same day (legally within 24 hours); (7) the **clearing corporation** nets and settles on **T+1**
(funds and shares); (8) bought shares are credited **directly to the client's demat account**,
and sold shares are debited using **eDIS/TPIN or DDPI**. Exchange order types are defined in
[order types](../01-history-and-basics/order-types.md). This file covers **what the broker does
with each order**: products (CNC/MIS/NRML/MTF), broker-side orders (GTT, AMO, basket,
cover/bracket), and IPO applications via **UPI-ASBA** (as of Dec 2026).

## Details

### 1. End-to-end sequence
```mermaid
sequenceDiagram
  participant App as Client app
  participant OMS as Broker OMS
  participant RMS as Broker RMS
  participant EX as Exchange (NSE/BSE)
  participant CC as Clearing corp
  participant DP as Depository (CDSL/NSDL)
  App->>OMS: Place order (symbol, qty, price, type, product, validity)
  OMS->>OMS: Validate (tick size, lot, freeze qty, price band, session)
  OMS->>RMS: Pre-trade risk check
  RMS-->>App: Reject (insufficient funds, ban, ASM/GSM, limits) or pass
  RMS->>EX: Order with UCC, algo ID / API tag, order type
  EX-->>OMS: Order ack (exchange order ID) → "OPEN"
  EX-->>OMS: Trade(s) (full/partial fill) → "COMPLETE"
  OMS-->>App: Live update (WebSocket / push)
  Note over OMS,App: EOD: contract note (digitally signed, e-mail) within 24h
  EX->>CC: Trades → novation, netting per clearing member
  CC->>DP: T+1 pay-in of sold shares (debited via eDIS/DDPI, early pay-in)
  CC->>DP: T+1 pay-out → shares to buyer's demat directly
  CC-->>OMS: Funds pay-out → seller's ledger credit
```

### 2. Pre-trade checks in the RMS **[Fact for rules; implementation = typical industry practice]**
| Check | Rule |
|---|---|
| Funds / margin | CNC buy: 100% of value + charges; MIS: ≥ VaR+ELM (min 20%); F&O: SPAN+exposure or premium; MTF: client margin per MTF rules ([margin rules](../02-official-sources/margin-rules.md)) |
| Holdings for sells | Shares in demat (or T1 holdings from yesterday's buy); **eDIS/TPIN** authorisation or **DDPI**; otherwise rejected (no naked short delivery for retail) |
| Price | Within the exchange price band/circuit limits; limit price within the broker's own "price protection" range (e.g. LTP ± x%) |
| Quantity | Multiple of lot size (F&O); ≤ **freeze quantity** per order (larger orders sliced, iceberg) |
| Surveillance | ASM/GSM stage rules (100% margin, trade-for-trade), F&O ban (no fresh positions), T2T/BE series = delivery only ([circuit limits](../02-official-sources/circuit-limits-and-surveillance.md)) |
| Rate limits | API order-per-second limits (retail algo framework: above **10 orders/second per exchange segment** the algo must be exchange-registered) |
| Market order protection | Many brokers convert market orders into limit orders with a protection band. F&O market orders in illiquid strikes are blocked or capped |

### 3. Product and order behaviour
| Product / order | Broker behaviour (as of Dec 2026) |
|---|---|
| **CNC** (delivery) | Full payment; shares credited T+1. Bought shares can be sold on T+1 before credit (**BTST**, risk of short delivery if the original seller fails) |
| **MIS** (intraday) | Leverage up to the regulatory margin (~5× on liquid stocks); **auto square-off** by the broker around **15:15–15:25 IST** (broker-specific, often with a ₹50 + GST charge for auto square-off) |
| **NRML** | Carry-forward F&O with full margin |
| **MTF** | Broker funds the rest of a delivery buy for Group I shares/ETFs. Shares are **pledged** to the broker; daily interest (e.g. Groww ~14.95% p.a., as of Dec 2026); margin calls and square-off on shortfall. Only corporate brokers with net worth ≥ ₹3 crore may offer MTF; SEBI review proposed in 2026 |
| **AMO** | Stored by the broker; sent at the next pre-open (09:00) or open (09:15) |
| **GTT** | Broker-side trigger valid up to ~1 year; when LTP crosses the trigger, the broker places a **limit** order (needs funds/holdings at that time; may not fill) |
| **Cover / bracket** | Intraday entry + mandatory stop (+ target). Many brokers withdrew bracket orders after peak-margin rules |
| **Basket / multi-leg** | Sends multiple orders together. Hedge-first sequencing (buy legs first) saves margin **[typical practice]** |
| **Slicing / iceberg** | Splits orders above the freeze quantity into legal sizes |

### 4. Order states and modifications
`PENDING (broker) → OPEN (exchange) → PARTIALLY FILLED → COMPLETE` or `CANCELLED / REJECTED /
EXPIRED (DAY validity ends)`. Modifications: price/qty for open orders. **IOC** cancels any
unfilled part immediately. Exchange rejections (e.g. outside price band) come back with codes
that the app shows to the client.

### 5. Contract note and statements **[Fact]**
- A digitally signed **contract note** is emailed by end of day (legally within 24 hours of the
  trade). It shows the trade time, exchange order and trade IDs, price, brokerage, STT,
  exchange charges, SEBI fees, stamp duty and GST.
- Exchanges send trade SMS/email to clients directly. Depositories send transaction alerts and a
  monthly **CAS** (consolidated account statement).

### 6. Settlement and demat effects (equity cash)
- **T+1 rolling settlement** for all stocks. An optional **T+0** (same-day) settlement exists for a
  limited list of stocks at participating brokers (beta since Mar 2024, expanded later) **[Changes often]**.
- **Sells**: shares are blocked by **early pay-in** at the time of the sell (via eDIS/DDPI). The CC
  takes them on T+1. Proceeds are credited to the ledger on T+1.
- **Buys**: the CC pays out shares **directly to the client's demat** on T+1 (direct pay-out). If the
  client did not pay in full, the broker can keep the shares in a **client unpaid securities pledge**
  (CUSPA mechanism) and sell them after T+7 days **[Fact; check current CUSPA timeline]**.
- **Short delivery**: the buyer gets an auction or close-out credit instead of shares
  ([market infrastructure](../01-history-and-basics/market-infrastructure.md)).

### 7. IPO application through a broker app (UPI-ASBA) **[Fact, as of Dec 2026]**
```mermaid
flowchart LR
  A["Client bids in broker app: lots × price, UPI ID"] --> B[Broker uploads bid to exchange IPO platform]
  B --> C["Exchange → sponsor bank → NPCI → client's UPI app: mandate request"]
  C --> D[Client approves mandate → amount BLOCKED in bank]
  D --> E["Issue closes T day: retail 5 pm, mandate by deadline"]
  E --> F["Allotment T+1 (basis with RTA)"]
  F --> G["Funds debited for allotted shares; others unblocked T+2"]
  G --> H["Shares credited to demat T+2"]
  H --> I["Listing T+3"]
```
UPI limit for IPO bids: up to ₹5 lakh per application **[Fact]**. The broker earns nothing from the
application itself in most cases (free service), apart from customer acquisition.

## Flows / rules / examples (INR)
**Delivery buy of 10 shares at ₹2,400 (as of Dec 2026, illustrative)**: value ₹24,000 → RMS
blocks ₹24,000 + estimated charges (~₹30) → order filled at ₹2,399.50 → ledger debit ₹23,995 +
charges (STT ₹24, stamp ₹3.6, exchange ~₹0.7, SEBI fee ~₹0.02, GST ~₹0.13; brokerage ₹0 at
free-delivery brokers) → T+1: 10 shares in demat.

**MIS short (intraday)**: sell 100 shares at ₹500 with 20% margin → ₹10,000 blocked. If the client
forgets to close, the broker squares off at ~15:20 and charges an auto-square-off fee.

## Relevance for Retcom
- Recommendation records should carry the **product** (CNC/MIS/NRML/MTF), the **order type**,
  and the **validity**, and should check against the user's holdings and margin from the broker API
  before suggesting execution.
- Show RMS/exchange rejection reasons as they are. Never retry automatically in a loop (order-rate
  limits; algo rules).
- GTT-based stops are not guaranteed exits (limit orders may not fill on gaps). Show this warning.

## Sources
- Zerodha support — Products (CNC/MIS/NRML), GTT, AMO: https://support.zerodha.com/
- NSE — Members' FAQs, settlement of funds and securities: https://www.nseindia.com/static/trade/members-faqs-actual-settlement-of-funds-and-securities
- NSE — MTF FAQs: https://www.nseindia.com/static/trade/members-faqs-margin-trading-facility ; SEBI MTF review consultation (Jun 2026): https://www.sebi.gov.in/sebi_data/commondocs/jun-2026/Consultation%20Paper_p.pdf
- Groww pricing (MTF interest): https://groww.in/pricing
- SEBI — T+3 IPO listing (Business Standard, Aug 2023): https://www.business-standard.com/amp/markets/news/sebi-reduces-timeline-for-listing-shares-to-t-3-from-t-6-from-december-1-123080900726_1.html ; SEBI T+3 circular annexure: https://www.sebi.gov.in/sebi_data/meetingfiles/jul-2023/1688530983272_1.pdf
- Zerodha — NSE retail algo framework explained: https://zerodha.com/z-connect/general/a-comprehensive-overview-of-nses-circular-on-the-new-retail-algo-trading-framework
- Marketcalls — The millisecond journey of a Zerodha order: https://www.marketcalls.in/fintech/the-millisecond-journey-how-a-zerodha-order-actually-reaches-the-exchange.html
