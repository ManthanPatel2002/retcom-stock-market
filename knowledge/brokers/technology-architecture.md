# Broker Technology Architecture — Apps, OMS, RMS, Exchange Connectivity, Streaming, Back Office, APIs

## Summary
A retail broker is a **low-latency, very bursty transaction system** wrapped in heavy
**regulatory record-keeping**. The core components are: client apps (mobile/web/desktop) and a
public API; an **API gateway** with authentication; the **OMS** (order management system: order
state, routing, exchange sessions); the **RMS** (real-time risk: margins, limits, square-off); the
**exchange connectivity** layer (member interfaces over leased lines and co-location); **market
data** feed handlers and **WebSocket** streaming; and the **back office** (ledger, contract notes,
settlement, DP operations, KYC, reporting, surveillance). Traffic spikes at **09:15 (open),
15:00–15:30 (close)** and on expiry days. SEBI rules on **technical glitches**, **cyber
resilience (CSCRF)**, **business continuity** and **retail algos** shape the design. Most details
of specific brokers' internals are **not public**. What follows is public where cited, and
**typical industry practice / inferred** otherwise (as of Dec 2026).

## Details

### 1. Reference architecture **[typical industry practice]**
```mermaid
flowchart TB
  subgraph Clients
    M[Mobile apps] --- W[Web app] --- D["Desktop / TradingView"] --- API[Public API clients]
  end
  Clients --> CDN["CDN / WAF / DDoS protection"]
  CDN --> GW["API gateway: auth (2FA/TOTP, OAuth for API), rate limits, static-IP check"]
  GW --> PRE["Pre-OMS filters: validation, rejections, throttling"]
  PRE --> OMS["OMS: order state machine, routing, exchange sessions"]
  OMS <--> RMS["RMS: margins, limits, MTM, auto square-off"]
  OMS --> EXG["Exchange gateways (NSE/BSE/MCX) over leased lines / co-lo"]
  FEED[Exchange market-data multicast] --> FH[Feed handlers] --> TICK["Tick cache + pub/sub"] --> WS[WebSocket servers] --> Clients
  OMS --> BUS["(Event bus: orders, trades)"]
  BUS --> BO["Back office: ledger, contract notes, billing, settlement, DP ops"]
  BUS --> NOTIF["Notifications: push, SMS, email"]
  BUS --> SURV["Surveillance & compliance reporting"]
  BO <--> CC["(Clearing corps, depositories, banks, KRAs)"]
  RMS <-- SPAN files --- CC
```

### 2. Components
| Component | What it does | Notes |
|---|---|---|
| Client apps | Order entry, watchlists, charts, portfolio, funds, KYC | Native mobile + web (SPA). Most traffic is market data, not orders |
| API gateway / auth | Login with password + **2FA (TOTP/OTP/biometric)**; sessions expire daily (exchange rule: re-login each day **[Fact for most brokers]**); API apps use OAuth-style login + **static IP** registration (retail algo framework) | Rate limits per user/app |
| **OMS** | Accepts, validates, routes, tracks orders; keeps exchange sessions; handles modifications/cancels; GTT/AMO stores | Often licensed. Industry OMS vendors include Refinitiv/LSEG's former **Omnesys NEST**, **OmneNest**, 63 moons **ODIN**, **Symphony** and others. Zerodha publicly discussed a multi-year project to replace its OMS **[public talk; vendor naming in reports differs]** |
| Pre-OMS filter | Cheap rejections before the OMS (bad price, banned scrip, insufficient funds) | Zerodha's open-source **Veto** (Go reverse proxy) does this so rejected orders never load the OMS **[public]** |
| **RMS** | Real-time margin, exposure, MTM, collateral haircuts, position limits, client-level limits, auto square-off, peak-margin tracking | Recomputes on every trade and on SPAN file updates; risk team dashboards |
| Exchange connectivity | Member interfaces (NSE NNF/CTCL-type APIs, BSE ETI), leased lines to exchange data centres, **co-location** racks for low latency | Each order must carry an **algo ID / API tag** where required (retail algo framework) |
| Market data | Feed handlers decode exchange multicast; tick store; WebSocket fan-out | Binary packets; subscriptions per instrument; Zerodha streams 5-level depth over WebSocket **[public]** |
| Back office | Client ledger, billing (brokerage, statutory charges), contract notes, settlement files, DP (CDSL/NSDL) operations, pledges, corporate actions, tax P&L reports | Batch-heavy (EOD/BOD jobs); PostgreSQL/ClickHouse at Zerodha for reports **[public blog]** |
| Data platform | Holdings, P&L, XIRR, analytics, tax statements | Zerodha described sharded PostgreSQL with "hundreds of billions of rows" **[public talk]** |
| Surveillance & compliance | Alerts (exchange-provided + own), AML (PMLA), client fund reporting, cyber logs to SOC | Regulatory deadlines |

### 3. Scale, latency and reliability practices
- **Bursts**: market open and expiry days produce order and tick spikes many times the average.
  Systems are sized for peaks, use horizontal scaling of stateless edges (gateway, WebSocket), and
  shard the stateful core by client **[typical]**. Zerodha describes isolated **"silos"** (independent
  setups serving client subsets) to limit blast radius **[public]**.
