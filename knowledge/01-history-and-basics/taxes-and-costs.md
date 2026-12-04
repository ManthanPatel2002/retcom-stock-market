# Taxes and Trading Costs in India

## Summary
Every trade pays **brokerage, STT, exchange transaction charges, SEBI fee, stamp duty and
GST**, and profits are taxed. For listed equity: **STCG 20%** (held ≤ 12 months),
**LTCG 12.5%** above **₹1.25 lakh** per year (held > 12 months), from 23 July 2024.
F&O profits are **business income** at slab rates. Budget 2026-27 raised **STT on F&O**
from 1 April 2026. **[Changes often]** — every Union Budget can change these numbers.
This is not tax advice.

## Detailed explanation

### Statutory charges (equity) — as of 2026-12 **[Changes often]**
| Charge | Delivery | Intraday | Futures | Options |
|---|---|---|---|---|
| **STT** | 0.1% buy & sell | 0.025% sell side | **0.05%** sell side (from 1 Apr 2026; was 0.02%) | **0.15%** of premium, sell side (from 1 Apr 2026; was 0.1%); 0.15% of intrinsic value on exercise |
| **Stamp duty** (buyer only, uniform since Jul 2020) | 0.015% | 0.003% | 0.002% | 0.003% |
| Exchange txn charge | ~0.003% (NSE) | same | ~0.0017–0.002% | ~0.035% of premium | 
| SEBI turnover fee | ₹10 per crore | ₹10 / cr | ₹10 / cr | ₹10 / cr |
| GST | 18% on (brokerage + exchange charges + SEBI fee) | | | |
| DP charge | Per scrip per sell day (~₹13–20, broker-dependent) | — | — | — |

**[Uncertain]** exchange charges are revised by exchanges; use the broker's contract note
for exact values.

### Capital gains tax (listed equity shares & equity MFs, STT paid)
- **[Fact]** STCG (Sec 111A): **20%** (was 15% before 23 Jul 2024).
- **[Fact]** LTCG (Sec 112A): **12.5%** on gains above **₹1.25 lakh** per financial year
  (was 10% above ₹1 lakh). Grandfathering of gains up to 31 Jan 2018 still applies.
- **[Fact]** Holding period for "long term" = more than 12 months for listed equity.
- **[Fact]** Dividends are taxed at slab rates; TDS 10% above ₹10,000 per company per year
  (threshold raised from ₹5,000 from FY 2025-26).
- **[Fact]** Other assets (rates for transfers on/after 23 Jul 2024; section numbers are the
  1961-Act ones — the Income-tax Act 2025 renumbers them from 1 Apr 2026) **[Changes often]**:

| Asset | Long term if held > | LTCG | STCG |
|---|---|---|---|
| Listed equity shares, equity MFs, equity ETFs (STT paid) | 12 months | 12.5 % above ₹1.25 lakh/yr (Sec 112A) | 20 % (Sec 111A) |
| Unlisted shares (incl. pre-IPO), foreign shares | 24 months | 12.5 % without indexation | Slab |
| Listed bonds / debentures | 12 months | 12.5 % without indexation | Slab |
| Specified debt MFs (bought on/after 1 Apr 2023) and market-linked debentures | — | Always short term, slab (Sec 50AA) | Slab |
| Gold / international / FoF / other non-equity funds and listed non-equity ETFs | 24 months (12 for listed units) | 12.5 % | Slab |

- **[Fact]** **FIFO**: when part of a demat holding is sold, the shares bought first are treated
  as sold first (CBDT circular for demat holdings) — holding period and cost follow FIFO.
- **[Fact]** Loss set-off: short-term capital loss can be set off against STCG or LTCG;
  long-term capital loss only against LTCG; unabsorbed capital losses carry forward
  **8 years** if the return is filed on time. Capital losses cannot be set off against salary.
- **[Fact]** Intraday equity = speculative business income; F&O = non-speculative business
  income (can set off against other business income; losses carried forward 8 years;
  tax audit thresholds may apply).

## Formulas / examples (INR)

