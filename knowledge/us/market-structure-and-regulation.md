# US Market Structure and Regulation — Exchanges, Regulators, Clearing, Order Routing

## Summary
The US equity market is **one national market spread over many venues**. About 17 SEC-registered
stock exchanges (NYSE, Nasdaq, Cboe and others), more than 30 alternative trading systems (dark
pools) and wholesale market makers all trade the same stocks at the same time **[Changes often]**.
**Regulation NMS** links them: the best displayed bid and offer across all exchanges form the
**NBBO**, and brokers must give customers fills at the NBBO or better. Most retail orders do not go
to an exchange at all. Brokers send them to **wholesalers** (Citadel Securities, Virtu and others),
who pay the broker for the flow (**payment for order flow, PFOF**) and fill at or slightly inside
the NBBO. Regulators: **SEC** (securities), **FINRA** (self-regulator for brokers), **CFTC**
(futures). Post-trade: **NSCC** (clearing, part of **DTCC**) and **DTC** (custody) for stocks; **OCC**
for all listed options. Settlement is **T+1** since 28 May 2024.

For India comparison: India has two main exchanges with one order book each (NSE, BSE), no PFOF,
no dark pools, and a broker must route every order to an exchange. See [INDIA-VS-US](INDIA-VS-US.md).

## Detailed explanation

### 1. Venues (as of Dec 2026) **[Changes often]**
| Group | Exchanges | Notes |
|---|---|---|
| NYSE Group (ICE) | NYSE, NYSE Arca, NYSE American, NYSE National, NYSE Texas | NYSE runs the largest opening/closing auctions for its listings; **Arca** is the main ETF listing venue |
| Nasdaq | Nasdaq Stock Market, Nasdaq BX, Nasdaq PSX, Nasdaq Texas | Listing venue for most tech (Apple, Microsoft, Nvidia…) |
| Cboe | BZX, BYX, EDGX, EDGA (equities); Cboe Options, C2, BZX/EDGX Options, CFE (VIX futures) | Owns SPX/VIX options (exclusive licence) |
| Others | IEX (speed bump), MEMX, MIAX Pearl Equities, LTSE, **TXSE** (Texas Stock Exchange; trading began July 2026), 24X National Exchange | TXSE and 24X are new; TXSE listings still small |

- **[Fact]** A stock listed on one exchange trades on **all** exchanges (unlisted trading
  privileges). Listing exchange matters for auctions, halts and listing rules, not for where you buy.
- **[Fact]** **ATS / dark pools** (registered with SEC via Form ATS-N, run by banks and brokers) show
  no quotes. Their trades are reported to a **FINRA Trade Reporting Facility (TRF)** and appear on
  the tape as "D" (off-exchange) prints.
- **[Uncertain]** Off-exchange (wholesalers + ATS) share has been roughly **45–50% of US equity
  volume** in 2024–2026; it varies month to month. Check Cboe US Equities market volume summary.

### 2. Regulators and self-regulators
| Body | Role | India analogue |
|---|---|---|
| **SEC** (Securities and Exchange Commission, 1934) | Writes and enforces securities law; registers exchanges, brokers, advisers; reviews filings (EDGAR) | SEBI |
| **FINRA** (Financial Industry Regulatory Authority) | Self-regulatory organisation for all broker-dealers: licensing (Series 7 etc.), margin rule 4210, market surveillance, BrokerCheck, arbitration | Exchanges' member supervision + SEBI broker rules |
| **CFTC** + **NFA** | Futures, options on futures, swaps (CME, ICE US, Cboe CFE) | SEBI (commodities merged into SEBI in 2015) |
| **Federal Reserve** | Monetary policy; sets **Regulation T** (initial margin) | RBI (rates) |
| **State regulators** (NASAA members) | Small advisers, "blue-sky" offering laws | — |
| **SIPC** | Protects customers if a broker fails: up to **$500,000** per customer incl. **$250,000** cash. Not protection against market losses | Investor Protection Fund of exchanges / depositories |

