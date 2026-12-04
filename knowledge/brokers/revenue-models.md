# Broker Revenue Models — How Discount Brokers Make Money, and a 5-Broker Comparison

## Summary
Indian discount brokers earn mainly from **per-order brokerage on F&O and intraday trades**
(typically a flat ₹20 per executed order). Equity delivery is often free or cheap. Other
income comes from **interest on client funds and margin money** (float on balances upstreamed as
FDs, and **MTF** lending at ~14–18% p.a.), **DP charges** on sells, **AMC** on demat accounts,
**subscriptions** (APIs, premium tools), **distribution** of mutual funds (direct plans pay no
commission, so mostly via other products), insurance, loans against securities, and **payment
float**. SEBI's **"true to label"** rule (Oct 2024) stopped brokers from earning on exchange
volume-slab rebates, and the **F&O curbs** (Nov 2024 onwards) cut F&O volumes. Brokers responded by
raising minimum brokerage and DP charges and by diversifying into wealth, MTF and loans. Groww's
IPO documents (2025): **~84.5% of FY25 revenue from broking**, falling to ~79.5% in Q1 FY26 (as
of Dec 2026).

## Details

### 1. Revenue streams
| Stream | Mechanism | Sensitivity | Label |
|---|---|---|---|
| F&O brokerage | ₹20 flat per executed order. Options dominate order counts | Falls with SEBI F&O measures and lower retail activity | **[Fact]** |
| Intraday equity brokerage | ₹20 or 0.03–0.1% per order | Market activity | **[Fact]** |
| Delivery brokerage | ₹0 (Zerodha, Dhan) to ₹20/0.1% (Groww, Upstox **[verify]**), min ₹5 at some | Investor activity | **[Changes often]** |
| Interest on MTF | Broker lends for delivery buys; ~12–18% p.a. | Growing; capital-intensive (broker borrows or uses net worth) | **[Fact]** |
| Interest/float on client money | Income on own funds and permitted deployment. Client funds must be upstreamed to CCs (cash/FD lien/MF overnight), so the float benefit is limited and regulated | Interest-rate level | **[Fact]** rules; economics **[inferred]** |
| DP charges | Per scrip per sell day (~₹15–24 incl. GST), split between depository (CDSL ~₹3.5) and broker | Delivery sells | **[Fact]** |
| AMC | ₹0 to ~₹300–450/year; BSDA accounts lower/nil | Account count | **[Changes often]** |
| Penalties / charges | Auto-square-off fee (~₹50 + GST), call & trade (~₹50 + GST), delayed payment interest, pledge charges | Behaviour | **[typical practice]** |
| Subscriptions | APIs (Kite Connect ₹500/month), premium research/tools | Niche | **[Fact]** |
| Distribution and wealth | Insurance, PMS/AIFs, regular-plan MFs (some brokers), fixed deposits, bonds | Diversification | **[Fact]** |
| Lending | Loans against securities/MFs (via NBFC arms or partners) | Growing | **[Fact]** |
| IPO / corporate | Some full-service brokers earn from issue distribution | Issue cycle | **[Fact]** |
| Payments / UPI | Groww Pay etc. (customer acquisition rather than profit) | — | **[inferred]** |

### 2. Regulatory events that changed the model
- **True to label (SEBI, effective 1 Oct 2024)**: exchanges must charge every member the same rate. Before
  this, brokers collected flat "exchange charges" from clients but paid lower slab rates, keeping the
  rebate. Zerodha estimated a material revenue hit **[Fact]**.
- **F&O measures (Oct 2024 / May 2025)**: higher contract sizes and fewer weekly expiries reduced option
  orders. Groww reported fewer broking active users (7.24 million in Q1 FY25 → 6.12 million in Q1 FY26)
  **[Fact, IPO docs as reported]**.
- **Pricing responses (2025–26)**: Groww raised minimum brokerage, DP and MTF charges (from 21 Jun 2025);
  others added AMC or changed delivery brokerage **[Fact]**.

