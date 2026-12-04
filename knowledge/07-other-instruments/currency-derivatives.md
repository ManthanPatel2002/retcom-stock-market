# Currency Derivatives (USD-INR and others)

## Summary
Exchange-traded currency derivatives (ETCD) in India — futures and options on **USD-INR,
EUR-INR, GBP-INR, JPY-INR** and some cross-currency pairs — trade on **NSE, BSE and MSE**
under joint **RBI–SEBI** regulation. RBI's position is that INR derivatives are allowed **only
for hedging a real foreign-exchange exposure**. From **May 2024** (after a one-month deferral)
RBI enforced that participants without documented exposure could hold positions only up to
**US$100 million** across exchanges; in **October 2026** this no-documentation limit was
reportedly cut to **US$5 million**. Retail speculative volumes collapsed after 2024.
Hours: 09:00–17:00 IST. Contracts are **cash-settled in INR** using the RBI reference rate.

## Detailed explanation
| Item | Detail **[Changes often]** |
|---|---|
| Products | Futures (monthly, up to 12 months), options (European, premium in INR) |
| Lot | USD-INR futures: US$1,000 per contract |
| Tick | ₹0.0025 (0.25 paise) |
| Settlement | Cash, at RBI reference rate on expiry (2 working days before month-end last business day) |
| Margin | SPAN + ELM (USD-INR is low-volatility, so margin is a small % of notional) |
| Regulation | RBI Master Direction on risk management and inter-bank dealings (Jan 2024, effective 5 Apr → 3 May 2024); SEBI circulars implement exchange rules |
| No-proof limit | US$100 m (May 2024) → reportedly **US$5 m (Oct 2026)** across exchanges **[Uncertain — verify RBI notification]** |
| Tax | STT does not apply to currency derivatives; gains taxed as business income |

### Drivers of USD-INR
- Trade/current-account deficit, FPI flows into equities/bonds, crude oil prices, US Fed policy
  and DXY (dollar index), RBI intervention (forex reserves ~US$600–700 bn range), inflation
  differential (purchasing power parity over long run), interest-rate differential (forward premium).

## Formulas / examples (INR)
```
forward_rate (interest parity) ≈ spot × (1 + r_INR × t) / (1 + r_USD × t)
forward_premium_annual_% = (forward / spot − 1) × 365 / days × 100
futures_pnl = (exit − entry) × 1,000 × lots × direction
hedge: exporter expecting $100,000 in 3 months → sell 100 lots USD-INR futures
```
Example: spot ₹88.00, INR rate 6%, USD rate 4%, 90 days → forward ≈ 88 × (1.0148)/(1.00986)
≈ **₹88.43** (premium ≈ 2.0% p.a.). Exporter sells 100 lots at ₹88.43; if spot at expiry is
₹87.50, futures gain = 0.93 × 1,000 × 100 = **₹93,000**, offsetting the lower INR receipt.

## How to use it in trading/investing
- For Retcom: currency data is a **feature** (INR trend affects IT/pharma exporters and importers),
  not a retail trading product to suggest — retail speculation without exposure is restricted.
- Businesses (exporters/importers) can hedge with documented exposure.

## Common mistakes
- Speculating in USD-INR without underlying exposure (regulatory breach).
- Forgetting that low margin = high leverage on a "low-volatility" pair.

## Sources
- RBI — Master Direction: Risk Management and Inter-Bank Dealings (Id 12594): https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12594
- RBI — Press release on ETCD (2024): https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=57628
- Business Standard — Currency derivatives volumes decline before norms (May 2024): https://www.business-standard.com/markets/news/currency-derivatives-volumes-decline-sharply-before-norms-kick-in-124050201155_1.html
- Kotak Neo — RBI cuts exposure threshold from US$100 mn to US$5 mn (2026): https://www.kotakneo.com/news/regulations/rbi-tightens-forex-derivative-rules-and-introduces-risk-reserve/
- NSE — Currency derivatives: https://www.nseindia.com/market-data/currency-derivatives
- BSE — Currency derivatives position limits: https://bseindia.com/static/markets/currencyDerivatives/posilimit_CDS.aspx
