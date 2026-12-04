# F&O on Broker Platforms — How Options and Futures Trading Works in the App

## Summary
The exchange rules for F&O are in [F&O rules](../02-official-sources/fo-rules.md) (SEBI's
2024–25 rounds, expiry days, lot sizes) and [margin rules](../02-official-sources/margin-rules.md)
(SPAN, exposure, peak margin). Strategy content is in [14-derivatives](../14-derivatives/). This
file explains **how a broker implements them for a retail user** (as of Dec 2026): activation and
risk disclosure, the option chain and order screen, margin calculation and **hedge benefits**,
**upfront premium** for buyers, the **expiry-day** extra margin, **auto square-off**, **physical
settlement** of stock F&O, position limits and ban handling, and the charges per order. Key
current facts: weekly index options only on **Nifty 50 (NSE, Tuesday expiry)** and **Sensex
(BSE, Thursday expiry)**; monthly contracts on the last Tuesday (NSE) or Thursday (BSE); Nifty lot
**65**; contract value ₹15–20 lakh at review; STT from 1 Apr 2026 is **0.05% futures / 0.15%
options premium** (sell side). Reports in Aug 2026 said SEBI was **studying** removing weekly
expiries altogether **[Uncertain — not a rule as of Dec 2026]**.

## Details

### 1. Activation and gates
- F&O must be activated separately: income proof, suitability questionnaire, and acceptance of the
  **SEBI F&O risk disclosure** (loss statistics). It is shown again on login/order screens
  **[Fact]**.
- Some brokers add their own gates: minimum account age, block on far-OTM option buys,
  confirmation dialogs for orders far from LTP **[typical practice]**.

### 2. Option chain and order screen **[typical practice]**
The option chain shows strikes × (LTP, change, OI, change in OI, volume, IV, Greeks, bid/ask).
From it the user picks a strike → BUY/SELL → quantity **in lots** (qty = lots × lot size) →
product NRML (carry) or MIS (intraday) → order type (limit recommended; market orders are often
converted to limit with protection) → margin preview → confirm. Multi-leg "strategy builders"
show payoff, break-evens, max profit/loss and the combined margin before placing a **basket**.

### 3. Margin as the broker computes it
```
option BUY     : premium × qty (+ charges), fully upfront (SEBI, from 1 Feb 2025); no leverage
option SELL    : SPAN + exposure (index 2% of notional) — portfolio-margined with other positions
future         : SPAN + exposure ; MTM settled daily in cash
hedge benefit  : SPAN is computed on the whole portfolio, so buy-leg + sell-leg (spread) needs far less
                 margin than a naked sell — but only if the hedge leg is placed FIRST or in a basket
expiry day     : +2% ELM on short index options expiring that day ; no calendar-spread benefit on expiry day
peak margin    : CC snapshots ≥ 4 times a day; client must have 100% of peak requirement, else penalty
collateral     : pledged shares/ETFs (haircut) count; ≥ 50% of margin must be cash/cash-equivalent ("50:50")
```
The broker gets SPAN parameter files from the CC several times a day and recalculates
margins in the RMS. The "margin calculator" in apps uses the same files **[Fact]**.

### 4. Intraday (MIS) and auto square-off
- MIS F&O positions are squared off by the broker near the close, typically **15:20–15:25 IST**
  (broker-specific), with an auto-square-off fee **[typical practice]**.
- The RMS may square off **any** position earlier if MTM losses take margin below the requirement
  (e.g. at 80–90% margin utilisation) **[typical practice]**.

