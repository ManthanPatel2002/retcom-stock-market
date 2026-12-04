# Other Key Asian Markets: Taiwan, Singapore, ASEAN, GIFT City

## Summary
Beyond Japan, Korea and China, the Asian markets that most affect Indian trading are
**Taiwan** (TWSE; **TAIEX**, dominated by **TSMC**), **Singapore** (SGX; **Straits Times
Index**; historically home of **SGX Nifty**), the ASEAN markets (**Indonesia** IDX, **Thailand**
SET, **Malaysia** Bursa, **Philippines**, **Vietnam**), **Australia** (ASX, opens first in the
Asian day), and India's own offshore hub **GIFT City (NSE IX)**, where **GIFT Nifty** futures
replaced SGX Nifty on **3 July 2023**. These markets open **before** NSE (Australia ~04:30–05:30
IST, Taiwan 06:30 IST), so their moves plus GIFT Nifty indicate how Nifty may open. The
**1997 Asian financial crisis** — which started in Thailand — is the region's defining crash.

## Detailed explanation

### Market table **[Changes often]**
| Market | Exchange / index | Local hours | IST | Regulator | Notes |
|---|---|---|---|---|---|
| Taiwan | TWSE / TAIEX | 09:00–13:30 | 06:30–11:00 | FSC (Taiwan) | ±10% limit; TSMC ~30–40% of TAIEX; chip cycle proxy |
| Singapore | SGX / STI | 09:00–17:00 | 06:30–14:30 | MAS | No lunch break since 2011; SGX hosts Asian derivatives |
| Hong Kong | see [China & HK](china-hong-kong-markets.md) | | | | |
| Australia | ASX / S&P/ASX 200 | 10:00–16:00 AEST/AEDT | 05:30–11:30 (AEST) / 04:30–10:30 (AEDT) | ASIC | Commodity-heavy (BHP, Rio) |
| Indonesia | IDX / JCI | 09:00–15:49 WIB | 07:30–14:19 | OJK | Commodity exporter |
| Thailand | SET / SET Index | 10:00–16:30 | 08:30–15:00 | SEC Thailand | Origin of 1997 crisis |
| Malaysia | Bursa / FBM KLCI | 09:00–17:00 | 06:30–14:30 | SC Malaysia | 1998 capital controls |
| Vietnam | HOSE / VN-Index | 09:00–15:00 | 07:30–13:30 | SSC | ±7% limit; frontier→EM upgrade (FTSE 2026 **[Uncertain]**) |
| India offshore | NSE IX (GIFT City) / GIFT Nifty | **From 2 Nov 2026**: pre-open ~05:00, S1 **05:15–15:40** (pre-close to 15:55), S2 **16:05–02:45** IST (~23.5 h/day). Before: S1 06:30–15:40, S2 16:35–02:45 | — | IFSCA | US-dollar contracts; Nifty, Bank Nifty, Fin Nifty, Nifty IT |

### History highlights
| Year | Event | Effect |
|---|---|---|
| 1990 | Taiwan bubble bursts | TAIEX −80% (Feb–Oct 1990) |
| **1997–98** | **Asian financial crisis** — Thai baht float (2 Jul 1997) → Indonesia, Korea, Malaysia | Currencies −40–80%; Indonesia's Suharto falls; IMF programmes; India relatively insulated by capital controls |
| 2000 | SGX Nifty launched | Offshore Nifty trading |
| 2003 | SARS | Short-lived Asian fall |
| 2013 | **Taper tantrum** — "Fragile Five" (India, Indonesia, Brazil, Turkey, S. Africa) | INR −20% May–Aug 2013 |
| 2018 | NSE–SGX dispute; NSE stops licensing data | Leads to GIFT City solution |
| 3 Jul 2023 | **GIFT Nifty** full launch; SGX Nifty ends | Pre-market indicator now from GIFT City |
| 2023–26 | AI boom: TSMC, Taiwan & Korea rally | Taiwan/Korea lead global chip cycle |

## Formulas / examples (INR)
```
gift_gap_signal = GIFT_Nifty_price_at_09:00_IST / Nifty_prev_close − 1
expected_open ≈ Nifty_prev_close × (1 + gift_gap_signal − fair_basis)        # adjust for futures premium
fair_basis ≈ (r − q) × days_to_expiry / 365
```
Example: Nifty closed 24,000; GIFT Nifty (near month, 10 days to expiry) at 24,180 at 08:45 IST;
r − q ≈ 5% → fair basis ≈ 24,000 × 0.05 × 10/365 ≈ 33 points → implied gap ≈ 180 − 33 = **+147
points (+0.6%)**.

## How to use it in trading/investing
- **[Strategy]** Pre-open feature set for NSE: GIFT Nifty gap, Nikkei, KOSPI, TAIEX, Hang
  Seng, ASX moves, USD/INR NDF — all available before 09:00 IST.
- **[Strategy]** TSMC monthly sales (10th of each month) and Korean export data (1st of
  month, 20-day data) are early signals of the global tech cycle.

## Common mistakes
- Reading GIFT Nifty level without removing the futures premium.
- Ignoring Australian daylight saving (opposite season to Europe/US).

## Sources
- NSE IX — GIFT Nifty: https://www.nseix.com/
- Business Today — GIFT Nifty trading hours (July 2023): https://www.businesstoday.in/markets/market-commentary/story/gift-nifty-trading-hours-and-other-things-you-should-know-387885-2023-07-03
- Free Press Journal — GIFT Nifty hours extended (Nov 2026): https://www.freepressjournal.in/business/gift-nifty-trading-hours-extended-from-nov-2-as-nseix-introduces-235-hour-operations
- Goodreturns — GIFT Nifty hours extended to 23.5 hours, morning session 5:15 AM (Nov 2026): https://www.goodreturns.in/news/gift-nifty-trading-hours-extended-to-23-5-hours-nseix-morning-session-now-opens-at-5-15-am-1544997.html
- Wikipedia — GIFT Nifty: https://en.wikipedia.org/wiki/GIFT_Nifty
- TWSE — Trading hours: https://www.twse.com.tw/en/
- SGX — Trading hours: https://www.sgx.com/securities/trading
- ASX — Trading hours: https://www.asx.com.au/markets/market-resources/trading-hours-calendar
- Wikipedia — 1997 Asian financial crisis: https://en.wikipedia.org/wiki/1997_Asian_financial_crisis
