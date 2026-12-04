# Block Deals, Bulk Deals, OFS, SLB and Other Special Trading Mechanisms

## Summary
Large holders (promoters, funds, PE investors) move big blocks of shares through special
mechanisms: **block-deal windows** (₹25 crore minimum, ±3% band, from Dec 2025), **bulk deals**
(normal market trades > 0.5% of equity, disclosed the same day), **Offer for Sale (OFS)**
through the exchange, **QIPs** (new shares to institutions) and **SLB** (securities lending and
borrowing, used for short selling beyond intraday). These events signal **supply, demand and
insider conviction**. They often move prices on the day and for days after, and a big
discount or a known seller can cap the price for weeks. Public data on all of them comes
from NSE/BSE daily reports.

## Detailed explanation

### 1. Block-deal window **[Fact — SEBI circular SEBI/HO/MRD/POD-III/CIR/P/2025/134, 8 Oct 2025; effective ~7 Dec 2025]**
| Item | Rule |
|---|---|
| Windows | Morning 08:45–09:00 (reference = previous close); afternoon 14:05–14:20 (reference = VWAP 13:45–14:00) |
| Minimum order | **₹25 crore** (was ₹10 crore) |
| Price band | **±3%** of the reference price (was ±1%), within the stock's normal band |
| Settlement | Must result in delivery; cannot be squared off |
| Disclosure | Exchanges publish block-deal details (client name, qty, price) at the end of the day |

### 2. Bulk deals **[Fact]**
A **bulk deal** is any trade(s) in the normal market where a client's total quantity in a
day is **> 0.5% of the company's listed equity shares**. The broker must report it, and the
exchange publishes the client name, buy/sell, quantity and average price the same day.

### 3. Offer for Sale (OFS) through the exchange
- Promoters (and some non-promoter ≥ 10% holders) sell via a separate exchange window, usually
  over T (non-retail) and T+1 (retail, plus unsubscribed non-retail).
- **[Fact]** At least 10% is reserved for retail (bids ≤ ₹2 lakh); 25% for mutual funds/insurers.
  Floor price announced the day before **[Changes often — check the SEBI OFS circular]**.
- The government uses OFS for disinvestment (PSU OFS). The stock usually drifts toward the
  floor price before the OFS **[Opinion]**.

### 4. QIP, preferential allotment, rights
| Mechanism | Who buys | Pricing rule (ICDR) | Usual price effect **[Opinion]** |
|---|---|---|---|
| QIP | Qualified institutional buyers | ≥ floor = average of weekly highs/lows of 2 weeks before relevant date; ≤ 5% discount allowed | Short-term pressure toward the issue price; positive if funds go to high-ROCE growth |
| Preferential allotment | Named investors/promoters | Formula floor (90/10-day VWAP, ICDR Reg 164) | Promoter warrants at a low price = red flag; marquee investors = positive |
| Rights issue | Existing holders | Discount set by company | Ex-rights price adjustment ([corporate-action adjustments](../19-events/corporate-action-adjustments.md)) |

### 5. Lock-in expiries (IPO supply)
After an IPO, anchor investors' lock-in ends after **30 days (50%) and 90 days (rest)**, and
promoter/pre-IPO shareholders' lock-ins end after 6 months, 18 months or 3 years, depending on
category. Expiry days add potential supply. Several studies (US and India) show negative
abnormal returns around lock-in expiry **[Uncertain — magnitude for India varies]**. Put
these dates in the [event calendar](../19-events/event-calendar.md).

### 6. SLB (securities lending and borrowing) and short selling
- **[Fact]** In India, retail can short in the cash market only **intraday**. Overnight shorts
  need SLB borrowing or futures.
- SLB lending fees rise when a stock is hard to borrow, and high SLB demand signals short
  interest. Lenders earn the fee (an income strategy for long-term holders).
- **[Fact]** Naked short selling is not permitted. Institutions must disclose short sales upfront.

### 7. Insider and promoter trading disclosures
- SEBI PIT Regulations 2015: promoters/designated persons disclose trades > ₹10 lakh in a
  quarter within 2 trading days. The trading window is closed from quarter-end until 48 hours
  after results.
- SAST Regulations: disclosure at 5% holding and each 2% change thereafter; **pledge**
  creation/release disclosed (Reg. 31).
**[Opinion/Evidence]** Insider purchases have more predictive value than insider sales
(sales are often for liquidity). Promoter **open-market buying** after a fall is a positive
signal in Indian event studies **[Uncertain — verify with our own data]**.

## Formulas / examples (INR)
**Block-deal discount and overhang**: stock closed ₹800; morning block of 1.2 crore shares at
₹776 (−3%, the band limit) = ₹931 crore, sold by a PE fund with 8% still held after the deal.
Signals: (a) the full-band discount shows the seller was eager; (b) the remaining stake = future
supply ("overhang"). A rule for testing **[Strategy]**: after a ≥ 2% equity block sale by a
financial investor with a remaining stake ≥ 5%, do not take swing longs for 10 sessions
unless price closes above the pre-deal close on ≥ 1.5× volume.

**Bulk-deal threshold**: company with 50 crore shares → 0.5% = 25 lakh shares. A client buying
26 lakh shares in a day must be reported as a bulk deal.

## How to use it in trading/investing
- Ingest daily bulk/block deal files, insider (PIT) disclosures, pledge data and SAST filings.
  Tag known long-term investors (see [legendary investors](../04-legendary-investors/other-indian-investors.md)).
- Positive signals: promoter open-market buys, marquee long-only funds buying in blocks at a
  premium. Negative: promoter/PE block sales at full-band discounts, pledges, OFS announcements.
- Event filter: no new swing longs into a known OFS, QIP pricing window or large lock-in expiry.

## Common mistakes
- Treating every bulk "buy" by a well-known name as a signal (could be arbitrage or market-making).
- Ignoring the other side: a block always has a buyer and a seller. Who is more informed?
- Copy-trading famous investors with delayed disclosure (prices may already have moved).

## Sources
- SEBI circular — Review of block deal framework (8 Oct 2025): https://www.sebi.gov.in/legal/circulars/oct-2025/
- NSE circular CMTR71394 — block deal mechanism: https://nsearchives.nseindia.com/content/circulars/CMTR71394.pdf
- Moneylife — Block deal framework revamped (₹25 crore): https://www.moneylife.in/article/block-deal-framework-revamped-sebi-introduces-rs25-crore-minimum-trade-size-and-tighter-trading-rules/78537.html
- NSE — Bulk and block deals reports: https://www.nseindia.com/report-detail/display-bulk-and-block-deals
- SEBI (ICDR) Regulations 2018 — QIP and preferential pricing; SEBI (PIT) Regulations 2015; SEBI (SAST) Regulations 2011: https://www.sebi.gov.in/legal/regulations/
- SEBI — OFS through stock exchange mechanism (master circular): https://www.sebi.gov.in/
- Field, L. & Hanka, G. (2001), "The Expiration of IPO Share Lockups", *Journal of Finance* 56(2).
