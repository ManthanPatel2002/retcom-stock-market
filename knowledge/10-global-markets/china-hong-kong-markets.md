# China and Hong Kong Stock Markets

## Summary
Mainland China has two exchanges, **Shanghai (SSE, 1990)** and **Shenzhen (SZSE, 1990)**, plus
the **Beijing Stock Exchange (2021)**. Domestic **A-shares** (in yuan) are regulated by the
**China Securities Regulatory Commission (CSRC)**; benchmarks include the **Shanghai Composite,
CSI 300, Shenzhen Component, ChiNext and STAR 50**. **Hong Kong (HKEX)** is the offshore gateway:
**Hang Seng Index**, **Hang Seng China Enterprises (H-shares)**, Hang Seng Tech; regulator
**SFC**. Since 2014/2016, **Stock Connect** links Hong Kong with Shanghai/Shenzhen. Hours:
**Mainland 09:30–11:30, 13:00–15:00 CST = 07:00–09:00, 10:30–12:30 IST**; **Hong Kong
09:30–12:00, 13:00–16:00 HKT = 07:00–09:30, 10:30–13:30 IST**. China is retail-driven, policy-
driven and has very different rules (±10% limits, T+1 no same-day selling). For India, China
matters through **commodity demand (metals), FPI allocation ("sell India, buy China" switches)
and supply chains**.

## Detailed explanation

### History
| Period | Event | Effect |
|---|---|---|
| 1891 | Shanghai Share Brokers' Association; Shanghai was Asia's top market in 1930s | Closed after 1949 revolution |
| 1891/1914 | Hong Kong exchanges; unified as SEHK in 1986 | |
| 1973–74 | Hong Kong crash | Hang Seng −91% (1973–74) |
| 1978 | Deng Xiaoping's reforms | |
| 1990 | SSE and SZSE open | |
| 1997 | Hong Kong handover; Asian crisis | Hang Seng −60% (1997–98); HKMA intervened (Aug 1998) |
| 2005–07 | Split-share reform; A-share bubble | Shanghai +500% to 6,124 (Oct 2007) |
| 2008 | GFC | Shanghai −72% |
| 2014 | Shanghai–HK Stock Connect (Nov); Shenzhen Connect (Dec 2016) | Foreign access |
| 2015 | **Margin-fuelled bubble and crash** (June–Aug): Shanghai −43% | State "national team" buying; IPO freeze |
| Jan 2016 | Circuit breaker introduced and **scrapped after 4 days** (triggered twice) | |
| 2018 | US–China trade war; A-shares into MSCI EM | |
| 2020–22 | Tech/education crackdown (Ant IPO halt Nov 2020; Didi; edtech ban) ; Zero-COVID | Hang Seng Tech −70%+; Hang Seng ~15,000 (2022) |
| 2021–24 | Property crisis (Evergrande default 2021, Country Garden 2023) | Prolonged bear market |
| Sept 2024 | **PBoC stimulus package** (rate cuts, swap facility for stock buying) | CSI 300 +25% in a week; FPIs sold India in Oct 2024 |
| 2025 | DeepSeek AI moment (Jan); Hang Seng tech rally; US tariff escalation and truce | **[as of 2025]** |

### Rules **[Changes often]**
| Item | Mainland A-shares | Hong Kong |
|---|---|---|
| Hours (local) | Call auction 09:15–09:25; 09:30–11:30, 13:00–15:00 (closing call 14:57–15:00) | Pre-open 09:00–09:30; 09:30–12:00, 13:00–16:00; closing auction to ~16:10 |
| IST (no DST) | 07:00–09:00, 10:30–12:30 | 07:00–09:30, 10:30–13:30 |
| Price limits | **±10%** main board; **±20%** STAR/ChiNext; ±5% for ST (risk-warning) stocks; ±30% BSE | **No daily limit** (volatility control mechanism per stock) |
| Settlement | **T+1, and shares bought today cannot be sold today** | T+2 |
| Lot | 100 shares | Board lot per stock |
| Short selling | Limited (margin/securities lending), restricted in stress | Allowed for designated securities |
| Foreign access | QFII/RQFII, Stock Connect (northbound daily quotas) | Open |
| Stamp duty | 0.05% on sells (halved Aug 2023) | 0.1% each side (cut from 0.13% in Nov 2023) |
| Policy | CSRC can halt IPOs, restrict selling by large holders | Linked HKD peg (7.75–7.85 per USD) |

## Formulas / examples (INR)
```
A_H_premium = (A_price_CNY / FX_CNY_HKD) / H_price_HKD − 1       # Hang Seng AH Premium index
limit_up_price = round(prev_close × 1.10, 2)                    # main board
```
Example: A-share ¥20, H-share HK$15, 1 HKD = 0.92 CNY → A in HKD = 21.74 → premium **45%**.

## How to use it in trading/investing
- **[Strategy]** China stimulus announcements → metals (Tata Steel, Hindalco, Vedanta, NMDC)
  up; FPI rotation risk for India (Oct 2024: FPIs sold ~₹94,000 cr of Indian equities **[Fact,
  approx.]** partly to buy China).
- **[Strategy]** Hang Seng/Shanghai at 07:00 IST are pre-open features for NSE.
- **[Opinion]** Policy risk is the dominant factor in China; valuations alone are a poor guide.

## Common mistakes
- Assuming foreign investors can trade A-shares like Indian shares (quotas, T+1 rule).
- Treating Chinese GDP growth as equal to shareholder returns (Shanghai index ~flat 2007–2024).

## Sources
- Shanghai Stock Exchange — Trading rules (English): https://english.sse.com.cn/
- Shenzhen Stock Exchange: https://www.szse.cn/English/
- HKEX — Trading hours: https://www.hkex.com.hk/Services/Trading-hours-and-Severe-Weather-Arrangements/Trading-Hours/Securities-Market
- HKEX — Stock Connect: https://www.hkex.com.hk/Mutual-Market/Stock-Connect
- CSRC: http://www.csrc.gov.cn/csrc_en/
- Wikipedia — 2015–16 Chinese stock market turbulence (incl. Jan 2016 circuit breaker): https://en.wikipedia.org/wiki/2015%E2%80%9316_Chinese_stock_market_turbulence
- Wikipedia — SSE Composite Index (history): https://en.wikipedia.org/wiki/SSE_Composite_Index
