# Circuit Limits, Price Bands and Surveillance (ASM/GSM/ESM)

## Summary
India uses three layers of price control: (1) **index-based market-wide circuit breakers**
(10%/15%/20% moves halt all equity and equity-derivative trading on all exchanges),
(2) **stock price bands** (2%, 5%, 10%, 20% — no trades allowed beyond the band in a day)
and, for F&O stocks, **dynamic price bands** (start at ±10% and flex/slide during the day),
and (3) **surveillance frameworks** (ASM, GSM, ESM, F&O ban) that raise margins, cut price
bands, force trade-for-trade settlement or restrict trading for unusual stocks.
Rules in this file were **verified against NSE's own circulars and FAQs** (Oct 2013,
Aug & Nov 2024, Oct 2024, May–Aug 2026 versions) — see Sources.

## Detailed explanation

### 1. Market-wide circuit breakers (MWCB) — verified (NSE circular NSE/CMTR/24709, 11 Oct 2013)
- **[Fact]** Levels at **10%, 15% and 20%** of the **previous trading day's closing value**,
  rounded to the nearest tick. NSE's circular bases the levels on **Nifty**; the breach of
  either **Nifty 50 or Sensex**, whichever is earlier, halts trading in all equity and equity
  derivative markets nationwide (SEBI 2001 circular).
- **[Fact]** All outstanding orders are **cancelled** at the halt. Trading resumes with a
  **15-minute pre-open call auction** (the halt length from SEBI's 2001 rules was reduced
  by 15 minutes to make room for it):

| Trigger | Time of breach | Halt | Pre-open after halt |
|---|---|---|---|
| 10% | before 13:00 | 45 min | 15 min |
| 10% | 13:00 up to 14:30 | 15 min | 15 min |
| 10% | at or after 14:30 | no halt | — |
| 15% | before 13:00 | 1 hr 45 min | 15 min |
| 15% | 13:00 to before 14:00 | 45 min | 15 min |
| 15% | at or after 14:00 | market closed for the day | — |
| 20% | any time | market closed for the day | — |

- **[Fact]** Recent triggers: lower 10% on **13 Mar 2020** and **23 Mar 2020** (COVID);
  upper circuit on **18 May 2009** (election result); Jan 2008 and 17 May 2004 events.

### 2. Stock price bands (non-F&O stocks)
- **[Fact]** Bands of **2%, 5%, 10% or 20%** either way of the previous close, set by
  exchanges (by volatility, surveillance status etc.). Index ETFs/derivative stocks have no
  fixed band (dynamic bands instead).
- **[Fact]** "Upper circuit" = frozen at the maximum price with only buyers left;
  "lower circuit" = only sellers. Orders outside the band are rejected.
- **[Fact]** Securities on IPO listing/relisting day trade after a special pre-open price
  discovery session; the band applicable afterwards depends on issue size
  **[Changes often]** — check the exchange's listing-day circular.

### 3. Dynamic price bands (F&O stocks) — verified (NSE/FAOP/63405, 14 Aug 2024; NSE/FAOP/64995, 8 Nov 2024)
- **[Fact]** Start of day: band **±10%** of base price (operating range).
- **[Fact]** **Flex trigger**: last trade at **≥ 9.90%** from base (then ≥ 14.90% etc.) and an
  objective liquidity criterion — **50 trades by 10 different client codes (UCCs) and
  3 trading members on each side** (NSE/FAOP/62241, May 2024). The trigger can come from the
  cash market **or** the near-month futures on **any** exchange; the flex applies to the
  stock and all its futures at the end of the **cooling-off period**.
- **[Fact]** **Flex size**: first two flexes **5% each**, next two **3% each**, later flexes
  **2% each**. So a one-way move can reach ±15%, ±20%, ±23%, ±26%, ±28%, ±30% …
