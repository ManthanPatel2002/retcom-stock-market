# Margin Rules (Cash and F&O)

## Summary
Margin is collateral the clearing corporation requires to cover potential losses.
**Cash segment**: VaR margin + Extreme Loss Margin (ELM), minimum **20%** upfront for
intraday; 100% for delivery buys. **F&O**: **SPAN** (scenario-based initial margin) +
**exposure margin** (ELM), plus expiry-day add-ons. Since Sept 2021 (**peak margin** rules),
brokers must collect **100% of required margin upfront** and the exchange checks peak
intraday positions with snapshots. Leverage is therefore limited (≈5× intraday on stocks).

## Detailed explanation

### Cash segment
- **[Fact]** **VaR margin**: covers a 1-day loss at 99% confidence, based on the stock's
  volatility. Stocks are grouped: Group I (liquid) uses its own VaR (min floor), Group II/III
  use higher multiples/flat rates **[Changes often]**.
- **[Fact]** **ELM**: covers losses beyond VaR (commonly 3.5% for Group I stocks; higher otherwise).
- **[Fact]** **Minimum upfront margin**: brokers must collect at least **20%** (or VaR+ELM if
  higher) for any intraday buy/sell. So max intraday leverage ≈ **5×**, lower for
  volatile stocks.
- **[Fact]** Delivery buy: full value. Delivery sell: shares must be blocked/available
  (early pay-in, eDIS/DDPI).
- **[Fact]** Collateral: shares must be **pledged** via the depository (margin pledge);
  haircuts apply (≈ VaR+ELM). Cash-equivalent collateral must be at least 50% of F&O margin
  (the "50:50 rule") **[Changes often]**.
- **[Fact]** **MTF** (Margin Trading Facility): broker funds delivery buys; client margin
  ≥ VaR + 3×ELM (or 20%+ for Group I) — SEBI consultation in 2026 proposed changes **[Changes often]**.

### F&O segment
- **[Fact]** **SPAN margin** (Standard Portfolio Analysis of Risk): computes the worst
  loss of the whole portfolio over 16 price/volatility scenarios; NSE Clearing publishes
  SPAN risk-parameter files several times a day. Hedged positions (e.g., spreads) get
  lower SPAN.
- **[Fact]** **Exposure margin**: index derivatives **2%** of notional (contract value);
  stock derivatives the higher of **3.5%** or 1.5 × std-dev of daily log returns × 100
  over the last 6 months **[Changes often]**.
- **[Fact]** **Option buyers** pay full premium upfront (no SPAN).
- **[Fact]** Additional margins: **expiry-day ELM +2%** on short index options (from
  Nov 2024); removal of **calendar-spread benefit** on expiry day (from Feb 2025);
  delivery margins on ITM stock options in the expiry week (scaled 10%→20%→35%→50% of VaR+ELM
  over the last 4 days) **[Changes often]**; ad-hoc margins in high volatility.
- **[Fact]** **Peak margin**: clearing corporations take at least 4 random intraday
  snapshots; client margin shortfall vs the peak snapshot attracts a penalty on the broker
  (passed to clients).

## Formulas / examples (INR)

**Intraday cash margin**
```
margin_required = max(0.20, var_pct + elm_pct) * order_value
max_leverage    = 1 / max(0.20, var_pct + elm_pct)
```
Example: buy ₹5,00,000 of a stock with VaR 12.5% + ELM 3.5% = 16% → uses 20% floor →
margin = **₹1,00,000** (5×).

**Futures margin (approx., without SPAN engine)**
```
contract_value  = futures_price * lot_size * lots
exposure_margin = exposure_pct * contract_value
span_margin     ≈ worst_scenario_loss(portfolio)   # use exchange SPAN files for real values
total_margin    = span_margin + exposure_margin (+ expiry-day ELM, additional margins)
```
Example: Nifty fut 25,000 × 65 = ₹16,25,000; if SPAN ≈ 9% = ₹1,46,250 and exposure 2% =
₹32,500 → total ≈ **₹1,78,750**. **[Uncertain]** — SPAN % changes daily.

**Stock exposure margin (code-ready)**
```
sigma = stdev( ln(P_t / P_{t-1}) ) over last ~6 months (≈125 trading days)
exposure_pct = max(0.035, 1.5 * sigma)
```

**Collateral value of pledged shares**
```
collateral = market_value * (1 - haircut_pct)      # haircut ≈ VaR + ELM
cash_component_required = 0.5 * total_margin       # 50:50 rule
```

**Margin call level (futures)**
```
equity = margin_deposit + cumulative_mtm
if equity < required_margin → shortfall = required_margin - equity
```

## How to use it in trading/investing
- **[Strategy]** Size positions on risk (stop distance × qty), never on available margin.
- Use the broker/exchange margin calculator API before suggesting any F&O trade.
- Hedged option strategies (spreads, iron condors) need much less margin than naked selling
  — but expiry-day add-ons can suddenly raise margin.

## Common mistakes
- Assuming yesterday's margin applies today (SPAN changes intraday).
- Not keeping 50% cash component → shortfall penalty despite enough pledged shares.
- Ignoring physical-settlement delivery margin in expiry week for stock options.

## Sources
- NSE — FAQs on margin collection and reporting: https://www.nseindia.com/static/trade/members-faqs-margin-collection-and-reporting
- NSE Clearing — Risk management (equity derivatives, SPAN): https://www.nseindia.com/static/products-services/equity-derivatives-risk-management
- SEBI master circular chapter — Comprehensive risk management for cash market (incl. Nov 2019 margin-collection and July 2020 peak-margin rules): https://www.sebi.gov.in/sebi_data/commondocs/dec-2024/RE_Chapter%204%20-%20Comprehensive%20Risk%20Management%20for%20Cash%20Market%20and%20Debt%20SegmeFINAL_p.pdf
- SEBI circular — Measures to strengthen equity index derivatives (Oct 2024): https://www.sebi.gov.in/legal/circulars/oct-2024/measures-to-strengthen-equity-index-derivatives-framework-for-increased-investor-protection-and-market-stability_87208.html
- Moneylife — Explainer on peak margin norms (Sept 2021): https://moneylife.in/article/explainer-how-sebis-new-peak-margin-norms-impact-traders-from-1st-september/64993.html
- SEBI consultation paper on MTF (June 2026): https://www.sebi.gov.in/sebi_data/commondocs/jun-2026/Consultation%20Paper_p.pdf
- Zerodha Varsity — Margin calculator (Part 1/2): https://zerodha.com/varsity/chapter/margin-calculator-part-1/
