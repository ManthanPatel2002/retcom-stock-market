# Calendar Anomalies and Seasonality in India — What to Test, How, and What Is Known

## Summary
Calendar anomalies are return patterns tied to dates: **turn of the month**, **pre-holiday**,
**day of week**, **month of year** (e.g. a weak September), and Indian-specific dates such as
**Union Budget day**, **RBI policy days**, **F&O expiry**, the **Diwali / Muhurat session**,
**financial-year end (March)** and **index rebalancing**. Global evidence for most anomalies is
weak after costs and has faded since publication (McLean & Pontiff 2016). Indian studies are
mixed: some report a turn-of-the-month effect and a September effect. **[Opinion]** Treat
every calendar pattern as a **hypothesis to test**, used at most as a **small tilt or event
filter**, never as a standalone signal. The test protocol below avoids the most common error:
mining many dates and keeping the lucky ones.

## Detailed explanation

### 1. Candidate list (India)
| Anomaly | Definition (code) | Evidence | Label |
|---|---|---|---|
| Turn of month (TOM) | last trading day of month + first 3 | Indian studies report higher returns/volume; may have shifted earlier (salary/SIP flows) | **[Uncertain]** |
| Pre-holiday | trading day before an NSE holiday | Strong in old US data (Ariel 1990); little India-specific evidence | **[Uncertain]** |
| Day of week | Mon…Fri dummies | Weak, unstable | **[Opinion]** not tradable |
| Month of year | calendar-month dummies | September weakness reported for Sensex/Nifty 1996–2021 (one GARCH study) | **[Uncertain]** |
| Budget day (1 Feb) | event window −5…+5 days | High volatility; direction varies | **[Fact]** vol up; direction **[Uncertain]** |
| RBI policy day | MPC announcement day | Rate-sensitive sectors move; IV crush after | **[Fact]** vol event |
| F&O expiry | weekly/monthly expiry day | Higher intraday volatility, pinning near large-OI strikes | **[Fact]** vol; pinning **[Uncertain]** |
| Muhurat / Samvat | Diwali evening session; Samvat-year returns | Ritual session, thin; no reliable study | **[Opinion]** not tradable |
| FY-end (March) | last 2 weeks of March | Tax-loss selling, window dressing, advance-tax flows | **[Uncertain]** |
| Index rebalancing | NSE semi-annual (Mar/Sep; effective date per NSE Indices notice **[Changes often]**) and MSCI quarterly | Inclusion/exclusion flows around effective date | **[Fact]** flows; edge after costs **[Uncertain]** |
| Results season | see [results-season playbook](../19-events/results-season-playbook.md) | PEAD is the better-documented effect | — |

### 2. Test protocol (code-ready)
```
data: Nifty 50 / Nifty 500 TRI daily, ≥ 15 years; NSE holiday list (point in time)
define the date set BEFORE looking at results ; record the number of hypotheses tested (k)
test: Welch t-test of mean(return | anomaly days) vs mean(other days), Newey–West SE for overlap
      + bootstrap of day labels (10,000 reshuffles) for a p-value
correction: Bonferroni / Holm across k (see [statistics](statistics-for-markets.md)) ; require p_adj < 0.05
stability: same sign in ≥ 3 of 4 sub-periods (e.g. 2010–14, 2015–19, 2020–24, 2025–) and in Nifty Midcap
economics: mean excess return per event > 2 × round-trip cost ([costs](../01-history-and-basics/taxes-and-costs.md))
out of sample: last 3 years untouched until the final check
```
Pass all → allowed as a **tilt**: e.g. confidence +5 points, or no new shorts on the day. Fail →
document and drop.

### 3. Use as an event/volatility filter (no return claim needed)
Budget, RBI policy, expiry and index-rebalance days have **known higher volatility**. Use them
in the [event calendar](../19-events/event-calendar.md) to widen stops/cut size, and in options
to expect IV crush after the event. This is the most defensible use of the calendar.

## Formulas / examples (INR)
TOM test, 10 years: 480 TOM days, mean +0.12%, sd 1.1%; 2,020 other days, mean +0.03%, sd 1.0%.
Welch t = 0.09 / √(1.1²/480 + 1.0²/2,020) = **1.64** → p ≈ 0.10, not significant even before correcting
for the ~10 anomalies tested. Economically, 0.09% per day on ₹10,00,000 ≈ ₹900 per TOM day, against a
delivery round trip of ~₹2,200 (0.22%) for a single-stock trade or ~0.02% with Nifty futures:
it could only matter in low-cost index exposure.

## How to use it in trading/investing
- Default: calendar dates feed the **event filter** (size/stop), not entries.
- Re-run the test protocol yearly; patterns that fade are removed.

## Common mistakes
- "Nifty rose on the last 7 Budget days" — small samples and no correction.
- Testing 50 date patterns and reporting the best one.
- Ignoring that flows (SIP dates, salary days) change over time, so the pattern moves.

## Sources
- McLean, R. D. & Pontiff, J. (2016), "Does Academic Research Destroy Stock Return Predictability?", *Journal of Finance* 71(1).
- Ariel, R. (1990), "High Stock Returns before Holidays", *Journal of Finance* 45(5); Lakonishok, J. & Smidt, S. (1988), *Review of Financial Studies* 1(4).
- Turn-of-the-month effect in India (ARIMAX study, 2022): https://ideas.repec.org/a/sae/busper/v10y2022i1p9-26.html
- Turn-of-the-month effect in Indian markets (2023): https://ideas.repec.org/a/rfb/journl/v15y2023i2p101-118.html
- NSE — Trading holidays: https://www.nseindia.com/resources/exchange-communication-holidays