### 3. Five-broker comparison (as of Dec 2026 web check — **[Changes often]**; confirm on each pricing page before use)
| Item | Zerodha | Groww | Upstox | Angel One | Dhan |
|---|---|---|---|---|---|
| Account opening | Free (₹0 online) | Free | Free | Free | Free |
| Equity delivery brokerage | **₹0** | ₹20 or 0.1% (min ₹5) **[sources conflict: 0.05% vs 0.1%]** | ₹20 or 2.5% / ₹20 per order **[sources conflict]** | ₹20 or 0.1% (min ₹5) **[sources conflict: some say ₹0]** | **₹0** |
| Intraday equity | ₹20 or 0.03% | ₹20 or 0.1% | ₹20 or 0.1% / 0.05% **[conflict]** | ₹20 or 0.25% **[verify]** | ₹20 or 0.03% |
| F&O (options) | ₹20 flat | ₹20 flat | ₹20 flat | ₹20 flat | ₹20 flat |
| DP charge per sell scrip | ₹15.34 incl. GST (₹3.5 CDSL + ₹9.5 + GST) | ₹20 + GST (from Jun 2025) | ~₹18.5–20 + GST | ₹20 + GST | ₹12.5 + GST |
| Demat AMC | ₹0 for BSDA (holdings < ₹4 lakh); else ₹300/yr + GST, charged quarterly | ₹0 | ₹0 first year, then ~₹300/yr **[verify]** | ₹0 first year; ~₹240–450/yr after **[conflict]** | ₹0 |
| MTF interest | ~0.04%/day (≈14.6% p.a.) **[verify]** | 14.95% p.a. | ~0.05%/day **[verify]** | ~0.049%/day **[verify]** | ~12.49–16% p.a. slabbed **[verify]** |
| API | Kite Connect: Personal free; Connect ₹500/month | Trading API (check) | Free | SmartAPI free | Trading API free; data plan |
| Charts | TradingView + ChartIQ | In-house | In-app + TradingView desktop | In-app | TradingCharts + TradingView |
| Listed company? | No (private, profitable) | **Yes** (Billionbrains Garage Ventures, IPO Nov 2025) | No | **Yes** (Angel One Ltd) | No (Raise Securities) |
Statutory charges (STT, stamp duty, exchange, SEBI, GST) are the same everywhere
([taxes and costs](../01-history-and-basics/taxes-and-costs.md)).

### 4. Unit economics sketch **[inferred / illustrative]**
```
revenue per active F&O client per month ≈ orders/month × ₹20
e.g. 60 option orders/month → ₹1,200/month brokerage (+ GST passed through)
cost to acquire (ads, referrals) ₹500–1,500 per funded account → payback in 1–2 months for active traders,
but ~never for pure long-term SIP investors on free delivery → hence AMC, MTF, distribution
```
This explains why discount brokers have historically depended on active F&O traders, which is the
group SEBI's data shows lose money most often ([trading psychology](../08-behaviour-and-compliance/trading-psychology.md)).

## Flows / rules / examples (INR)
**One investor, one year (illustrative, Zerodha-like pricing)**: 24 delivery buys (₹0), 12 delivery sells
of different scrips (12 × ₹15.34 = ₹184), AMC ₹354 incl. GST (non-BSDA) → **₹538/year** to broker/depository.
**One active options trader**: 1,000 executed orders × ₹20 = ₹20,000 + GST ₹3,600 → **₹23,600/year** in
brokerage alone (plus STT and exchange charges to others).

## Relevance for Retcom
- Retcom's suggestions should estimate **all-in costs** per user broker (pricing table above, as a
  config refreshed from official pages) and block ideas whose expected edge is below costs.
- Business model note: Retcom earns nothing from user trading activity unless it becomes a broker or
  takes referral fees. That avoids the incentive to push frequent F&O trading.

## Sources
- Zerodha — Charges: https://zerodha.com/charges ; brokerage FAQ: https://support.zerodha.com/category/account-opening/charges-at-zerodha/articles/what-is-the-brokerage-at-zerodha-for-equity
- Groww — Pricing: https://groww.in/pricing ; Business Standard — Groww raises charges from 21 Jun 2025: https://www.business-standard.com/companies/news/groww-to-raise-minimum-brokerage-dp-and-mtf-charges-from-june-21-125052200669_1.html
- Upstox — Brokerage charges: https://upstox.com/brokerage-charges/ ; pricing: https://upstox.com/pricing
- Angel One — Brokerage charges: https://www.angelone.in/angel-one-brokerage-charges ; list of charges: https://www.angelone.in/list-of-charges
- Dhan — Pricing: https://dhan.co/pricing/ ; comparison (OptionX): https://optionx.trade/brokers/compare/angel-one-vs-dhan
- Chittorgarh — broker charge pages 2026 (secondary): https://www.chittorgarh.com/brokerage_charges/zerodha/18/
- Inc42 — Inside Groww's revenue mix: https://inc42.com/features/inside-growws-revenue-mix-what-comes-after-broking/ ; Outlook Business — Groww and F&O curbs: https://www.outlookbusiness.com/in-depth/ipo-on-horizon-but-revenue-dips-loom-groww-charts-new-path-as-regulations-curb-fo-frenzy
- SEBI — True to label circular (Jul 2024, effective 1 Oct 2024): https://www.sebi.gov.in/legal/circulars/jul-2024/
