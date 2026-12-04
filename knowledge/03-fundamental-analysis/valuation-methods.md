# Valuation Methods

## Summary
Valuation estimates what a business is worth (**intrinsic value**) and compares it with
price. Main approaches: **absolute** (DCF — discounted cash flow, DDM — dividend discount,
residual income), **relative** (multiples vs peers/history: P/E, EV/EBITDA, P/B),
and **asset-based** (book/liquidation/sum-of-the-parts). A **margin of safety** (buying well
below estimated value) protects against estimation errors. All valuations are
**[Opinion]** — they depend on assumptions.

## Detailed explanation and formulas (INR examples inline)

### 1. Discounted Cash Flow (FCFF DCF)
Steps:
1. Forecast free cash flow to firm for N years (5–10).
2. Compute a **terminal value** at year N.
3. Discount all at **WACC**; sum = **enterprise value**.
4. Equity value = EV − net debt − minority interest + non-operating assets.
5. Per-share value = equity value ÷ diluted shares.

```
FCFF_t = EBIT_t * (1 − tax) + D&A_t − capex_t − ΔNWC_t
FCFE_t = FCFF_t − interest_t*(1 − tax) + net_borrowing_t           (discount at cost of equity)

cost_of_equity (CAPM) Ke = Rf + β × ERP          # India: Rf = 10Y G-sec (~6.3–7%), ERP ≈ 6–8% [Opinion]
after_tax_cost_of_debt Kd = pre_tax_rate × (1 − tax)
WACC = E/(D+E) × Ke + D/(D+E) × Kd              # E, D at market values

TV_N (Gordon growth) = FCFF_{N+1} / (WACC − g) = FCFF_N × (1+g) / (WACC − g)   # requires WACC > g
TV_N (exit multiple) = EBITDA_N × exit_EV_EBITDA

EV = Σ_{t=1..N} FCFF_t / (1+WACC)^t + TV_N / (1+WACC)^N
```
**Rule:** terminal growth `g` should not exceed long-term nominal GDP growth (India ~ 8–10%
nominal; many analysts use 4–6% to be conservative **[Opinion]**). If TV > ~70% of EV, the
valuation is highly assumption-sensitive.

**Example (₹ crore):** FCFF next 5 years: 100, 115, 130, 145, 160. WACC 12%, g 5%.
PV of FCFF ≈ 89.3 + 91.7 + 92.5 + 92.2 + 90.8 = **456.4**.
TV₅ = 160 × 1.05 / 0.07 = 2,400 → PV = 2,400 / 1.12⁵ = **1,361.8**.
EV = 1,818.3. Net debt 200 → equity 1,618.3. Shares 10 cr → **₹161.8/share**.

### 2. Dividend Discount Model (Gordon)
```
value = D1 / (Ke − g)    where D1 = D0 × (1+g), requires Ke > g
```
Example: D0 = ₹10, g = 6%, Ke = 12% → 10.6 / 0.06 = **₹176.7**. Suits stable dividend payers
(utilities, PSUs).

### 3. Residual income / justified P/B (for banks)
```
justified_P/B = (ROE − g) / (Ke − g)
value_per_share = BVPS × justified_P/B
```
Example: ROE 16%, g 10%, Ke 13% → (0.06 / 0.03) = **2.0× book**.

### 4. Justified P/E
```
justified_P/E (trailing) = payout × (1+g) / (Ke − g) ;  g = ROE × (1 − payout)
```

### 5. Relative valuation
- Pick 4–8 true peers (same business model, size, growth).
- Use median multiple; adjust for growth, ROCE, leverage.
```
implied_price = peer_median_PE × company_EPS_forward
z_score_PE = (current_PE − mean_PE_10y) / std_PE_10y        # vs own history
```

### 5b. Precedent transactions
- **[Fact]** Value = multiples paid in past **acquisitions** of similar companies (EV/EBITDA,
  EV/Sales, ₹ per tonne of capacity in cement, ₹ per MW in power).
```
implied_EV = median(deal_EV / deal_EBITDA) × company_EBITDA
```
- Includes a **control premium**, so it gives a takeover value, usually above trading value.
  Use it for M&A situations, open offers and SOTP of subsidiaries; deal data is sparse and
  old deals reflect old interest rates.

### 6. Graham methods **[Opinion — historical formulas]**
```
Graham number = sqrt(22.5 × EPS × BVPS)            # 22.5 = max P/E 15 × max P/B 1.5
Graham revised intrinsic value: V = EPS × (8.5 + 2g) × 4.4 / Y
   g = expected growth (% as number), Y = current AAA corporate bond yield (%)
Net-net (NCAV) per share = (current_assets − total_liabilities) / shares  → buy below 2/3 of NCAV
```
Example: EPS ₹20, BVPS ₹120 → Graham number = √(22.5 × 20 × 120) = **₹232.4**.

### 7. Sum-of-the-parts (SOTP)
For conglomerates (e.g., group holding companies): value each segment with its own method/
multiple, add listed-holding market values (with a **holding-company discount**, commonly
20–50% in India **[Opinion]**), subtract net debt.

### 8. Reverse DCF
Solve for the growth rate the current price implies; ask whether it is realistic.
```
find g such that DCF_value(g) = current_price  (numeric root-finding, e.g., bisection)
```