- **[Fact]** **Cooling-off** for the first two flexes: **15 minutes**, or **5 minutes** if the
  trigger happens in the last half hour of trading. Cooling-off for later flexes
  **[Uncertain — the text is cut off in the NSE PDF; brokers quote 30 and 60 minutes]**.
- **[Fact]** **Sliding band (from 18 Nov 2024)**: when one side flexes, the other side moves by
  the same amount, so the band **slides** instead of widening. Example from NSE: base ₹100,
  band ₹90–110; upward flex → **₹95–115** (old rule: ₹90–115). Pending limit orders outside
  the new band are **cancelled** (untriggered stop-loss orders are not).
- **[Fact]** If, during cooling-off, price reverses through the **mid-point** of the current
  band (and meets the liquidity criterion there), the pending flex is **aborted**.
- **[Fact]** During cooling-off in the underlying, stock **options** get a temporary
  floor/ceiling on their limit-price-protection (LPP) range in the direction of the trend.

### 4. Surveillance frameworks — verified (NSE FAQs: ASM v1.2 Aug 2026, GSM v1.1 Jun 2026 + NSE/SURV/74254 May 2026, ESM Oct 2024)

#### 4a. Long-term ASM (non-derivative stocks)
- **[Fact]** Shortlisting uses seven criteria built from high-low and close-to-close
  variation (adjusted for beta × Nifty variation), client concentration, P/E, market cap,
  delivery and non-promoter holding. Examples:
  - Close-to-close variation in a month > 25% + β × Nifty variation **and** P/E negative or
    > 2× Nifty P/E **and** mcap < ₹500 cr.
  - Criterion 7: stocks in ±10/5/2% bands with 365-day close-to-close variation
    ≥ 200% + β×Nifty, high-low ≥ 300% + β×Nifty, mcap > ₹1,000 cr and top-25 client
    concentration ≥ 25% → placed **directly in Stage IV for at least 90 calendar days**.
  - Beta adjustment applies only when the index variation is positive.
- **[Fact]** Excluded: stocks already in GSM, trade-for-trade, ESM, or ASM-IBC.

| Stage | Entry condition (after Stage I) | Action (from T+3) |
|---|---|---|
| I | Meets shortlisting criteria | Margin **100%** |
| II | In Stage I and, on 5 consecutive days, close-to-close variation ≥ 25% + β×Nifty **and** top-25 clients ≥ 30% of combined NSE+BSE volume (last 30 days) | Price band cut to **next lower level** + 100% margin |
| III | Same conditions while in Stage II | **Further** band cut + 100% margin |
| IV | Same conditions while in Stage III | **Gross settlement (trade-for-trade)**, 100% margin, **5% band** |

- **[Fact]** Minimum stay 90 calendar days, then **weekly** stage-wise review; exit one stage
  at a time (IV → III → II → I → out).

#### 4b. Long-term ASM on F&O stocks (since Aug 2024)
| Stage | Action (from T+3) |
|---|---|
| I | Margin 50% (or existing, if higher) on F&O; **100%** on the cash stock |
| II | **MWPL cut to 75%** + 100% margin on cash and F&O |
| III | **MWPL cut to 50%** + 100% margin |
| IV | MWPL kept at 50%, 100% margin, **no fresh F&O contracts from T+1**; after existing contracts expire: gross settlement and ±5% band in the cash stock |
Stage I shortlisting includes 3-month high-low variation > 150% + β×Nifty (plus other criteria).

#### 4c. Short-term ASM
- **[Fact]** Stage I: close-to-close ≥ ±25% + β×Nifty in 5 days (or ≥ ±40% in 15 days)
  **and** top-25 client concentration ≥ 30%; **or** one-month high-low > 75% with average
  unique PANs < 100 (mcap ₹100–500 cr) / < 200 (mcap > ₹500 cr). Action: company asked for
  clarification; margin **50%** (or existing if higher, cap 100%).
- **[Fact]** Stage II (further ≥ 25% + β×Nifty moves with concentration): margin **100%**.
- **[Fact]** Minimum stay 5/15 trading days; review from day 6/16.