Key laws and rules **[Fact]**:
- **Securities Act 1933** (registration and disclosure for new issues: S-1) and **Securities
  Exchange Act 1934** (SEC, periodic reports 10-K/10-Q/8-K, insider rules, exchanges).
- **Investment Company Act 1940** (mutual funds/ETFs), **Investment Advisers Act 1940**.
- **Sarbanes-Oxley 2002** (CEO/CFO certification, internal-control audit, PCAOB).
- **Dodd-Frank 2010** (swaps to CFTC, Volcker rule, whistleblower programme).
- **Regulation NMS 2005**: Rule 611 order protection (no trade-through of a better protected
  quote), Rule 610 access fees (cap $0.003/share), Rule 612 sub-penny rule (min tick $0.01 for
  stocks ≥ $1).
- **Regulation SHO 2005**: short-sale locate and close-out rules; Rule 201 (2010) short-sale
  price test. See [accounts-margin-shorting-settlement](accounts-margin-shorting-settlement.md).
- **Regulation Best Interest (Reg BI, 2020)**: brokers must act in the retail customer's best
  interest when recommending.
- **Rule 15c3-5 (Market Access Rule, 2010)**: any broker giving market access (including API
  access) must have pre-trade risk controls (credit limits, fat-finger checks). This is the US
  control on algo trading. There is **no SEBI-style approval of retail algos** in the US.
- **Consolidated Audit Trail (CAT)**: records every order event across all venues for surveillance.

Pending / changing items **[Changes often]**:
- 2024 amendments to Rules 610/612 (half-penny tick for some stocks, access-fee cap cut to
  $0.001/share) were delayed by SEC order to the first business day of **November 2026**; the
  industry asked for more delay while the SEC reconsiders Rule 611. **[Uncertain — check SEC
  exemptive orders for the final status after Nov 2026]**.
- **[Fact]** In June 2025 the SEC withdrew several 2022–23 proposals, including the **Order
  Competition Rule** (which would have forced retail orders into auctions) and a stand-alone
  best-execution rule. PFOF therefore remains legal for equities.