### 9. Discount-rate inputs for India (code-ready) **[Changes often]**
```
Rf   = 10-year G-sec yield (RBI/CCIL), as of valuation date      (e.g. ~6.5–7% in late 2026 [Uncertain — fetch live])
ERP  = mature-market ERP + India country risk premium (Damodaran publishes both, updated each January/July)
       or implied ERP for India; typical practitioner range 6–8% (INR terms) [Opinion]
β    = regression of 2–5 years of weekly stock returns on Nifty 50 / Nifty 500 returns
       adjusted β (Blume) = 0.67 × raw β + 0.33 × 1.0 ; or bottom-up: unlever peer βs, relever:
       β_L = β_U × (1 + (1 − t) × D/E)
Ke   = Rf + β × ERP   (+ small-cap/illiquidity premium 1–3% if justified, flagged as [Opinion])
Kd   = current borrowing rate (or Rf + credit spread for the company's rating) ; after-tax Kd = Kd × (1 − 25.17%)
WACC = E/V × Ke + D/V × Kd_after_tax   (market values; target capital structure if changing)
```
Example: Rf 6.6%, β 1.1, ERP 7.0% → Ke = 6.6 + 7.7 = **14.3%**. Kd 9% → after tax 6.73%.
D/V 20% → WACC = 0.8 × 14.3 + 0.2 × 6.73 = **12.8%**.

### 10. EV → equity bridge (do not forget items)
```
equity_value = EV − gross debt − lease liabilities − preference capital − minority interest (at market/fair value)
               + cash & liquid investments + non-operating assets (land bank, stakes at market value, × 0.7–0.8 holding-co discount [Opinion])
               − contingent liabilities likely to crystallise − underfunded employee obligations
per_share   = equity_value / diluted shares (incl. in-the-money ESOPs/warrants)
```

### 11. Sensitivity table (always publish a range, not a point)
Example from section 1 (EV, ₹ crore):

| WACC \ g | 4% | 5% | 6% |
|---|---|---|---|
| 11% | 1,880 | 2,131 | 2,482 |
| 12% | 1,637 | **1,818** | 2,060 |
| 13% | 1,448 | 1,584 | 1,759 |
One point on WACC alone moves EV by about −13% / +17%. One point on both WACC and g, in the
same direction for value, moves it by −20% / +37%. That is why terminal
assumptions dominate DCF. Report the range together with a reverse-DCF check.

### 12. Which method for which sector **[Strategy — practitioner convention]**
| Sector / situation | Primary | Cross-check |
|---|---|---|
| Banks, NBFCs | P/B vs sustainable ROE (justified P/B = (ROE − g)/(Ke − g)) | Residual income; P/E |
| Insurance | P/EV (embedded value), VNB multiple | P/E for general insurers |
| IT services, FMCG, pharma (stable) | P/E vs growth, DCF | EV/EBITDA, FCF yield |
| Cyclicals (metals, cement, oil & gas, chemicals) | EV/EBITDA on **mid-cycle** EBITDA; EV/tonne (cement/steel) | P/B at cycle trough |
| Capital goods / EPC | P/E + order book cover | EV/EBITDA |
| Real estate | NAV (land bank + projects) | Pre-sales multiple |
| Utilities, infrastructure, regulated | DCF / DDM; P/B vs regulated ROE | Dividend yield |
| Telecom | EV/EBITDA | EV per subscriber |
| Holding companies / conglomerates | SOTP with holding discount | — |
| Loss-making growth / platforms | EV/Sales, EV/GMV, path-to-profit DCF | Unit economics |

### 13. Multiples' mean reversion and valuation bands
```
PE_percentile = percentile of current P/E within the stock's own 10-year history (use point-in-time EPS)
band_signal   : < 20th pct "cheap vs own history", > 80th "expensive"   [Opinion — re-rating can be structural]
```
**[Fact]** Multiples revert only partly. A changed business (higher ROCE, lower leverage)
justifies a permanently higher band. Combine the band with a check on whether the fundamentals
changed.

### Margin of safety
```
margin_of_safety = (intrinsic_value − price) / intrinsic_value × 100
```
**[Strategy]** Graham/Buffett-style investors seek ≥ 25–50% for uncertain businesses.

## How to use it in trading/investing
- Use a **range** (bear/base/bull scenarios) instead of a single number.
- For screening code: compute earnings yield, FCF yield, P/E vs 10-yr median, PEG — cheap
  signals to rank candidates, then deeper DCF for shortlisted names.
- Valuation is not a timing tool; cheap stocks can stay cheap ("value trap").

## Common mistakes
- WACC ≤ g (formula explodes).
- Forecasting margins/growth far above history without reason.
- Using book value for asset-light companies (IT, FMCG) or P/E for banks only.
- Double counting cash or ignoring contingent liabilities and minority interest.

## Sources
- Damodaran, A. — Country risk premiums and ERP datasets (updated Jan/Jul): https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/ctryprem.html
- Blume, M. (1975), "Betas and their regression tendencies", *Journal of Finance* 30(3).
- CCIL / RBI — 10-year G-sec benchmark yield: https://www.ccilindia.com/
- Damodaran Online — valuation data, ERP for India: https://pages.stern.nyu.edu/~adamodar/
- Damodaran — Country risk premiums (India): https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/ctryprem.html
- Graham, B. *The Intelligent Investor* (rev. 1973), Ch. 11 & 14; Graham & Dodd, *Security Analysis* (1934)
- CFA Institute — Equity valuation curriculum: https://www.cfainstitute.org/
- Investopedia — Discounted cash flow: https://www.investopedia.com/terms/d/dcf.asp
- Investopedia — Graham number: https://www.investopedia.com/terms/g/graham-number.asp
- RBI — Government securities yields (for Rf): https://www.rbi.org.in/
