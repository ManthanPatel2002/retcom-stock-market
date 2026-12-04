# Market Data, Charts, Indicators and Fundamentals — How Brokers Source and Show Them

## Summary
Brokers show three kinds of data. (1) **Live market data** comes from the exchanges' feeds
(NSE/BSE/MCX broadcast) under an **exchange data licence**: as a trading member through the trading
interface, and/or via **NSE Data & Analytics** (NSE's data subsidiary) or an **authorised data
vendor**. Display to clients, redistribution through APIs, and non-display (algorithmic) use each
have their own fees and terms. (2) **Charts and indicators** are usually drawn by a third-party
**charting library** in the app (TradingView's Charting Library / Advanced Charts, ChartIQ) or by
in-house charts, fed by the broker's own tick and candle service. (3) **Fundamentals** (financial
statements, ratios, shareholding, corporate actions, news) come from **exchange filings**
(XBRL), usually bought from **financial-data vendors** and processed in-house. The vendor behind
each named broker is generally **not public** **[inferred]**. Figures and arrangements are as of
Dec 2026.

## Details

### 1. Live market data
| Feed | Content | Source / licence | Used for |
|---|---|---|---|
| Level 1 | LTP, OHLC, volume, best bid/ask | Exchange broadcast; NSE real-time tariff (levels 1/2/3) | Watchlists, quotes |
| Level 2 (market depth) | Top **5** bid/ask levels (standard); **20-level depth** offered by some brokers | Exchange broadcast | Depth view, order-flow tools |
| Tick-by-tick (TBT) | Every order/trade event | NSE TBT feed (multicast over leased line; costly) | Advanced depth, HFT, some brokers' "20 depth" |
| OI, F&O snapshots | Open interest, option chain data | Exchange feed | Option chain, OI charts |
| Indices | Index values (NSE Indices / Asia Index for BSE) | Index licences | Index tickers |
| Delayed (15 minutes) | Same, delayed | Lower/no fees on own terminals; feed redistribution needs NSE consent | Free websites |
| End-of-day | Bhavcopy, OHLC | NSE/BSE reports and EOD tariff | Historical charts, back office |
**[Fact]** NSE Data & Analytics publishes tariffs: real-time data for domestic vendors (fixed + variable
per-user fees), a **non-display policy** (fees for algorithmic/non-display use), and rules that derived
data redistribution and index creation need separate agreements. Real-time feed is delivered by
**multicast over leased lines**. **[Inferred]** Large brokers take the exchange broadcast directly at
their data centre and fan it out to apps through their own streaming servers. Smaller brokers use
an authorised vendor.

### 2. Streaming to the app **[typical industry practice; Zerodha publicly confirms WebSocket ticker]**
```
exchange multicast → feed handlers (decode, normalise) → in-memory last-tick cache + pub/sub
→ WebSocket servers (binary packets; modes: LTP / quote / full with 5-level depth)
→ app subscribes to instruments in view → UI throttles redraws (e.g. ≤ 4–10 per second)
candles: tick → 1-minute bars aggregated server-side → stored in time-series DB → higher timeframes resampled
```
Public broker APIs follow the same pattern. Kite Connect's WebSocket streams ticks in LTP/quote/full
modes (full includes 5-level depth). Live data and historical candles are part of the **paid Connect**
tier (₹500/month per app), not the free Personal tier (Zerodha, Apr 2025). Upstox and Dhan publish
similar APIs (check current terms).

### 3. Charts and indicators
| Broker (public info, Dec 2026) | Charting |
|---|---|
| Zerodha (Kite) | **TradingView** and **ChartIQ** chart options in Kite (both public options in the app) |
| Upstox | In-app charts; a dedicated **Upstox × TradingView** desktop platform (tv.upstox.com) |
| Dhan | Used TradingView's library from launch (2021); built its own **TradingCharts**; also offers trading from TradingView at tv.dhan.co |
| Groww | In-house charts (Groww Charts / terminal) |
| Angel One | In-app charts (ChartIQ/TradingView-type libraries) **[inferred]** |
- **[Fact]** TradingView licenses its **Charting Library** / **Advanced Charts** to brokers. The broker
  supplies data through a datafeed adapter; indicators (≈100+) are calculated client-side on
  that data. Some brokers are also integrated **inside TradingView.com** as brokers (trading from
  TradingView charts).
- Indicators are calculated **in the client** (browser/app) from candle history plus live ticks.
  Server-side calculations are used for scanners/alerts **[typical practice]**.
- Indicator formulas are the standard ones ([05-technical-analysis](../05-technical-analysis/)).
  Results can differ slightly between platforms (candle building, session times, adjustment for
  corporate actions).

### 4. Fundamentals and reference data
| Data | Original source | Typical path to the app |
|---|---|---|
| Quarterly/annual financials | Company filings to NSE/BSE (**XBRL** + PDFs); annual reports | Data vendor (Indian vendors such as CMOTS, Capitaline/Accord, Dion, ACE Equity; global ones such as Morningstar, Refinitiv/LSEG, S&P) → normalised ratios **[inferred: vendor per broker not public]** |
| Shareholding pattern, pledges | Quarterly exchange filings | Vendor or direct XBRL parsing |
| Corporate actions | Exchange announcements, depository data | Exchange feeds + vendor |
| MF NAV, scheme data | AMFI daily NAV file, AMC factsheets | AMFI + vendor |
| News | Exchange announcements (free) + licensed news wires | Vendor/news APIs |
| Analyst estimates | Commercial vendors | Licensed (few discount brokers show them) |
Ratios shown (P/E, P/B, ROE, ROCE, debt/equity, etc.) are calculated by the vendor or broker from
these inputs. Definitions vary (TTM vs FY, standalone vs consolidated), which is why numbers differ
between apps ([key ratios](../03-fundamental-analysis/key-ratios.md)).

## Flows / rules / examples (INR)
**Why the same P/E differs**: price ₹1,500. App A uses consolidated TTM EPS ₹60 → P/E 25.0. App B
uses standalone FY EPS ₹55 → P/E 27.3. Both are "correct". Retcom must store and show the basis
([data inputs catalogue](../20-recommendation-playbooks/data-inputs-catalogue.md)).

## Relevance for Retcom
- **Licensing**: displaying real-time NSE data to users needs an exchange licence or a licensed
  vendor/broker API under its terms. Personal use of one's own broker API data is different from
  **redistribution** to app users. Check the API's terms before showing live prices to others.
- For charts, the TradingView Charting Library (licensed, free for qualifying public web apps) or an
  open-source library (e.g. TradingView's *lightweight-charts*, Apache-2.0) avoids building charting.
  Data licences are still needed.
- Fundamentals: start from exchange XBRL filings (free, official) and keep the **basis**
  (consolidated/standalone, TTM/FY) in the data model.

## Sources
- NSE — Real-time data subscription and tariffs: https://www.nseindia.com/static/market-data/real-time-data-subscription ; Real-time tariff (domestic, Apr 2025): https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Real_Time_Tariff_Domestic_01042025_.pdf
- NSE — Non-display policy: https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Non_Display_Policy.pdf ; authorised real-time vendors: https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Authorized_Realtime_Data_Vendors.pdf
- Zerodha — Free personal APIs from Kite Connect (Apr 2025): https://zerodha.com/z-connect/updates/free-personal-apis-from-kite-connect ; Kite Connect: https://zerodha.com/products/api
- Upstox × TradingView: https://upstox.com/tradingview-chart/
- Dhan — TradingView: https://dhan.co/tradingview/ ; Dhan TradingCharts (report): https://www.multibagg.ai/market-pulse/articles/tradingcharts-indian-trading-tools-dhan-cmwxx3ynq00022wllfj2befki
- TradingView — Charting libraries: https://www.tradingview.com/charting-library-docs/ ; lightweight-charts (GitHub): https://github.com/tradingview/lightweight-charts
