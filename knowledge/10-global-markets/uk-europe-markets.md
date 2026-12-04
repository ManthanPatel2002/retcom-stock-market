# UK and Europe (UK, Germany, France and the Eurozone)

## Summary
Europe has the oldest stock markets: the **Amsterdam bourse** (VOC shares, 1602) and the
**London Stock Exchange** (formal 1801; roots in 1698 coffee-house trading). Today the main
venues are the **LSE** (UK; FTSE 100), **Deutsche Börse / Xetra** (Germany; DAX), and
**Euronext** (Paris, Amsterdam, Brussels, Lisbon, Dublin, Milan, Oslo; CAC 40, AEX), plus
SIX (Switzerland) and Nasdaq Nordic. Regulators: **FCA** (UK), **BaFin** (Germany), **AMF**
(France), coordinated in the EU by **ESMA** under **MiFID II** (2018). Cash markets open
**08:00/09:00 local = 12:30–13:30 IST** and close **16:30/17:30 local = 21:00–22:00 IST**, so
Europe trades during Indian afternoon and influences the last hours of NSE trading.

## Detailed explanation

### History (last ~100 years)
| Period | Event | Effect |
|---|---|---|
| 1923 | German hyperinflation | Savings wiped out; stocks as real-asset hedge |
| 1929–32 | Depression; UK leaves gold standard (1931) | Deep falls |
| 1939–45 | WWII; German exchanges closed/controlled | Post-war rebuilding |
| 1957 | Treaty of Rome (EEC) | Integration |
| 1973–74 | Oil shock, UK secondary banking crisis | FT30 −73% (1972–74) |
| 27 Oct 1986 | **UK "Big Bang"** — electronic trading, end of fixed commissions | London becomes global hub |
| Oct 1987 | Global crash | FTSE −26% in two days |
| 16 Sep 1992 | **Black Wednesday** — GBP exits ERM | Soros profit (see [macro investors](../04-legendary-investors/global-macro-contrarian-index.md)) |
| 1999–2002 | Euro launch; dot-com bust; Germany's Neuer Markt collapses | DAX −73% (2000–03) |
| 2000 | Euronext formed (Paris, Amsterdam, Brussels) | |
| 2008–09 | GFC; UK bank nationalisations (RBS, Lloyds) | FTSE −48% |
| 2010–12 | **Eurozone debt crisis** (Greece, Ireland, Portugal, Spain, Italy) | ECB "whatever it takes" (Draghi, July 2012) |
| 2016 | **Brexit referendum** (23 June) | GBP −8% in a day; FTSE 250 fell sharply |
| 2020 | COVID crash | −35–40% |
| 2022 | Russia–Ukraine war; energy crisis; UK gilt crisis (Sept–Oct, LDI funds) | ECB hikes from −0.5% |
| 2024–25 | DAX, FTSE 100 record highs; European defence stocks rally (2025) | **[as of 2025]** |

### Exchanges, indices, hours (IST)
| Market | Exchange | Index | Local hours | IST (EU winter / summer) |
|---|---|---|---|---|
| UK | LSE | FTSE 100, FTSE 250 | 08:00–16:30 GMT/BST | 13:30–22:00 / 12:30–21:00 |
| Germany | Xetra (Deutsche Börse) | DAX 40 (total-return index), MDAX | 09:00–17:30 CET/CEST | 13:30–22:00 / 12:30–21:00 |
| France | Euronext Paris | CAC 40 | 09:00–17:30 | 13:30–22:00 / 12:30–21:00 |
| Eurozone | — | Euro Stoxx 50, Stoxx Europe 600 | | |
| Netherlands | Euronext Amsterdam | AEX | 09:00–17:30 | as above |
| Switzerland | SIX | SMI | 09:00–17:30 | as above |
(EU summer time: last Sunday of March → last Sunday of October.)

### Key rules **[Changes often]**
- **MiFID II / MiFIR** (2018): best execution, research unbundling, transparency; UK diverges post-Brexit.
- **Short selling**: EU SSR — net short positions ≥ 0.1% notified to regulator, ≥ 0.5% public.
- **Settlement**: T+2 (EU/UK plan to move to **T+1 on 11 Oct 2027**).
- **Taxes**: UK stamp duty reserve tax 0.5% on purchases of UK shares; French FTT 0.3% (raised
  to 0.4% from 2025 **[Uncertain]**) on large French stocks; Italian FTT.
- **Volatility interruptions** per stock (no market-wide circuit breaker like India's).
- **DAX is a total-return index** (dividends reinvested) — not comparable directly with FTSE/CAC price indices.

## Formulas / examples (INR)
```
IST_open_LSE = 08:00 + (05:30 if GMT else 04:30)
total_return_index_t = TR_{t−1} × (P_t + D_t) / P_{t−1}      # DAX style
```
Example: FTSE 100 falls 2% at 13:30 IST on bad UK data; Nifty often reacts in the final
2 hours (especially stocks with UK exposure: Tata Motors/JLR, Tata Steel UK, Infosys/TCS UK clients).

## How to use it in trading/investing
- **[Strategy]** European open (12:30/13:30 IST) is an intraday regime feature for NSE
  afternoon moves; Euro Stoxx 50 futures direction as input.
- **[Strategy]** Indian companies with European revenue (JLR ~ UK/EU, IT services, auto
  components) react to EUR/GBP moves and EU demand data.

## Common mistakes
- Comparing DAX (total return) with price indices.
- Ignoring daylight-saving differences between US and EU (2–3 weeks each year differ).

## Sources
- London Stock Exchange — History: https://www.londonstockexchange.com/discover/lseg/our-history
- Deutsche Börse — Xetra trading hours: https://www.xetra.com/xetra-en/trading/trading-calendar-and-trading-hours
- Euronext — Trading hours: https://www.euronext.com/en/trade/trading-hours-holidays
- ESMA — MiFID II: https://www.esma.europa.eu/publications-and-data/interactive-single-rulebook/mifid-ii
- ESMA — Short selling regulation: https://www.esma.europa.eu/esmas-activities/markets-and-infrastructure/short-selling
- Wikipedia — Black Wednesday (1992): https://en.wikipedia.org/wiki/Black_Wednesday
- ECB — Draghi "whatever it takes" speech (26 July 2012): https://www.ecb.europa.eu/press/key/date/2012/html/sp120726.en.html
- Bank of England — 2022 LDI episode: https://www.bankofengland.co.uk/financial-stability-report/2022/december-2022
- European Commission — T+1 settlement proposal: https://finance.ec.europa.eu/