#### 4d. GSM (Graded Surveillance Measure) — stocks whose price is not backed by fundamentals
- **[Fact]** Reviewed **quarterly** (mainboard) using latest results. Criteria (mainboard):
  - **I**: net worth ≤ ₹10 cr **and** net fixed assets ≤ ₹25 cr **and** P/E > 2× Nifty 500 P/E or negative; **or**
  - **II**: average full mcap < ₹25 cr **and** P/E > 2× Nifty 500 P/E; or, for negative P/E,
    P/B > 2× Nifty 500 P/B or negative.
  - SME has lower thresholds (net worth ≤ ₹5 cr, net fixed assets ≤ ₹10 cr, mcap < ₹10 cr).
- **[Fact]** Exclusions (revised **15 May 2026**, effective from the 19 Jun 2026 review):
  stocks with derivatives, **Nifty 500 / BSE 500** constituents, IPOs listed in the last year,
  suspended stocks, stocks awaiting price discovery. Old exclusions for >10% institutional
  holding, 3-year dividend payers and recent merger/demerger listings were **removed**.
- **[Fact]** Stages reduced from 6 to **4** (plus Stage 0 on shortlisting):

| Stage | Action |
|---|---|
| 0 | Shortlisted, monitored |
| I | Margin **100%**, price band **5% or lower** |
| II | **Trade-for-trade**, band ≤ 5%, buyers deposit **Additional Surveillance Deposit (ASD) = 50%** of trade value (cash only) |
| III | Trade-for-trade, band ≤ 5%, trading only **once a week** (Monday / first trading day), ASD **100%** |
| IV | As Stage III **and no upward price movement** allowed |
- **[Fact]** Monthly review can move stocks down stages sequentially.

#### 4e. ESM (Enhanced Surveillance Measure) — micro/small caps
- **[Fact]** Applies to mainboard and SME stocks with **mcap < ₹1,000 cr**. Stage I if
  high-low variation (3/6/12 months) ≥ 1 standard deviation and > 75% / 100% / 150%, **or**
  close-to-close variation ≥ 1 s.d. and > 50% / 75% / 100%.
- **[Fact]** Stage I: margin **100%** (from T+2), trade-for-trade, band **5%** (or 2% if already 2%).
- **[Fact]** Stage II (close-to-close ≥ +15% in 5 days or ≥ +30% in a month): trade-for-trade,
  **2% band**, 100% margin, trading only through **periodic call auction**.
- **[Fact]** Minimum 90 calendar days; Stage II minimum 1 month; weekly review.

#### 4f. F&O ban
- **[Fact]** Stock enters ban when open interest exceeds **95% of MWPL**; during ban only
  trades that reduce (delta-based) OI by day end are allowed; it leaves when OI falls below
  **80%** of MWPL. MWPL from Oct 2025 = lower of 15% of free float or 65 × average daily
  delivery value (see [F&O rules](fo-rules.md)).

## Formulas / examples (INR)

**Stock circuit limits**
```
upper = round_to_tick(prev_close * (1 + band_pct/100))
lower = round_to_tick(prev_close * (1 - band_pct/100))
```
Example: prev close ₹436.40, 5% band → upper ≈ ₹458.20, lower ≈ ₹414.60.
**[Uncertain]** exact rounding direction — store the exchange-published band file instead of computing.

**MWCB levels (Nifty prev close 24,000)**
```
for p in (0.10, 0.15, 0.20):
    up_p, down_p = round_to_tick(prev_close*(1±p))
→ 10%: 26,400 / 21,600 ; 15%: 27,600 / 20,400 ; 20%: 28,800 / 19,200
halt_minutes(level, t): table in section 1 (return "closed" for 15% after 14:00 and 20%)
```

