# NSE and BSE: What Each Publishes and Where

## Summary
**NSE** (National Stock Exchange, 1992/1994) dominates equity cash and especially equity
derivatives volume in India. **BSE** (1875) has the most listed companies, the Sensex, and
since 2023 a growing share of index options (Sensex weekly). Both publish circulars, market
data (bhavcopy, OI, delivery %), corporate filings, holiday calendars and investor
education. These are the primary official data sources for Retcom.

## Detailed explanation

### Comparison
| Item | NSE | BSE |
|---|---|---|
| Founded | 1992 (trading Nov 1994) | 1875 |
| Flagship index | Nifty 50 (NSE Indices Ltd) | Sensex (Asia Index Pvt Ltd) |
| Clearing corp | NSE Clearing Ltd (NCL) | Indian Clearing Corporation Ltd (ICCL) |
| Weekly index expiry | Nifty 50, **Tuesday** (from 1 Sep 2025) | Sensex, **Thursday** |
| SME platform | NSE Emerge | BSE SME |
| Listed? | Unlisted (IPO process ongoing **[Uncertain]**) | Listed (2017) |
| Symbol format (Yahoo) | `RELIANCE.NS` | `RELIANCE.BO` / scrip code `500325` |

### Key official data/publications (code-relevant)
| Data | Where | Use |
|---|---|---|
| **Bhavcopy** (daily OHLC, volume, trades) | NSE "All Reports" / BSE "Bhavcopy" | EOD prices |
| **Security-wise delivery position** (MTO) | NSE reports | Delivery % analysis |
| **F&O bhavcopy, OI, participant-wise OI** | NSE derivatives reports | OI analysis, FII/DII positions |
| **FII/DII cash activity** | NSE (provisional daily) | Flow analysis |
| **Market-wide position limits / F&O ban list** | NSE derivatives reports | Avoid ban stocks |
| **Price band changes, ASM/GSM lists** | NSE/BSE surveillance | Risk filters |
| **Lot size file (fo_mktlots)** | NSE archives | Never hard-code lots |
| **SPAN risk parameter files** | NSE Clearing | Margin estimates |
| **Corporate announcements, results, shareholding** | Corporate filings | Fundamentals, events |
| **Bulk & block deals** | NSE/BSE daily | Big-investor tracking |
| **Trading holidays & settlement holidays** | Holiday calendar | Calendar logic |
| **Index factsheets, P/E, P/B, DY** | niftyindices.com | Valuation context |
| **Circulars** | NSE "Circulars" / BSE "Notices" | Rule changes |

### Definitions published by exchanges
- **[Fact]** **Bulk deal**: a trade where total quantity bought/sold by a client is more
  than **0.5%** of the company's listed shares in a day — disclosed same day.
- **[Fact]** **Block deal**: single trade of at least **₹10 crore** (minimum raised from ₹5 crore
  in 2017 → ₹10 crore; SEBI revised to ₹25 crore in 2025 **[Changes often]**) in the special
  block windows (8:45–9:00 and 14:05–14:20), within ±1% (or a revised band) of reference price.
- **[Fact]** **Delivery %** = delivered quantity ÷ traded quantity × 100.

## Formulas / examples (INR)
```
delivery_pct = deliverable_qty / traded_qty * 100
bulk_deal    = client_day_qty / listed_shares > 0.005
```
Example: 20 lakh shares traded, 12 lakh delivered → delivery 60%.

## How to use it in trading/investing
- **[Strategy]** Rising price + rising delivery % + rising volume is commonly read as
  genuine accumulation **[Opinion]**.
- Avoid new F&O positions in stocks in the **ban period** (OI > 95% of MWPL).
- Use exchange files rather than third-party data where possible; NSE's website blocks
  aggressive scraping — use official data vendors or licensed APIs for production.

## Common mistakes
- Scraping nseindia.com without respecting its terms / rate limits (IP bans; legal risk).
- Mixing NSE and BSE prices for the same symbol in one series.
- Ignoring settlement holidays that differ from trading holidays.

## Sources
- NSE — All reports: https://www.nseindia.com/all-reports
- NSE — Derivatives reports: https://www.nseindia.com/all-reports-derivatives
- NSE — Circulars: https://www.nseindia.com/resources/exchange-communication-circulars
- NSE — Trading holidays: https://www.nseindia.com/resources/exchange-communication-holidays
- BSE — Notices: https://www.bseindia.com/markets/MarketInfo/NoticesCirculars.aspx
- BSE — Bulk & block deals: https://www.bseindia.com/markets/equity/EQReports/bulk_deals.aspx
- NSE Indices: https://www.niftyindices.com/
- SEBI circulars on block deal window mechanism (search listing): https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListingAll=yes&search=block%20deal
