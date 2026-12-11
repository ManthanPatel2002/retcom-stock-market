# US Trading Hours, Holidays and Market Calendar (ET and IST)

## Summary
US stocks trade **09:30–16:00 Eastern Time (ET)** in the regular session, with **pre-market
04:00–09:30** and **after-hours 16:00–20:00** ET on most venues. From **Sunday 6 December 2026**
NYSE Arca and Nasdaq planned to add an **overnight session 21:00–04:00 ET** (with a 20:00–21:00
pause), giving almost 23-hour weekday trading **[Changes often — launch status: see §1]**.
In India time (IST = UTC+5:30), the regular session is **19:00–01:30 IST** during US daylight time
(EDT, mid-March → early November) and **20:00–02:30 IST** in US winter (EST). India has no
daylight saving, so **every US time in IST moves by one hour twice a year**. NYSE and Nasdaq close on
**10 holidays** a year and close early (13:00 ET) on a few days. Monthly options expire on the
**third Friday** (OPEX); March/June/September/December third Fridays are **quad witching** (index
rebalances too). Earnings season starts about two weeks after each quarter ends, led by the big banks.

## Detailed explanation

### 1. Sessions in ET and IST **[Changes often]**
| Session (ET) | IST when US on EDT (UTC−4) | IST when US on EST (UTC−5) | Notes |
|---|---|---|---|
| Overnight 21:00 (prev. day) – 04:00 | 06:30 – 13:30 | 07:30 – 14:30 | New exchange session (NYSE Arca, Nasdaq) planned from Sun 6 Dec 2026; before that only ATSs (e.g., Blue Ocean) and some brokers (Robinhood, Schwab, IBKR "overnight") **[Uncertain — first-week launch not yet confirmed]**. Overlaps India's whole trading day |
| Pre-market 04:00 – 09:30 | 13:30 – 19:00 | 14:30 – 20:00 | Thin; limit orders only at most brokers; earnings released ~07:00–08:00 ET move stocks here |
| Opening auction 09:30 | 19:00 | 20:00 | NYSE DMM open / Nasdaq Opening Cross |
| Regular 09:30 – 16:00 | 19:00 – 01:30 | 20:00 – 02:30 | Official prices, LULD, MWCB apply |
| Closing auction 16:00 | 01:30 | 02:30 | Official close; MOC cut-off 15:50 ET (01:20 / 02:20 IST) |
| After-hours 16:00 – 20:00 | 01:30 – 05:30 | 02:30 – 06:30 | Most earnings come at ~16:05 ET |
| Early-close days (13:00 ET) | 22:30 | 23:30 | Options on equities close 13:00; some index options 13:15 |
| CME equity-index futures (ES, NQ) | Sun 18:00 – Fri 17:00 ET, daily break 17:00–18:00 ET | 03:30–04:30 IST break (EST) / 02:30–03:30 (EDT) | So US futures trade during India hours → live US sentiment for Nifty |

- **[Fact]** US daylight saving time starts on the **second Sunday of March** and ends on the
  **first Sunday of November**: 2026 → 8 Mar to 1 Nov; **2027 → 14 Mar to 7 Nov**.
- **[Fact]** Europe changes clocks on the last Sundays of March and October, so for about 2–3
  weeks each spring and 1 week each autumn the US–Europe gap is one hour shorter than usual.
- **[Fact]** In the overnight session, data feeds, LULD, auctions and options behave differently;
  most US options do **not** trade overnight. Earlier proposals described a 22-hour NYSE model; the
  final schedule must be read from the exchange notices **[Uncertain]**.

### 2. Holidays and early closes (NYSE, Nasdaq; Cboe options follow) **[Fact — as published by NYSE]**
| Holiday | 2026 | 2027 |
|---|---|---|
| New Year's Day | Thu 1 Jan | Fri 1 Jan |
| Martin Luther King Jr. Day | Mon 19 Jan | Mon 18 Jan |
| Washington's Birthday (Presidents' Day) | Mon 16 Feb | Mon 15 Feb |
| Good Friday | Fri 3 Apr | Fri 26 Mar |
| Memorial Day | Mon 25 May | Mon 31 May |
| Juneteenth | Fri 19 Jun | Fri 18 Jun (observed) |
| Independence Day | Fri 3 Jul (observed) | Mon 5 Jul (observed) |
| Labor Day | Mon 7 Sep | Mon 6 Sep |
| Thanksgiving | Thu 26 Nov | Thu 25 Nov |
| Christmas | Fri 25 Dec | Fri 24 Dec (observed) |
| **Early close 13:00 ET** | Fri 27 Nov; Thu 24 Dec | Fri 26 Nov (no other 2027 early close found) |

