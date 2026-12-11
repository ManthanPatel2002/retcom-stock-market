# US Circuit Breakers, LULD Pauses, Trading Halts and the Short-Sale Restriction

## Summary
The US has **no daily price bands** on stocks (India has 2/5/10/20% bands). Instead it uses:
(1) **market-wide circuit breakers (MWCB)** based on the **S&P 500** falling **7%, 13% or 20%**
from the prior close; (2) **Limit Up–Limit Down (LULD)** bands around each stock's last-5-minute
average price, which trigger a **5-minute pause** instead of a hard limit; (3) **regulatory halts**
for pending news or listing problems; and (4) **Rule 201**, which restricts short sales for the
rest of the day and the next day after a 10% fall. Futures (ES/NQ) have their own price limits.

## Detailed explanation

### 1. Market-wide circuit breakers (SEC-approved plan, all exchanges) **[Fact]**
| Level | S&P 500 decline from prior day's close | Action (09:30–15:25 ET) | Action at/after 15:25 ET |
|---|---|---|---|
| Level 1 | 7% | Halt all stocks and options for **15 minutes** | No halt (trading continues) |
| Level 2 | 13% | Halt **15 minutes** | No halt |
| Level 3 | 20% | **Close for the rest of the day** | Close for the rest of the day |
- Each of Level 1 and Level 2 can trigger only **once per day**. There is **no upside** circuit breaker.
- Triggered for real: 9, 12, 16 and 18 March 2020 (Level 1 each time); 27 Oct 1997 under the old
  point-based rules. Level 3 has never triggered under the current rules.
- India comparison: NSE/BSE use 10%/15%/20% on Nifty/Sensex with halts of 45 min / 1 h 45 min / rest
  of day depending on time — see [circuit limits India](../02-official-sources/circuit-limits-and-surveillance.md).

### 2. Limit Up–Limit Down (LULD) for single stocks and ETPs **[Fact — check plan amendments]**
- **Reference price** = arithmetic mean of eligible trades over the prior 5 minutes (recalculated
  when it moves ≥ 1%); first reference = opening price.
- **Band percentages** (regular session):

| Tier | Price ≥ $3.00 | $0.75 – $3.00 | < $0.75 |
|---|---|---|---|
| Tier 1 (S&P 500, Russell 1000, selected ETPs) | 5% | 20% | lesser of $0.15 or 75% |
| Tier 2 (all other NMS stocks) | 10% | 20% | lesser of $0.15 or 75% |

- Bands are **doubled in the first 15 minutes (09:30–09:45)** and for some stocks in the last
  25 minutes (15:35–16:00) **[Uncertain — which tiers double at the close changed by plan amendment;
  read the current LULD Plan before coding]**.
- Mechanics: orders outside the band are not executed; if the market stays at the band ("limit
  state") for **15 seconds**, the listing exchange declares a **5-minute trading pause**, then
  reopens with an auction (pauses can be extended if the auction cannot match).
- LULD does **not** apply in pre-market/after-hours.
- Background: created after the **6 May 2010 flash crash** (pilot 2013, permanent 2019).

### 3. Other halts
| Halt | Code (examples) | Trigger |
|---|---|---|
| News pending | T1 | Company asks to halt before material news; resumes after the news is out (T2/T3) |
| LULD pause | LUDP | As above |
| Regulatory / extraordinary | H10 (SEC suspension), H4/H9 (non-compliance), IPO halts | SEC can suspend trading for up to 10 days |
| Volatility halts on options | — | Options stop when the underlying is halted |
| Clearly erroneous trades | — | Exchanges can bust trades far from the reference price |
- Halt lists: Nasdaq Trader "trading halts" page (free; RSS) and NYSE halts page.

### 4. Short-sale restriction (Rule 201, "SSR")
- Triggered when a stock falls **≥ 10% from the prior close** during the day. For the rest of that
  day and the **entire next day**, short sales can only be executed at a price **above the current
  national best bid**. See [accounts-margin-shorting-settlement](accounts-margin-shorting-settlement.md).

### 5. Futures price limits (CME equity index) **[Changes often]**
- During US regular hours, ES/NQ limits are coordinated with MWCB at **7%, 13%, 20%** down.
- Outside regular hours (overnight): **±7%** up and down limit (trading allowed within the band,
  not beyond it) based on the prior settlement. Futures "limit down" at night is a strong
  risk-off signal for Asia and India the next morning.

## Formulas / examples (USD)
```
MWCB_L1 = prior_SPX_close × (1 − 0.07)
MWCB_L2 = prior_SPX_close × (1 − 0.13)
MWCB_L3 = prior_SPX_close × (1 − 0.20)
LULD_upper = ref_price × (1 + band_pct × doubling_factor)
LULD_lower = ref_price × (1 − band_pct × doubling_factor)
SSR_price  = prior_close × 0.90
```
Worked example (MWCB): prior S&P 500 close 6,900.00 → L1 at **6,417.00**, L2 at **6,003.00**,
L3 at **5,520.00**. If L1 is hit at 10:10 ET, trading stops until 10:25 ET.

Worked example (LULD): Tier 1 stock, 5-minute average $200.00 at 11:00 ET → band **$190.00–$210.00**.
At 09:35 (doubled) the band would be $180.00–$220.00. A $3.50 Tier 2 stock at 11:00 → 10% band
$3.15–$3.85.

## How to use it in trading/investing
- **[Strategy]** Stops in the US can be **gapped through** during a pause: when a stock reopens
  after a LULD pause, the auction price can be far beyond the stop. Size positions for gap risk,
  not for the stop distance alone.
- **[Strategy]** Count LULD pauses per day across the market as a stress feature (many pauses = poor
  liquidity, as on 24 Aug 2015 when there were 1,200+ pauses).
- **[Strategy]** For India next-day risk, watch the **overnight ES limit** and any MWCB trigger;
  March 2020 MWCB days were followed by large Nifty gap-downs.
- Halts on news (T1) are frequent before earnings surprises in small caps; do not market-order the reopen.

## Limitations and common mistakes
- Assuming a US stock "cannot fall more than X%" in a day: there is no daily limit — only pauses.
- Applying the MWCB to the Dow or Nasdaq (it uses only the S&P 500).
- Forgetting that the 15:25 ET rule removes L1/L2 halts late in the day.
- Assuming LULD protects pre-market or after-hours trades.

## Sources
- NYSE — Market-wide circuit breakers FAQ: https://www.nyse.com/publicdocs/nyse/NYSE_MWCB_FAQ.pdf
- SEC Investor.gov — Stock market circuit breakers: https://www.investor.gov/introduction-investing/investing-basics/glossary/stock-market-circuit-breakers
- LULD Plan (Plan to Address Extraordinary Market Volatility): https://www.luldplan.com/
- Nasdaq Trader — LULD FAQ and halt codes: https://www.nasdaqtrader.com/Trader.aspx?id=TradeHaltCodes
- Nasdaq Trader — Current trading halts: https://www.nasdaqtrader.com/trader.aspx?id=TradeHalts
- SEC — Rule 201 FAQ: https://www.sec.gov/divisions/marketreg/mrfaqregsho1204.htm
- CME Group — Equity index price limits: https://www.cmegroup.com/trading/equity-index/price-limits.html
- SEC/CFTC — Findings regarding the market events of May 6, 2010: https://www.sec.gov/news/studies/2010/marketevents-report.pdf
