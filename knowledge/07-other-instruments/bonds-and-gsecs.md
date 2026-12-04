# Bonds, G-Secs and Fixed Income

## Summary
A **bond** is a loan to an issuer that pays **coupons** and returns **face value** at maturity.
In India the main types are **Government securities (G-secs)** — dated securities, **T-bills**
(91/182/364 days), **State Development Loans (SDLs)** — plus **corporate bonds**, PSU bonds,
tax-free bonds, and (until issuance stopped in 2024) **Sovereign Gold Bonds**. Individuals can
buy G-secs directly via **RBI Retail Direct**, NSE goBID/BSE Direct, or via debt mutual funds
and bond platforms. **Bond prices move opposite to yields**; **duration** measures sensitivity;
**credit ratings** measure default risk. The **10-year G-sec yield** is the key benchmark for
valuation of everything (see [valuation](../03-fundamental-analysis/valuation-methods.md)).

## Detailed explanation
| Instrument | Issuer | Tenor | Notes |
|---|---|---|---|
| T-bills | Central govt (via RBI auctions) | 91/182/364 days | Zero-coupon (issued at discount) |
| Dated G-secs | Central govt | 2–40 years | Semi-annual coupons; benchmark 10-year |
| SDLs | State govts | 1–30 years | Slightly higher yield than G-secs |
| Floating rate bonds (incl. RBI FRSB) | Govt | 7 years | Coupon resets |
| Corporate bonds / NCDs | Companies, NBFCs | 1–10+ years | Credit risk; ratings by CRISIL, ICRA, CARE, India Ratings etc. |
| Tax-free bonds | PSUs (old issues) | 10–20 years | Trade on exchange |
| Sovereign Gold Bonds (SGB) | Govt (RBI) | 8 years, exit after 5 | 2.5% interest + gold price; **no new issues since Feb 2024**; existing bonds continue, premature redemption windows announced by RBI |
| Bharat Bond ETFs | PSU bond index | Target maturity | Via exchange |

- **[Fact]** **Money-market instruments** (≤ 1 year): T-bills; **commercial paper (CP)**,
  unsecured short-term notes of companies/NBFCs (7 days–1 year, discount instruments, rated);
  **certificates of deposit (CD)**, issued by banks (7 days–1 year) and FIs (1–3 years);
  **TREPS** (tri-party repo on CCIL) — the main overnight market used by liquid and overnight
  funds. Retail investors reach these through liquid, overnight and money-market funds.
- **[Fact]** **Credit spread** = corporate bond yield − G-sec yield of the same maturity; it
  widens when default fear rises (2018 IL&FS: CP spreads of NBFCs jumped — see
  [IL&FS](../06-crises-and-cycles/ilfs-2018.md)). **Secured** NCDs are backed by assets;
  **unsecured** ones rank lower in default. Convertible bonds can turn into equity;
  zero-coupon bonds pay nothing until maturity (issued at a discount).
- **[Fact]** India's G-secs entered **JP Morgan GBI-EM index** from June 2024 (phased) — foreign inflows.
- **[Fact]** Taxation **[Changes often]**: interest at slab rate; listed bonds' LTCG 12.5% after
  12 months; SGB redemption at maturity is tax-free for individuals.

## Formulas / examples (INR)
```
price = Σ_{t=1..n} (C/f) / (1 + y/f)^t + F / (1 + y/f)^n     # f = coupons per year (2 for G-secs)
YTM y: solve price(y) = market_price  (numeric root-finding)
current_yield = annual_coupon / clean_price
accrued_interest = coupon_per_period × days_since_last_coupon / days_in_period   (G-secs: 30/360)
dirty_price = clean_price + accrued_interest
Macaulay duration D = Σ t × PV(CF_t) / price   (in years, t in years)
modified duration D* = D / (1 + y/f)
%Δprice ≈ −D* × Δy + ½ × convexity × Δy²
T-bill yield = (F − P) / P × 365 / days × 100
credit_spread = corporate_yield − G-sec yield (same maturity)
```
Example: 10-year G-sec, 7% coupon (semi-annual), YTM 6.5% → price ≈ **₹103.63** per ₹100.
Modified duration ≈ 7.1 → if yields rise 50 bp, price falls ≈ **3.6%**.
T-bill: 91-day bought at ₹98.50 → yield = 1.5/98.5 × 365/91 = **6.11%**.

## How to use it in trading/investing
- **[Strategy]** Rate-cycle positioning: long duration when rates are expected to fall; short
  duration/floaters when rising (e.g., during the Oct–Dec 2026 hiking phase, see [RBI](../02-official-sources/rbi-and-macro.md)).
- The 10Y yield feeds equity valuation (earnings yield gap, cost of equity).
- Corporate bonds: check rating, rating outlook, issuer leverage, liquidity (many bonds rarely trade).

## Common mistakes
- Chasing high-yield NCDs of weak NBFCs (2018–20 defaults).
- Ignoring reinvestment and liquidity risk.
- Confusing coupon with yield.

## Sources
- RBI Retail Direct: https://rbiretaildirect.org.in/
- RBI — Sovereign Gold Bond scheme page: https://rbi.org.in/Scripts/BS_SwarnaBharat.aspx
- Business Today — Why no new SGBs (Jul 2025): https://www.businesstoday.in/personal-finance/investment/story/why-no-new-sovereign-gold-bonds-govt-breaks-silence-on-pause-amid-soaring-gold-prices-485991-2025-07-23
- CCIL — G-sec market data and yield curves: https://www.ccilindia.com/
- NSE — Debt market (RFQ, goBID): https://www.nseindia.com/market-data/debt-market-reporting-rfq
- Fabozzi, F. *Bond Markets, Analysis, and Strategies* (textbook for formulas)
- FIMMDA — Valuation conventions: https://www.fimmda.org/
- RBI — Master Directions on commercial paper and certificates of deposit: https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx
- CCIL — TREPS: https://www.ccilindia.com/