- **[Fact]** Rule: a holiday on Saturday is observed on Friday; on Sunday → Monday. **Exception:**
  New Year's Day on a Saturday is **not** moved to Friday 31 Dec (year-end trading continues).
- **[Fact]** The US **bond market** (SIFMA calendar) closes on Columbus Day and Veterans Day while
  stocks trade, and has extra early closes (14:00 ET). Treasury-yield data will be missing on those days.
- **[Fact]** The exchange can close for special events (national days of mourning, e.g., 9 Jan 2025
  for President Carter; Hurricane Sandy 29–30 Oct 2012; 9/11 → closed 11–14 Sep 2001).
- India link: US holiday → no S&P 500 cue for India's next open; GIFT Nifty usually has thin trade.

### 3. Recurring calendar
| Event | When | What happens |
|---|---|---|
| **Monthly OPEX** | Third Friday of each month (Thursday if Friday is a holiday) | Standard stock and ETF options expire; SPX monthly options are **AM-settled** on that Friday's opening prices (SOQ) |
| **Quad witching** | Third Friday of Mar, Jun, Sep, Dec | Stock options, index options, index futures and single-stock futures expire together; S&P quarterly rebalance effective after the close → very large closing auction |
| **0DTE / weeklies** | Every trading day for SPX, XSP, SPY, QQQ (and IWM); Fridays (plus some other days) for many stocks | See [options-us](options-us.md) |
| **VIX expiry** | Usually the Wednesday 30 days before the next month's SPX monthly expiry | VIX futures/options settle on a special opening quotation |
| S&P 500 rebalance | Quarterly, effective after the close on the 3rd Friday of Mar/Jun/Sep/Dec; ad-hoc adds any time | See [indices-and-etfs](indices-and-etfs.md) |
| Nasdaq-100 annual reconstitution | Announced early-to-mid December, effective before the open on the Monday after the December 3rd Friday | Plus quarterly rebalances |
| Russell reconstitution | **Semi-annual from 2026**: June (4th Friday) and December (2026: effective after close Fri **11 Dec 2026**) | Huge closing-auction volume in small caps |
| FOMC | 8 meetings a year; statement 14:00 ET (00:30 IST winter / 23:30 IST summer) | See [economic calendar](../news/economic-calendar.md) |
| Jobs report (NFP), CPI | NFP usually 1st Friday, CPI mid-month, 08:30 ET (pre-market) | Moves futures before the open |
| **Earnings season** | Starts ~2 weeks after quarter end with JPMorgan, Citi, Wells Fargo (mid-Jan/Apr/Jul/Oct); mega-cap tech in the last week of the month; Nvidia ~4 weeks later; ~5–6 weeks to cover most of the S&P 500 | Gaps; IV crush |
| Filing deadlines | 10-Q: 40 days after quarter end (large accelerated filers); 10-K: 60 days after fiscal year end; 8-K: 4 business days | See [filings-and-fundamentals](filings-and-fundamentals.md) |
| Month-end / quarter-end | Last trading day | Pension rebalancing, window dressing |
| Tax-loss selling | November–December | Small-cap weakness, January reversal (see [technical-analysis-us](technical-analysis-us.md)) |

OPEX and quad-witching dates (3rd Fridays) **[Fact — computed; check holidays]**:
- Rest of 2026: **Fri 18 Dec 2026 (quad witching)**.
- 2027: 15 Jan, 19 Feb, **19 Mar (quad)**, 16 Apr, 21 May, **Thu 17 Jun (quad; Fri 18 Jun is the Juneteenth holiday)**, 16 Jul, 20 Aug, **17 Sep (quad)**, 15 Oct, 19 Nov, **17 Dec (quad)**.

