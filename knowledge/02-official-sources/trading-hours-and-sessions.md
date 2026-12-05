# Trading Hours and Sessions (NSE / BSE equity)

## Summary
Indian equity markets trade **Monday–Friday, 9:15 am to 3:30 pm IST**, with a
**pre-open call auction from 9:00 am**, block-deal windows, and a post-close session.
All times are **IST (UTC+5:30)** — store in UTC in code, convert at display.
Holidays are published yearly by each exchange. **[Changes often]** — check the NSE
market-timings page.

**[Uncertain]** NSE equity + F&O holidays 2026 (circular NSE/CMTR/71775 of 12 Dec 2025 and amendment
NSE/CMTR/72260 of 12 Jan 2026, as quoted by several public copies; the circular itself was not read):
15 Jan (Maharashtra municipal elections), 26 Jan, 3 Mar (Holi), 3 Apr (Good Friday), 14 Apr, 1 May, 28 May (Bakri Id),
26 Jun (Muharram), 14 Sep (Ganesh Chaturthi), 20 Oct (Dussehra), 25 Dec. Disputed between copies: 10 Nov (Diwali
Balipratipada) and 24 Nov (Guru Nanak Jayanti); Diwali Laxmi Pujan (8 Nov) is a Sunday with Muhurat trading.
The 2027 list was not published as of 5 Dec 2026. Code: `sim/defaults/paper_rules.toml` `[holidays]`.

## Detailed explanation

### Equity cash segment (NSE; BSE similar)
| Session | IST | UTC | Notes |
|---|---|---|---|
| Morning block deal window | 08:45–09:00 | 03:15–03:30 | Large negotiated deals |
| **Pre-open** order entry | 09:00–09:08 | 03:30–03:38 | Order entry, modify, cancel; random close in last minute (09:07–09:08) |
| Pre-open matching | 09:08–09:12 (approx.) | | Equilibrium price & matching |
| Buffer | until 09:15 | | Transition to normal market |
| **Normal market** | **09:15–15:30** | **03:45–10:00** | Continuous order matching |
| Afternoon block deal window | 14:05–14:20 | 08:35–08:50 | |
| **Closing Auction Session (CAS)** — F&O stocks only, from 7 Dec 2026 | 15:30–15:40 (+ matching 15:40–15:45) | 10:00–10:15 | Reference price 15:30–15:31; market + limit orders 15:31–15:36; limit only 15:36–15:40 (random close near the end); ±3% band around reference price. Auction price = official close |
| Closing price, non-F&O stocks | after 15:30 | | Still VWAP of last 30 minutes (15:00–15:30) |
| Post-close session | 15:50–16:00 (revised Oct 2026) **[Changes often]** | 10:20–10:30 | Trades only at closing price |

**[Fact]** Closing Auction Session history: SEBI circular 16 Jan 2026 introduced CAS for
F&O-eligible stocks; live from **3 Aug 2026** (first schedule 15:15–15:35 with order entry
15:20–15:30, derivatives till 15:40); SEBI revised the framework in Oct 2026 and NSE moved to
the schedule above from **7 Dec 2026**. Details and the auction algorithm:
[auctions and closing price](../18-market-microstructure/auctions-sessions-closing-price.md).
**[Uncertain]** exact post-close timings — confirm on NSE's CAS page.

### Equity derivatives (F&O)
- **[Fact]** Normal market 09:15–15:30 IST for index derivatives (expiring index contracts
  stop at 15:30 on expiry day); **stock derivatives trade until 15:45** from 7 Dec 2026
  (so they overlap the cash closing auction) **[Changes often]**.
- **[Fact]** Pre-open session for current-month **futures** (and next-month in last 5 trading
  days) introduced from **6 Dec 2025** per the timeline in SEBI circular CIR/2025/79 (29 May 2025);
  exchange go-live date **[Uncertain — check NSE circular]**.
- **[Fact]** Expiry: NSE Tuesday, BSE Thursday; if holiday, the previous trading day.

### Other segments
- Currency derivatives: 09:00–17:00 IST. Commodity (MCX): 09:00–23:30/23:55 IST
  (depends on US daylight saving).
- **Muhurat trading**: a special one-hour session on Diwali (time announced each year).
- **Special live trading sessions** on some Saturdays for DR-site testing.

### IPO pre-open
- **[Fact]** On listing day (and for relisted/re-traded securities), a **special pre-open
  session** (09:00–10:00) is used for price discovery, normal trading starts at 10:00.

## Formulas / examples (INR)

**NSE closing price (cash segment)**
```
if stock is F&O-eligible and date >= 2026-08-03:
    close = closing_auction_price   (fallback rules if auction fails: see microstructure file)
else:
    close = Σ(price_i * qty_i) / Σ qty_i   for trades between 15:00:00 and 15:30:00 IST
    if no trades in last 30 min: close = last traded price
```
**[Fact]** This creates a series break on 3 Aug 2026 for F&O stocks — backtests that use the
close must know which rule produced it.

**Market open check (code-ready)**
```python
# pseudo
IST = ZoneInfo("Asia/Kolkata")
now_ist = now_utc.astimezone(IST)
is_trading_day = now_ist.weekday() < 5 and now_ist.date() not in holidays
is_open = is_trading_day and time(9, 15) <= now_ist.time() < time(15, 30)
```

## How to use it in trading/investing
- **[Strategy]** The first 15–30 minutes and last 30 minutes carry the most volume and
  volatility; many intraday systems skip the first 15 minutes to avoid noise.
- Use the official close (VWAP of last 30 min) for EOD signals, not the last trade.
- Opening Range Breakout (ORB) setups depend on the 09:15 start — see
  [trading setups](../05-technical-analysis/trading-setups.md).

## Common mistakes
- Assuming the close is the last traded price (on NSE it is a 30-minute VWAP).
- Ignoring holiday calendars and special sessions in backtests.
- Storing timestamps without time zone.

## Sources
- NSE — Closing Auction Session: https://www.nseindia.com/static/products-services/closing-auction-session
- SEBI circular on CAS (16 Jan 2026): https://www.sebi.gov.in/sebi_data/attachdocs/jan-2026/1768576287344.pdf
- BW Businessworld — NSE revises closing auction, F&O hours from 7 Dec 2026: https://www.businessworld.in/article/nse-revises-closing-auction-extends-f-o-trading-hours-from-7-december-632608
- NSE — Market timings: https://www.nseindia.com/market-data/market-timings
- NSE — Trading holidays: https://www.nseindia.com/resources/exchange-communication-holidays
- BSE — Trading session timings: https://www.bseindia.com/markets/equity/session_timings.aspx
- BSE — Equity FAQs (block deal windows): https://www.bseindia.com/markets/equity/FAQS.aspx
- NSE — Pre-open market FAQs: https://www.nseindia.com/static/products-services/equities-pre-open-market
- SEBI circular (29 May 2025) — Enhancing trading convenience and strengthening risk monitoring in equity derivatives: https://www.sebi.gov.in/legal/circulars/may-2025/measures-for-enhancing-trading-convenience-and-strengthening-risk-monitoring-in-equity-derivatives_94293.html