**Round-trip cost of a delivery trade (code-ready)**
```
turnover   = buy_value + sell_value
brokerage  = broker_fn(buy_value) + broker_fn(sell_value)
stt        = 0.001 * buy_value + 0.001 * sell_value
txn        = exch_rate * turnover
sebi       = 10 / 1e7 * turnover
stamp      = 0.00015 * buy_value
gst        = 0.18 * (brokerage + txn + sebi)
dp         = dp_charge_per_scrip   (on sell day)
total_cost = brokerage + stt + txn + sebi + stamp + gst + dp
breakeven_move_pct = total_cost / buy_value * 100
```
Example: buy and sell ₹1,00,000 (zero brokerage, exch 0.00297%):
STT ₹200, txn ≈ ₹5.94, SEBI ₹0.20, stamp ₹15, GST ≈ ₹1.11, DP ≈ ₹15.93 → **≈ ₹238 (0.24%)**.

**Option sell STT (from 1 Apr 2026)**: sell 1 lot of 65 at ₹100 premium →
premium = ₹6,500 → STT = 0.15% × 6,500 = **₹9.75**.

**After-tax return**
```
gain = sell_value - buy_value - costs
if holding_days > 365: tax = 0.125 * max(0, gain_total_LT_for_year - 125000)
else:                  tax = 0.20 * gain
```
(Set-off rules: STCL can offset STCG and LTCG; LTCL only LTCG.)

**Round-trip cost by trading style (computed, statutory charges as of Dec 2026, ₹20/order
brokerage where stated, before slippage)** **[Changes often]**

| Trade | Size | Total charges | % of position | Break-even move |
|---|---|---|---|---|
| Intraday equity (₹20/order) | ₹2,00,000 buy + sell | **₹118** (STT ₹50, txn ₹11.9, stamp ₹6, GST ₹9.4, brokerage ₹40) | 0.059% | 0.06% (+ slippage ~0.02–0.10%) |
| Delivery equity (zero brokerage) | ₹1,00,000 | **₹222** + DP ~₹16 | 0.24% | 0.24% |
| Nifty futures, 1 lot (₹20/order) | ₹16.25 lakh | **₹966** (STT ₹816) | 0.059% | ~15 Nifty points |
| Nifty option buy, 1 lot, ₹100 → ₹130 (₹20/order) | ₹6,500 premium | **₹66** | 1.0% of premium | ~1 point of premium + bid-ask spread |
Formula for any style: `breakeven_move_pct = (total_charges + expected_slippage) / position_value × 100`.
**[Strategy]** Lower-frequency trading and trading only liquid names are the two main ways to keep
costs below 10–20% of gross edge. Income tax on trading profits: [trading income tax](trading-income-tax.md).

## How to use it in trading/investing
- Include all costs and slippage in every backtest. High-frequency strategies often look
  profitable gross and lose money net.
- **[Strategy]** Long-term holding reduces tax (12.5% vs 20%) and costs — a structural edge
  for investors.

## Common mistakes
- Backtesting without STT and stamp duty.
- Using pre-July-2024 tax rates or pre-April-2026 F&O STT rates.
- Treating F&O income as capital gains.

## Sources
- Income Tax Department — Capital gains (listed shares): https://incometaxindia.gov.in/
- Business Standard — FM hikes STT on F&O trades (Budget 2026): https://www.business-standard.com/markets/news/markets-fm-hikes-stt-on-fo-trades-surprise-move-126020100888_1.html
- Business Today — STT hike effective 1 April 2026: https://www.businesstoday.in/markets/story/stt-hike-on-fo-trades-to-take-effect-from-april-1-trading-costs-to-rise-522428-2026-03-26
- ICICI Direct — STT changes in Budget 2026: https://www.icicidirect.com/ilearn/futures-and-options/articles/stt-changes-in-budget-2026-what-f-o-traders-should-know
- NSE — Transaction charges: https://www.nseindia.com/static/trade/transaction-charges
- Zerodha — Brokerage & charges calculator (statutory charges list): https://zerodha.com/charges