## Formulas / examples (USD)
```
# Convert an ET wall-clock time to IST for a given date (use a tz database, never fixed offsets)
from zoneinfo import ZoneInfo
dt_et  = datetime(2027, 3, 15, 9, 30, tzinfo=ZoneInfo("America/New_York"))
dt_ist = dt_et.astimezone(ZoneInfo("Asia/Kolkata"))     # → 2027-03-15 19:00 IST (EDT already on)
offset_hours(IST − ET) = 9.5 when US on EDT, 10.5 when US on EST

third_friday(year, month) = first day d in month with weekday == Friday, then d + 14 days
opex_date = third_friday if trading_day(third_friday) else previous trading day
```
Worked example: an Indian user wants to place a limit order on Apple at the US open on **Mon 9 Mar
2026**. DST began Sun 8 Mar, so the open is **19:00 IST**, not 20:00 as the week before. An engine
with a hard-coded +10:30 offset would act one hour late and miss the opening auction.

Worked example (holiday): Fri 3 Jul 2026 is a US holiday; India trades normally that day. The S&P 500
cue for India's Monday 6 Jul open is Thursday 2 Jul's close (plus futures, which trade on a holiday
schedule).

## How to use it in trading/investing
- **[Fact → code rule]** Store all timestamps in UTC; convert with `America/New_York` and
  `Asia/Kolkata` time zones; load holiday/early-close lists as dated data (same idea as the
  [rules data spec](../02-official-sources/rules-data-spec.md)). Use a maintained calendar library
  (e.g., `exchange_calendars`, `pandas_market_calendars`) and cross-check against the NYSE page each year.
- **[Strategy]** Pre-market levels at 08:30–09:00 ET (18:00–18:30 IST summer) after CPI/NFP give
  the first read of the US day; for Indian next-day models use the **US close and US futures at 09:00
  IST**, not the prior US close alone.
- **[Strategy]** Mark OPEX week, quad-witching day, index-rebalance days and FOMC days as regime
  features; volume and closing-auction behaviour on those days are not normal.
- **[Strategy]** With the overnight session, US single-stock prices may move during India's
  trading day. A US-listed ADR (Infosys, Wipro, HDFC Bank, ICICI Bank, Dr. Reddy's) can now trade
  while its Indian share trades — check the arbitrage gap only after FX conversion and ADR ratio.

## Limitations and common mistakes
- Hard-coding a fixed IST offset (wrong for ~8 months of the year in one direction or the other).
- Treating pre-/post-market prices as comparable to regular-session prices (spreads are wide,
  volume is thin, LULD does not apply).
- Missing the observed-holiday rules (Friday or Monday) and the New Year's exception.
- Using the bond-market calendar for stocks or vice versa.
- Assuming every third Friday is OPEX (holiday shifts it to Thursday).

## Sources
- NYSE — Holidays and trading hours: https://www.nyse.com/markets/hours-calendars
- ICE/NYSE — 2026, 2027 and 2028 holiday and early-closings calendar (press release, 2025): https://ir.theice.com/press/news-details/2025/NYSE-Group-Announces-2026-2027-and-2028-Holiday-and-Early-Closings-Calendar/default.aspx
- Nasdaq — Stock market holidays: https://www.nasdaq.com/market-activity/stock-market-holiday-schedule
- Nasdaq — Extended and overnight trading FAQ (via Cooley summary): https://governancebeat.cooley.com/24-hour-trading-nasdaqs-faqs-and-secs-roundtable/
- CNBC — Nasdaq moves to near 24-hour trading (Dec 2025): https://www.cnbc.com/2025/12/16/nasdaq-moves-to-near-24-hour-trading-some-say-thats-a-bad-idea.html
- Forbes — 24-hour trading is coming to US stock markets (Nov 2026): https://www.forbes.com/sites/investor/2026/11/11/24-hour-trading-is-coming-to-us-stock-markets/
- CME Group — E-mini S&P 500 contract specs and hours: https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500.contractSpecs.html
- Cboe — SPX options product specifications: https://www.cboe.com/tradable_products/sp_500/spx_options/specifications/
- Cboe — VIX expiration calendar: https://www.cboe.com/tradable_products/vix/
- FTSE Russell — December 2026 reconstitution: https://www.lseg.com/en/media-centre/press-releases/ftse-russell/2026/ftse-russell-begins-december-2026-semi-annual-russell-us-indexes-reconstitution
- SIFMA — US bond market holiday recommendations: https://www.sifma.org/resources/general/holiday-schedule/
- US Naval Observatory / NIST — Daylight saving time rules: https://www.nist.gov/pml/time-and-frequency-division/popular-links/daylight-saving-time-dst
- SEC — Form 10-Q / 10-K filing deadlines: https://www.sec.gov/resources-small-businesses/exchange-act-reporting-registration/form-10-k-10-q