**Dynamic band flex sequence (code-ready)**
```
FLEX_STEPS = [5, 5, 3, 3, 2, 2, 2, ...]   # % of base price per flex
def next_band(lower, upper, direction, step_pct, base):
    shift = base * step_pct / 100
    return (lower + shift, upper + shift) if direction == "up" else (lower - shift, upper - shift)  # sliding
```
Example: base ₹100: ₹90–110 → up flex → ₹95–115 → up flex → ₹100–120 → up flex (3%) → ₹103–123.

**Surveillance concentration / variation metrics**
```
close_to_close_var(n) = close_t / close_{t−n} − 1        (adjusted prices)
high_low_var(n)       = max(high, n) / min(low, n) − 1
beta_adjusted_threshold = base_pct + beta * max(nifty_var(n), 0)    # beta term only for positive index moves
top25_concentration = Σ volume of top-25 clients / total volume   (exchange-only data)
```

**F&O ban check**
```
oi_utilisation = futeq_OI / MWPL ; ban = oi_utilisation > 0.95 ; exit_ban = oi_utilisation < 0.80
```

## How to use it in trading/investing
- **[Strategy]** Exclude ASM (long-term Stage II+), all GSM stages ≥ I, ESM and F&O-ban stocks
  from automated buy suggestions; flag Stage I ASM as "high risk".
- **[Strategy]** Stops cannot execute in a frozen lower-circuit stock — reduce size in
  stocks with tight (2%/5%) bands; gaps through stops are common.
- Load the daily NSE files (price bands, ASM/GSM/ESM lists with stage codes) — never
  recompute exchange decisions; we cannot see client-concentration data.
- Index strategies: on an MWCB day, all orders are cancelled — re-place stops after resumption.

## Common mistakes
- Assuming F&O stocks have a fixed 20% circuit (they use dynamic sliding bands).
- Trusting backtest fills at lower-circuit prices that were not tradeable.
- Buying "upper circuit" small caps that then enter ASM/GSM and lock up.
- Forgetting that GSM Stage II+ buyers must deposit 50–100% extra cash (ASD).

## Sources
- NSE circular NSE/CMTR/24709 (11 Oct 2013) — Index based market-wide circuit filter: https://nsearchives.nseindia.com/content/circulars/CMTR24709.pdf
- SEBI circular — Index based market wide circuit breaker (28 Jun 2001): https://www.sebi.gov.in/legal/circulars/jun-2001/index-based-market-wide-circuit-breaker-in-compulsory-rolling-settlement_17986.html
- NSE circular NSE/FAOP/63405 (14 Aug 2024) — Relaxing dynamic price bands: https://nsearchives.nseindia.com/content/circulars/FAOP63405.pdf
- NSE circular NSE/FAOP/64995 (8 Nov 2024) — Sliding price band: https://nsearchives.nseindia.com/content/circulars/FAOP64995.pdf
- NSE — FAQ on Additional Surveillance Measure, v1.2 (Aug 2026): https://nsearchives.nseindia.com//web/mediaattachment/2026-08/FAQs_-_Additional_Surveillance_Measure_ASM_20260812103311.pdf
- NSE — FAQ on Graded Surveillance Measure, v1.1 (Jun 2026): https://nsearchives.nseindia.com//web/mediaattachment/2026-06/FAQs_-_Graded_Surveillance_Measure_GSM_Version_1.1_20260612125858.pdf
- NSE circular NSE/SURV/74254 (15 May 2026) — GSM framework update: https://nsearchives.nseindia.com/content/circulars/SURV74254.pdf
- NSE — FAQ on Enhanced Surveillance Measure (Oct 2024): https://nsearchives.nseindia.com/web/sites/default/files/inline-files/FAQs%20-%20Enhanced%20Surveillance%20Measure%20(ESM)_4.10.24_NEWTEMP.pdf
- BSE — Market wide circuit breakers: https://www.bseindia.com/static/about/mwcb.htm
- Zerodha — Explainer on price band rules for F&O stocks (later cooling-off periods): https://zerodha.com/z-connect/business-updates/explainer-on-new-price-band-rules-for-stocks-trading-in-the-fo-segment