### 5. Expiry handling
| Contract | What happens | Broker behaviour |
|---|---|---|
| Index options/futures (Nifty, Sensex, …) | **Cash-settled**. ITM options are exercised automatically at the final settlement price (FSP). From Dec 2026 the FSP is the 15:00–15:30 VWAP of the underlying **[Changes often]** | Credit/debit P&L on T+1 |
| Stock options/futures | **Physically settled**: ITM long call / short put = take delivery (pay full value); long put / short call = give delivery (shares needed) | Brokers raise **delivery margins** in expiry week (10% → 20% → 35% → 50% of VaR+ELM over the last 4 days) and many **square off ITM stock positions** 1–2 days before expiry, or block new positions in the expiry week **[typical practice]** |
| OTM options at expiry | Expire worthless | — |

### 6. Position limits, ban and freeze quantity
- **F&O ban**: when a stock's delta-based OI crosses 95% of MWPL, new positions are blocked. Only
  trades that reduce the delta-based OI by day end are allowed. The RMS enforces this, and the exchange
  penalises violations **[Fact]**.
- **Index position limits** (entity-level, delta-based) are monitored intraday by exchanges. Brokers
  set lower client limits **[Fact / typical practice]**.
- **Freeze quantity**: maximum per order. Apps auto-slice larger orders.

### 7. Charges for an options round trip (as of Dec 2026)
Brokerage at most discount brokers: **flat ₹20 per executed order** (Zerodha: ₹20 or 0.03% for
futures; flat ₹20 for options). STT: 0.15% of premium on the sell side. Exchange transaction
charges on premium (NSE options ~0.035% **[Changes often]**). SEBI fee. Stamp duty 0.003% on the buy
side. GST 18% on brokerage + exchange + SEBI charges. Worked costs:
[taxes and costs](../01-history-and-basics/taxes-and-costs.md).

## Flows / rules / examples (INR)
**Weekly Nifty option buy (illustrative, Tuesday expiry)**: buy 1 lot (65) of a 25,000 CE at ₹120
on Monday → premium ₹7,800 blocked upfront + charges (~₹30–35 including brokerage ₹20 and GST).
Tuesday: sell at ₹160 → P&L = 40 × 65 = ₹2,600 gross; costs: brokerage ₹20 × 2, STT 0.15% × ₹10,400 = ₹15.6,
exchange charges ~₹6 on ₹18,200 premium turnover, GST ~₹8 → net ≈ **₹2,530**. If held to expiry and the option finishes ITM at FSP 25,050 → intrinsic ₹50 × 65 =
₹3,250 credited T+1 (cash settlement).

**Short strangle margin vs iron condor (illustrative)**: naked short 1-lot strangle needs SPAN +
exposure ≈ ₹1.1–1.3 lakh. Adding two far-OTM wings (iron condor) can cut that to ≈ ₹35–50 thousand,
if the wings are placed first. Exact values come from the broker's margin calculator.

## Relevance for Retcom
- Option ideas must include **lot-based quantity**, **upfront premium or margin** from the broker's
  margin API, the expiry day/time, and a **physical-settlement warning** for stock options
  ([options playbook](../20-recommendation-playbooks/options-playbook.md)).
- Do not suggest naked short options to retail users. Hedged baskets must be **hedge-first**.
- Show the SEBI F&O risk disclosure with every F&O idea.

## Sources
- SEBI — Measures for index derivatives (1 Oct 2024) and 29 May 2025 circular: see [fo-rules.md](../02-official-sources/fo-rules.md) sources
- NSE — Equity derivatives contract specifications and SPAN: https://www.nseindia.com/products-services/equity-derivatives-contract-specifications
- Zerodha — Charges (F&O brokerage): https://zerodha.com/charges ; support article on physical settlement: https://support.zerodha.com/
- Market Insiders — SEBI may scrap weekly F&O expiry (Aug 2026, report): https://marketinsiders.in/2026/08/31/sebi-may-scrap-weekly-fo-expiry-to-cut-retail-losses/
- Business Today — CAS revision and settlement VWAP (Oct 2026): https://businesstoday.in/markets/stocks/story/bt-explainer-what-changes-for-investors-post-revision-of-new-closing-auction-system-562148-2026-10-16
