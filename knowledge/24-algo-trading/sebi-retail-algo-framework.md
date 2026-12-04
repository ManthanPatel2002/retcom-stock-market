# SEBI Retail Algo-Trading Framework — What a Retail Algo or an Algo Platform Must Follow

## Summary
**Algorithmic trading** = orders generated and placed automatically by a program. Institutions have
used it for years under exchange rules. For **retail** users, SEBI's circular **"Safer participation
of retail investors in algorithmic trading" (4 Feb 2025)** set a framework that became **fully
applicable from 1 Apr 2026** after two extensions (first 1 Aug 2025, then 1 Oct 2025, then a phased
path to 1 Apr 2026). The core ideas: the **broker is responsible** for every algo order; **algo
providers** act as the broker's agents and must be **empanelled with the exchange**; every algo order
carries an **exchange-issued identifier**; high-frequency retail strategies above an **orders-per-second
threshold** need registration; API access is tied to the client (**static IP whitelisting, daily
2FA**); **black-box** strategies (logic not disclosed) need the provider to be a **SEBI Research Analyst**.
For Retcom this matters twice: (1) if the app ever places orders automatically, and (2) even
"suggestions" sold as strategies can fall under RA rules ([compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md)).
**[Changes often]** — read the current SEBI circulars and NSE/BSE implementation standards before building anything.

## Detailed explanation

### 1. Roles
| Party | Role under the framework | Source quality |
|---|---|---|
| Stock broker | Principal; responsible for all algo orders from its clients and its empanelled providers; gets exchange approval for algos; hosts or controls the API access | [Fact — circular, broker explainers] |
| Algo provider (fintech / platform) | Agent of the broker; must be empanelled with the exchange (similar to Authorised Persons); cannot offer algos without it | [Fact — broker explainers] |
| Exchange | Approves/registers algos, issues algo identifiers, sets the order-rate threshold, can stop an algo | [Fact] |
| Retail user (self-built algo) | May automate via the broker API for own use (and family, per broker explainers) below the threshold; above it must register the strategy through the broker | [Fact — broker explainers; check exchange standards] |

### 2. Key rules
- **Order tagging**: orders from registered algos carry a unique exchange-issued **algo ID**.
  Exchange implementation also describes a generic identifier for API orders below the threshold
  **[Uncertain — terminology varies by source]**.
- **Order-rate threshold**: NSE's implementation standards (circular of May 2025, ref. 471/2025 as
  reported) set **10 orders per second per client per exchange segment**, measured on the broker's
  server clock. Below it, API orders need no strategy registration (they still carry an exchange tag);
  above it, the algo must be **registered with each exchange** where it runs. Brokers may set stricter
  limits, and exchanges may change the threshold after notice **[Changes often]**.
- **White-box vs black-box**: white box = logic disclosed and replicable; registered once.
  Black box = logic hidden from the user; the provider must hold an **RA registration**, publish
  research reports for each strategy, and re-register when the logic changes.
- **API access** (from 1 Apr 2026 per broker notices): orders accepted only from a **registered
  app/API key mapped to a whitelisted static IP**; **2FA once every trading day** (no endless
  refresh-token sessions); market orders converted to **market-price-protection** limit orders by
  some brokers. Open, shared API access (one login traded by a "money manager") is what the rules target.
- **Risk controls** expected of brokers and platforms: pre-trade checks (price bands, quantity,
  value limits), **kill switch** to stop an algo or a client instantly, and **audit trails** of every
  order and strategy change **[Fact — industry standard under exchange algo rules; exact retention
  periods: check NSE standards]**.
- **Marketing**: no claims of guaranteed or past returns to sell algos (SEBI finfluencer and
  advertising rules).

### 3. What this means for Retcom **[Strategy]**
| Feature | Regulatory path |
|---|---|
| Show suggestions only; user places orders manually | RA/IA rules apply to the advice itself, not algo rules |
| "One-click" basket placed through the user's broker (user confirms each order) | Broker API terms + RA rules; not an automated algo, but confirm with the broker |
| Fully automatic execution of our strategies | We become an **algo provider**: empanelment via a broker, exchange registration of each strategy, black-box → RA licence, static-IP and audit requirements |
| User's own code using our signals | User's broker API rules; our signal = research → RA rules |

## Formulas / examples (INR)
```
orders_per_second(client, exchange) = count(orders in any rolling 1-second window)
throttle: token bucket with capacity C and refill rate r ≤ threshold (e.g. r = 8/s if threshold is 10/s, keeping headroom)
order_to_trade_ratio = orders_placed_and_modified / trades_executed     # exchanges penalise very high OTR
```
Example: a grid strategy that modifies 4 orders every 200 ms sends 20 messages per second → above a
10 OPS threshold → must be registered or redesigned (fewer modifications).

## How to use it in trading/investing
- Build execution features only after legal review; start with manual or user-confirmed orders.
- Log every signal, order, modification and cancellation with timestamps (UTC) and the strategy version.

## Common mistakes
- Assuming "it's only an API script" avoids the rules.
- Sharing one API key across users or servers without static IP mapping.
- Selling a black-box strategy without an RA registration.

## Sources
- SEBI circular — Safer participation of retail investors in algorithmic trading (4 Feb 2025), summary: https://www.spglobal.com/market-intelligence/en/news-insights/articles/2025/2/indias-securities-regulator-allows-algorithmic-trading-for-retail-investors-87417429
- SEBI circular — Extension of timeline (30 Sep 2025): https://www.sebi.gov.in/legal/circulars/sep-2025/extension-of-timeline-for-implementation-of-sebi-circular-dated-february-04-2025-on-safer-participation-of-retail-investors-in-algorithmic-trading-_96979.html
- Taxscan — Full implementation from 1 Apr 2026: https://www.taxscan.in/top-stories/sebi-extends-timeline-for-retail-algo-trading-framework-full-implementation-from-apr-1-2026-1433982
- Zerodha Z-Connect — Explaining the SEBI algo regulations (Feb 2025): https://zerodha.com/z-connect/business-updates/explaining-the-latest-sebi-algo-trading-regulations
- FYERS support — Rules for retail algo trading from 1 Apr 2026: https://support.fyers.in/portal/en/kb/articles/what-are-the-new-sebi-rules-for-retail-algo-trading-from-april-01-2026
- NSE — Algo trading / non-NEAT platform services: https://www.nseindia.com/static/trade/platform-services-non-neat-decision-support-tools-algorithm-trading
- Zerodha — Overview of NSE's retail algo circular (10 OPS per exchange segment): https://zerodha.com/z-connect/general/a-comprehensive-overview-of-nses-circular-on-the-new-retail-algo-trading-framework
- Business Standard — NSE issues algo compliance standards (May 2025): https://www.business-standard.com/markets/news/nse-issues-algo-trading-compliance-standards-retail-safety-125050501327_1.html
