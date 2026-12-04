# Trading Case Studies — Gaps, Failed Breakouts, Squeezes, Expiry Volatility, IV Crush, Stop Slippage, Risk Failures

## Summary
These cases show how real trades go wrong or right **because of market mechanics**, not only
because of analysis. Lessons: **stops do not protect against gaps** (Yes Bank 2020, election day 2024);
**breakouts fail often** without volume and market support; **short squeezes and long unwinding**
come from positioning, which open interest shows; **expiry days** carry unusual moves (and SEBI found
manipulation in one major case); **implied volatility collapses after known events**, so option
buyers can be right on direction and still lose; **leverage and concentration** turn normal losses
into ruin. Each case lists: setup, what happened, mechanism, and the rule our engine takes from it.
Company-level case studies are in [Indian](case-studies-india.md) and [global](case-studies-global.md)
files; crisis events in [crises and cycles](../06-crises-and-cycles/). **[Fact]** for dated events
(numbers rounded); **[Illustrative]** cases use invented numbers to show a mechanism.

## Detailed explanation

### 1. Gap risk — Yes Bank moratorium (6 Mar 2020) **[Fact]**
- Setup: a stressed private bank; many retail holders with stop-losses.
- Event: evening of 5 Mar 2020, RBI placed Yes Bank under a moratorium (withdrawal cap) and superseded
  the board. Next day the stock fell about **85 % intraday** (low near ₹5.55 on BSE) and closed down
  about **56 %**.
- Mechanism: the news came after market hours; the stock opened far below any stop level, so stop
  orders executed at the gap price or not at all.
- Rule: position size must assume a **gap through the stop** for stocks with balance-sheet stress or
  binary regulatory risk; such stocks get a maximum weight cap or are excluded.

### 2. Event gap — General election result day (4 Jun 2024) **[Fact]**
- Setup: exit polls on 1 Jun predicted a large majority; Nifty rallied about 3 % on 3 Jun to a record.
- Event: counting day showed a narrower result; Nifty fell more than 8 % intraday and closed about
  **−5.9 %** (21,884.50, −1,379 points) — the worst day in four years; PSU and capital-goods stocks fell
  much more. The market recovered to new highs within days.
- Mechanism: crowded positioning on one outcome + binary event.
- Rule: before scheduled binary events, cut leverage and short-option exposure; the
  [event calendar](../19-events/event-calendar.md) blocks new F&O suggestions into result days.

### 3. Governance shock and FPO withdrawal — Adani group (Jan–Feb 2023) **[Fact]**
- Event: a short-seller report on 24 Jan 2023 alleged governance and accounting issues during the Adani
  Enterprises FPO; group stocks fell sharply over the following weeks with many lower-circuit days, and
  the fully subscribed FPO was **withdrawn** on 1 Feb 2023.
- Mechanism: concentrated promoter holdings, pledges, and confidence shock; lower circuits removed exit liquidity.
- Rule: governance-risk flags and circuit-lock history limit position size; consider liquidity of exit,
  not just entry. (Allegations were disputed by the group; this case is about market mechanics.)

### 4. Expiry-day volatility and manipulation — SEBI order on Jane Street (Jul 2025) **[Fact]**
- SEBI's **interim order of 3 Jul 2025** alleged that the Jane Street group bought Bank Nifty constituent
  stocks and futures in the morning on certain weekly expiry days while holding large short positions in
  index options, then reversed the trades — moving the index to profit on options. SEBI directed
  impounding of about **₹4,843.57 crore** and barred the entities from the market (the firm disputed the
  findings; later developments: check SEBI orders).
- Rule: expiry-day index moves can be driven by large players' flows, not information; treat
  intraday option-chain "levels" on expiry as low-confidence; prefer defined-risk structures.

### 5. Failed breakout **[Illustrative]**
- Setup: stock breaks above a 3-month range high ₹1,000 on volume only 0.8× average while Nifty is below
  its 20-DMA and breadth is weak.
- Outcome: closes back inside the range two days later; stop at ₹968 is hit.
- Rule: breakout filters — close above level with RVOL ≥ 1.5, market regime supportive, no major
  resistance within 1×ATR; exit if price closes back inside the range (time/price failure rule) —
  see [trading setups](../05-technical-analysis/trading-setups.md) and [indicator failures](../05-technical-analysis/indicator-failure-cases.md).

### 6. False breakdown and short squeeze **[Illustrative + Fact references]**
- Mechanism: price breaks support, shorts pile in (futures OI up = short build-up), then price reclaims
  the level → shorts cover in a rush (price up, OI down = **short covering**), moving price fast.
- Global extreme references: Volkswagen (Oct 2008) briefly became the world's most valuable company in a
  squeeze; GameStop (Jan 2021) was driven by retail call buying and high short interest.
- Rule: never stay short through a reclaim of the broken level; watch OI change with price
  ([OI analysis](../14-derivatives/oi-and-option-chain-analysis.md)).

### 7. Long unwinding **[Illustrative]**
- Rollover data shows high long positions in a stock future; price slips 3 % with OI falling 8 %
  (long unwinding) for three days. Longs exit; no new buyers. Rule: falling price + falling OI after a rally
  = momentum fading; tighten stops on longs.

### 8. Volatility crush after results **[Illustrative]**
- Day before results: stock ₹2,000, ATM call (14 days to expiry) ≈ ₹73 with IV 45 %. Results good;
  stock +3 % to ₹2,060, IV falls to 25 % → call ≈ ₹79 (intrinsic ₹60 + small time value) — **only ~8 %
  gain despite the right direction**; a +1 % move leaves the call near ₹51, a **30 % loss**
  (Black-Scholes, r = 6.5 %, computed 2026-12-05).