### 3. Post-trade: clearing, settlement, custody
| Entity | Does what |
|---|---|
| **DTCC** | Holding company for US post-trade utilities |
| **NSCC** (National Securities Clearing Corp.) | Central counterparty for stock trades; nets trades through CNS (Continuous Net Settlement); guarantees settlement |
| **DTC** (Depository Trust Company) | Central securities depository; shares are held in "street name" by **Cede & Co.** (DTC's nominee) |
| **OCC** (Options Clearing Corporation) | Single clearing house for **all** US listed equity and index options across ~18 options exchanges; issuer and guarantor of every option |
| **CME Clearing** | Clears CME futures (ES, NQ…) |
| Clearing broker | Many retail brokers (introducing brokers) use another firm to clear (e.g., Apex, a bank-owned clearing firm) |

- **[Fact]** Settlement cycle **T+1** for US stocks, ETFs, corporate bonds since **28 May 2024**
  (India moved to T+1 in Jan 2023 and offers optional T+0).
- **[Fact]** Investors normally hold shares in **street name**: the broker is the record holder at
  DTC; the investor is the beneficial owner. There is no individual demat account in the investor's
  name as in India (CDSL/NSDL). Direct registration (DRS) with the company's transfer agent is
  possible but rare.

### 4. How a retail order is routed (NBBO, PFOF, market makers)
1. Customer sends a marketable order in a broker app (Robinhood, Schwab, Fidelity, IBKR…).
2. The broker's smart order router decides the destination. For most retail brokers this is a
   **wholesaler**. Fidelity (no PFOF on stocks) and IBKR Pro route differently.
3. The wholesaler fills from its own inventory at the **NBBO or better** ("price improvement")
   and pays the broker a small rebate per share (**PFOF**).
4. The trade is reported to a FINRA TRF within 10 seconds and shows on the consolidated tape (SIP).
5. Clearing at NSCC, settlement at DTC on T+1.
- **Why wholesalers pay**: retail flow is mostly **uninformed** (small, not predictive of short-term
  price moves), so filling it is profitable even after price improvement.
- **Debate [Opinion]**: supporters say retail gets better prices than on exchanges and pays zero
  commission. Critics say the conflict of interest hides costs and fragments price discovery.
  Disclosure: **Rule 606** reports (where orders go and PFOF received) and **Rule 605** reports
  (execution quality per venue).
- **Options PFOF** is larger per contract than stock PFOF and is the main revenue for many
  commission-free brokers **[Fact]**.

### 5. Order types and time-in-force (US conventions)
| Type | Meaning | India difference |
|---|---|---|
| Market | Fill now at best available | Same; Indian brokers often convert to limit with protection |
| Limit | Fill at limit or better | Same |
| Stop (stop-market) | Becomes market when stop price trades | India SL-M (NSE removed SL-M for F&O options) |
| Stop-limit | Becomes limit at stop | India SL |
| Trailing stop | Stop follows price by $ or % | Broker-side in India |
| MOO / LOO, MOC / LOC | Participate in opening/closing auction | India: pre-open (MOO-like) and Closing Auction Session (from Aug/Dec 2026) |
| TIF: DAY, GTC, IOC, FOK, GTD, EXT (extended hours) | GTC usually expires after 60–180 days at broker | India: DAY/IOC; GTT is broker-side |
| Odd lot (< 100 shares), fractional shares | Fractional shares are broker-internal (not exchange orders) | India: no fractions |

- **[Fact]** In extended hours most brokers accept **limit orders only**; stops do not trigger.
- **[Fact]** There is **no lot size** for US stocks: 1 share is allowed. A "round lot" is 100
  shares (Rule 600 now uses smaller round lots for high-priced stocks **[Changes often]**).

### 6. Opening and closing auctions
- **NYSE**: opening auction at 09:30 ET run by the Designated Market Maker (DMM); closing auction
  at 16:00 ET. MOC/LOC entry cut-off **15:50 ET**; imbalance data published from 15:50
  (earlier for some feeds). After 15:50, MOC orders can be entered only to offset an imbalance.
- **Nasdaq**: Opening Cross 09:30, Closing Cross 16:00; Net Order Imbalance Indicator (NOII) from
  15:50; MOC cut-off 15:50 **[Changes often]**.
- **[Fact]** The official closing price (used by index funds, NAVs, margin) is the **closing
  auction price** of the listing exchange. The closing auction is now a large share of daily volume
  (often around 8–10% on normal days and much more on index-rebalance days) **[Uncertain — varies]**.
- Indian analogue: [call auctions and closing price](../18-market-microstructure/auctions-sessions-closing-price.md).

### 7. Costs of a US trade **[Changes often]**
| Cost | Amount (as of Dec 2026) | Who pays |
|---|---|---|
| Commission | $0 at most retail brokers for stocks/ETFs; options ~$0–0.65 per contract | Buyer and seller |
| SEC Section 31 fee | **$20.60 per $1 million** of sales (from 4 Apr 2026; it was $0.00 before that date in FY2026) | Seller only |
| FINRA Trading Activity Fee (TAF) | **$0.000195 per share sold**, max **$9.79** per trade (2026 schedule; a pause for Oct–Dec 2026 was proposed **[Uncertain]**) | Seller only |
| Options Regulatory Fee, OCC clearing fee | Cents per contract | Both |
| Spread / price improvement | Main hidden cost; tight in large caps (often 1 cent) | Both |
| FX conversion (for Indian investors) | Typically 0.25–2% each way, depends on platform/bank | Indian investor |

There is **no STT, stamp duty or GST** on US trades (India charges all three).

## Formulas / examples (USD)
```
NBBO_bid  = max(bid over all protected exchange quotes)
NBBO_ask  = min(ask over all protected exchange quotes)
price_improvement_per_share (buy) = NBBO_ask − fill_price
effective_spread = 2 × |fill_price − NBBO_midpoint|           # per share, SEC Rule 605 definition
SEC_fee  = sale_value × 20.60 / 1_000_000                      # round up to the cent per SRO practice
TAF      = min(shares_sold × 0.000195, 9.79)
```
Worked example: sell 300 shares of a stock at $180.00 (value $54,000).
- SEC fee = 54,000 × 20.60 / 1,000,000 = **$1.11**; TAF = min(300 × 0.000195, 9.79) = **$0.06**.
- NBBO was $179.99 × $180.01 (mid $180.00). The wholesaler filled the sale at $180.00, i.e. $0.01
  better than the NBBO bid → price improvement **$3.00** on the order; effective spread = 0.
- Total explicit cost ≈ **$1.17** on $54,000 (≈ 0.2 bp). Compare India: a ₹45 lakh delivery sale pays
  STT 0.1% = ₹4,500 alone (see [taxes and costs](../01-history-and-basics/taxes-and-costs.md)).

## How to use it in trading/investing
- **[Strategy]** For backtests, model US costs as: zero commission + spread (half-spread per side)
  + SEC fee and TAF on sells + FX spread for INR accounts. Do not reuse Indian cost tables.
- **[Strategy]** Use **limit orders** for illiquid names, at the open, in extended hours, and in
  options (options spreads are wide and PFOF is large).
- Use the closing auction price as the "close" for daily signals; the last regular-hours trade can
  differ.
- For data: the consolidated tape (SIP: CTA for NYSE-listed, UTP for Nasdaq-listed) is the official
  feed. Free/cheap APIs often use a single venue (e.g., IEX only) → lower volume than the real
  total. See [free-data-sources](free-data-sources.md).
- When the advisor checks a US broker or adviser: use **FINRA BrokerCheck** and **SEC IAPD**.

## Limitations and common mistakes
- Thinking "commission-free" means "free": spread, PFOF and FX conversion are the real costs.
- Treating volume from one venue as total volume.
- Expecting a market order to fill near the last price in pre-market or after-hours.
- Assuming SIPC covers market losses (it covers only broker failure).
- Copying Indian rules (lot sizes, price bands, STT) into US logic.

## Sources
- SEC — What we do: https://www.sec.gov/about/what-we-do
- SEC — Regulation NMS (2005 adopting release): https://www.sec.gov/rules/final/34-51808.pdf
- SEC — 2024 amendments on tick sizes and access fees (fact sheet): https://www.sec.gov/files/34-101070-fact-sheet.pdf
- SIFMA — request to extend tick-size/access-fee compliance dates (2026): https://www.sifma.org/advocacy/letters/supplemental-request-for-immediate-extension-of-tick-size-and-access-fee-compliance-dates
- SEC — Section 31 fee rate advisory FY2026: https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2
- FINRA — Information Notice 17 Mar 2026 (Section 31 rate change): https://www.finra.org/rules-guidance/notices/information-notice-20260317
- FINRA — TAF fee adjustment schedule: https://www.finra.org/rules-guidance/rule-filings/sr-finra-2024-019/fee-adjustment-schedule
- SEC — Order Competition Rule and other proposals withdrawn (June 2025): https://www.sec.gov/rules-regulations/rulemaking-activity
- SEC Investor.gov — Payment for order flow: https://www.investor.gov/introduction-investing/investing-basics/glossary/payment-order-flow
- SEC — T+1 settlement press release: https://www.sec.gov/newsroom/press-releases/2023-29
- DTCC — About NSCC and DTC: https://www.dtcc.com/about/businesses-and-subsidiaries
- OCC — What is OCC: https://www.theocc.com/company-information/what-is-occ
- SIPC — What SIPC protects: https://www.sipc.org/for-investors/what-sipc-protects
- FINRA BrokerCheck: https://brokercheck.finra.org/
- NYSE — Closing auction: https://www.nyse.com/markets/nyse/trading-info
- Nasdaq — Closing Cross: https://www.nasdaqtrader.com/Trader.aspx?id=ClosingCross
- Texas Stock Exchange — trading launch (July 2026): https://www.txse.com/press/texas-stock-exchange-celebrates-successful-launch-of-trading
- SEC — Rule 15c3-5 market access: https://www.sec.gov/rules/final/2010/34-63241.pdf