- **Latency budget (retail)**: app → broker → exchange round trip is usually tens to a few hundred
  milliseconds, dominated by the internet and mobile network. Exchange matching is microseconds.
  Co-location matters for brokers' own systems, not for retail taps **[typical]**.
- **Reliability**: active-passive or active-active data centres; DR site drills (SEBI requires BCP-DR
  for brokers); exchange-provided **alternate trading** in outages ("square off via call-and-trade",
  exchange's backup terminal) **[Fact for BCP requirement; mechanics typical]**.
- **Technical glitch framework (SEBI, revised Jan 2026)**: applies to brokers with **> 10,000
  clients**; report a glitch to exchanges and clients **within 2 hours** (was 1 hour); written
  root-cause report within **14 working days**; minor glitches exempt **[Fact]**.
- **Cyber security (CSCRF, SEBI Aug 2024 / effective 2025)**: categorised by size; requirements
  include a SOC (Security Operations Centre), VAPT, cyber audits, incident reporting to CERT-In
  (within 6 hours) and SEBI, data localisation, and least-privilege access
  ([regulation](regulation-and-compliance.md)).
- **Release discipline**: no deployments during market hours **[typical]**; feature flags; canary
  releases after close.

### 4. Public APIs (as of Dec 2026)
| Broker | API | Pricing / notes |
|---|---|---|
| Zerodha | **Kite Connect** (REST + WebSocket) | **Personal: free** (orders, GTT, portfolio; no market data). **Connect: ₹500/month** per app with live WebSocket data + historical candles (Apr 2025). Reports in late 2026 of fee waivers/credits for active users **[Changes often]** |
| Upstox | **Upstox API** (REST, WebSocket v3) | Free for users at the time of writing **[Changes often — verify]** |
| Angel One | **SmartAPI** | Free; access rules changed for the retail algo framework from 1 Apr 2026 |
| Dhan | **DhanHQ API** | Trading APIs free; data APIs may need a subscription **[Changes often]** |
| Groww | Trading API (launched 2025) | Check current terms **[Uncertain]** |
**Retail algo framework (SEBI 4 Feb 2025; NSE implementation May 2025; full enforcement 1 Apr 2026)**:
API orders need a **static IP** mapped to the API key. Above **10 orders/second per exchange segment**,
the algo must be **registered with the exchange** (algo ID). Strategies sold by **algo vendors** must
be empanelled and registered regardless of speed. The broker is responsible for its API clients **[Fact]**.

## Flows / rules / examples (INR)
**Capacity sizing (illustrative)**: 2 million active users at the open, 30% online, average 40
instruments subscribed → 24 million instrument subscriptions. Nifty F&O alone can produce tens of
thousands of ticks per second. Fan-out is the bottleneck, so conflation is needed (send latest state
every 250 ms instead of every tick) **[typical design]**.

## Relevance for Retcom
- Retcom should **integrate with broker APIs** (OAuth login, orders placed in the user's own
  account). It should not try to build OMS/RMS/exchange connectivity, which requires broker
  registration.
- Plan for the retail algo rules: a static IP on Retcom's servers if it places API orders for users,
  per-user consent, order-rate limits (well below 10/s), and possibly **algo-vendor empanelment** if
  Retcom's strategies auto-execute.
- Reuse the patterns: a WebSocket fan-out with conflation for live prices; no deployments during
  market hours; a glitch-reporting runbook.

## Sources
- Zerodha Tech — Being future-ready with common sense (Go, PostgreSQL, silos): https://zerodha.tech/blog/being-future-ready-with-common-sense/ ; A lesson in niche business DSLs at scale: https://zerodha.tech/blog/a-lesson-in-niche-business-dsls-at-scale/
- Software at Scale #37 — Building Zerodha with Kailash Nadh: https://dev.to/software-at-scale/software-at-scale-37-building-zerodha-with-kailash-nadh
- Zerodha — Infrastructure upgrades: https://zerodha.com/z-connect/business-updates/zerodhas-infrastructure-upgrades
- Zerodha — gokiteconnect (WebSocket ticker): https://github.com/zerodha/gokiteconnect ; Kite Connect pricing: https://zerodha.com/z-connect/updates/free-personal-apis-from-kite-connect
- SEBI — Technical glitch framework review (press release, Jan 2026): https://www.sebi.gov.in/media-and-notifications/press-releases/jan-2026/ease-of-compliance-initiative-review-of-framework-to-address-the-technical-glitches-in-stock-brokers-electronic-trading-systems-_99003.html
- NSE — Retail algo FAQ (Nov 2025): https://nsearchives.nseindia.com/web/sites/default/files/inline-files/FAQ_Retail_Algo_03112025_NSE.pdf ; Zerodha explainer: https://zerodha.com/z-connect/featured/explaining-the-latest-sebi-algo-trading-regulations
- Angel One — SmartAPI access changes from 1 Apr 2026: https://www.angelone.in/news/market-updates/what-s-changing-in-angel-one-s-smartapi-access-from-april-1-2026