- Rule: buying options into known events needs a move larger than the implied move
  ([implied volatility](../14-derivatives/implied-volatility.md)); prefer spreads.

### 9. Unexpected earnings reaction **[Illustrative]**
- Company beats consensus PAT by 8 %, stock falls 6 %: guidance cut, margin miss on core business,
  one-off gain in PAT, or the stock had run up 25 % into results ("priced in").
- Rule: score results on adjusted numbers and guidance, not headline beats ([results playbook](../19-events/results-season-playbook.md)).

### 10. Risk-management failure **[Illustrative + Fact references]**
- Pattern: trader sells naked strangles for steady income, uses 80 % of margin, adds size after a loss.
  One gap day (like 4 Jun 2024) wipes out months of premium and triggers margin shortfall square-offs.
- **[Fact]** SEBI's studies of F&O traders found that a large majority of individual traders lost money
  (about 9 in 10 in FY22–FY24 studies) ([F&O rules](../02-official-sources/fo-rules.md)).
- Rule: fixed risk per trade, loss limits, no unhedged short options for retail suggestions
  ([drawdown control](../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md)).

### 11. Debt restructuring under IBC — Essar Steel (2017–2019) **[Fact]**
- **What happened:** Essar Steel was one of the RBI's first 12 large defaulters sent to the Insolvency
  and Bankruptcy Code (IBC) process in 2017. The committee of creditors (CoC) chose the
  ArcelorMittal–Nippon Steel bid: **₹42,000 crore upfront** to creditors plus **~₹8,000 crore** of fresh
  capital. The NCLAT (4 Jul 2019) ordered financial and operational creditors to share equally; the
  **Supreme Court (15 Nov 2019)** set that aside and upheld the CoC's commercial wisdom and the
  secured-creditor priority. The deal closed in Dec 2019.
- **Recovery:** financial creditors (led by SBI) recovered roughly **85–92 %** of admitted claims of
  about ₹49,000 crore — sources differ on the claim base — far above the then-average IBC recovery
  (~half of claims) **[Uncertain — exact % depends on the claim figure used]**.
- **Market lesson:** for lenders, a large IBC resolution means write-backs and lower NPAs (bank
  stocks re-rate); for the defaulting company's **equity holders, IBC usually means a near-total loss**
  — listed shares are often extinguished or heavily diluted. Stocks under IBC sit in the **ASM-IBC**
  surveillance framework ([surveillance](../02-official-sources/circuit-limits-and-surveillance.md)).
- **Rule [Strategy]:** never buy a stock in or near IBC for a "recovery" story; model a lender's
  recovery as a range and the timeline as years, not months.

## Formulas / examples (INR)
```
gap_loss = qty × (stop_price − open_price)          # extra loss beyond planned 1R for a long
loss_in_R = (entry − exit) / (entry − stop)          # 1R planned; gaps produce 2R–10R losses
```
Example: entry ₹100, stop ₹95 (1R = ₹5), qty 1,000 → planned loss ₹5,000. Overnight news gap opens at
₹70 → loss ₹30,000 = **6R**.

## How to use it in trading/investing
- Turn each rule above into an engine check (event blocks, gap-risk sizing, breakout filters, OI context,
  IV-vs-implied-move check, governance caps).
- Add new real cases when they happen, with date, numbers and the rule learned.

## Common mistakes
- Believing a stop-loss caps the loss.
- Reading option-chain "support" as certain on expiry days.
- Measuring a strategy only in calm periods.

## Sources
- Supreme Court of India, CoC of Essar Steel v. Satish Kumar Gupta (15 Nov 2019), reported: https://www.drishtiias.com/daily-updates/daily-news-analysis/essar-insolvency-case
- BloombergQuint — Behind India's largest IBC recovery, the Essar Steel story: https://www.bloombergquint.com/business/behind-indias-largest-ibc-recovery-the-essar-steel-story
- Business Standard — ArcelorMittal initiates ₹42,000 crore payment (Dec 2019): https://www.business-standard.com/article/pti-stories/arcelormittal-initiates-rs-42-000-cr-payment-for-essar-steel-acquisition-119121301553_1.html
- Business Standard — Yes Bank shares plummet 56 % after RBI moratorium (6 Mar 2020): https://www.business-standard.com/article/pti-stories/yes-bank-shares-plummet-56-pc-after-rbi-jolt-120030601005_1.html
- Business Standard — Yes Bank tumbles 85 % intraday: https://www.business-standard.com/amp/article/markets/yes-bank-tumbles-30-after-rbi-imposes-moratorium-sbi-plunges-11-120030600266_1.html
- Business Standard — Sensex crashes, Nifty below 22k on election result day (4 Jun 2024): https://www.business-standard.com/markets/news/stock-market-live-updates-june-4-sensex-nifty-lok-sabha-election-results-2024-psu-stocks-nse-124060400081_1.html
- Moneylife — Election-day closing report (Nifty −1,379 points, 21,884.50): https://moneylife.in/article/nifty-sensex-crash-on-election-surprise-tuesday-closing-report/74316.html
- Business Standard — SEBI bars Jane Street, orders ₹4,844 crore impounding (Jul 2025): https://www.business-standard.com/amp/markets/news/sebi-bars-jane-street-orders-rs-4844-cr-disgorgement-market-manipulation-125070400081_1.html
- Adani Enterprises — FPO withdrawal statement to exchanges (1 Feb 2023): https://www.bseindia.com/corporates/ann.html
- SEBI — Study on profit and loss of individual traders in equity F&O: https://www.sebi.gov.in/reports-and-statistics/research/
