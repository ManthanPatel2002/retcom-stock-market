# Event Calendar — Recurring Market Events and How to Handle Them

## Summary
Prices jump on **scheduled events**: results, expiries, RBI policy, inflation and GDP data,
the Budget, US Fed/CPI releases, index rebalancing, F&O inclusion/exclusion, lock-in expiries,
dividends and other corporate actions. The engine needs a **dated event table** so it can
(1) block or resize trades that would hold through an event, (2) use event-driven setups on
purpose, and (3) explain sudden volatility to users. This file lists the recurring events
with timing, impact and a default handling rule. Dates shift and holidays move them, so
load actual dates from exchange, RBI, MoSPI and company filings **[Changes often]**.

## Detailed explanation

### 1. Event table (recurring)
| Event | Timing (IST) | Mainly affects | Default rule **[Strategy]** |
|---|---|---|---|
| **Company results** | Q1: mid-Jul–14 Aug; Q2: mid-Oct–14 Nov; Q3: mid-Jan–14 Feb; Q4 (annual): mid-Apr–30 May. LODR deadline: 45 days after quarter (60 days for Q4) | The stock, its peers, sector index | No new swing/option-buy position held into results unless it is a results setup; reduce open positions to ≤ 50% unless open profit ≥ 1R ([results playbook](results-season-playbook.md)) |
| Board-meeting intimation | ≥ 2 working days before (results), per LODR | — | Source of results dates |
| **NSE weekly expiry** (Nifty 50) | Tuesday (from 1 Sep 2025); previous trading day if holiday | Nifty options, index volatility | No new naked short options on expiry day; expect pinning/gamma swings in the last hour |
| **BSE weekly expiry** (Sensex) | Thursday | Sensex options | Same |
| Monthly expiry (NSE index & stock F&O) | Last Tuesday of the month | All F&O stocks (rollovers, physical settlement) | Close/roll stock F&O 2 days before; check rollover data |
| **RBI MPC policy** | ~6 a year; announcement 10:00 on day 3 | Banks, NBFCs, realty, autos, bonds, INR | No new short-gamma index positions into it |
| CPI inflation | ~12th, 16:00 | Rates, banks | Event-day volatility next morning |
| WPI | ~14th, 12:00 | Input-cost sectors | Low |
| GDP (quarterly) | Last working day of Feb/May/Aug/Nov, 16:00 | Broad market | Medium |
| IIP, core sector | ~28th / ~20th | Cyclicals | Low |
| PMI (HSBC/S&P Global) | 1st–3rd working day, 10:30 | Broad | Low–medium |
| GST collections, auto sales | 1st of month | Autos (monthly sales), consumption | Auto stocks react to their own numbers |
| **Union Budget** | 1 Feb, ~11:00 | Whole market, sector policies | High-event mode for the week before |
| **US FOMC** | 8 a year; statement 14:00 US ET → 23:30 IST (US summer) / 00:30 IST (US winter) | Next-day gap, FPI flows, IT, metals | Account for gap risk on overnight positions |
| US CPI / non-farm payrolls | ~10th–15th / 1st Friday, 08:30 ET → 18:00/19:00 IST | MCX gold/silver/crude (live), next-day India gap | Commodities: no new positions 5 min before |
| EIA crude inventory | Wednesday 10:30 ET → ~20:00/21:00 IST | MCX crude/natural gas | Same |
| OPEC+ meetings | Irregular (announced) | Crude, OMCs, upstream, paints, aviation | Event mode |
| **Index rebalancing — Nifty indices** | Semi-annual; data cut-off end-Jan / end-Jul; announced ~Feb/Aug; effective last trading day of Mar/Sep | Included/excluded stocks (passive flows) | Event-study setup; expect large closing-auction volumes on the effective day |
| Sensex/BSE indices rebalance | Semi-annual (Jun/Dec) **[Uncertain — check Asia Index]** | Same | Same |
| **MSCI index reviews** | Quarterly (Feb, May, Aug, Nov); semi-annual in May/Nov; effective at month-end close | Large-cap and mid-cap inclusions; FPI passive flows | Same |
| FTSE / other global indices | Quarterly | Same | Same |
| **F&O inclusion/exclusion** | Exchange reviews under SEBI eligibility criteria (market-wide position limit, median quarter-sigma order size, average daily delivery value) **[Changes often]** | Liquidity of the stock; exclusions = no new contracts | Inclusion is often positive (liquidity), exclusion negative |
| F&O ban list | Daily (MWPL ≥ 95%) | That stock | No fresh F&O positions; possible forced unwinding |
| Lock-in expiries (IPO) | Anchors: 30/90 days after allotment; promoters/pre-IPO: 6/18 months, 3 years | Recently listed stocks | Avoid new longs 3 days before large expiries |
| Dividends, splits, bonus, rights | Ex-date = record date (T+1 regime) | The stock | Adjust data ([adjustments](corporate-action-adjustments.md)) |
| AGM / shareholder votes | Jun–Sep mostly | Governance events | Low |
| Advance-tax dates | 15 Jun/Sep/Dec/Mar | Banking liquidity (WACR spikes) | Low; users' tax reminders |
| Monsoon (IMD forecasts; onset ~1 Jun Kerala) | Apr (first forecast), May–Sep | FMCG, autos (rural), agri, fertilisers | Macro input |
| Elections (state/general), exit polls, results | Irregular | Whole market (e.g. 4 Jun 2024 −5.9% Nifty on results day) | High-event mode; no naked short options |
| Exchange holidays, Muhurat trading | Yearly list | Liquidity | Load the holiday calendar |

### 2. Event record (data schema)
```
event_id, type (enum), instrument(s) or "MARKET", scheduled_at (UTC), source_url,
expected_impact (low/medium/high), consensus (if any), actual, surprise, notes
```

### 3. Event filter (engine logic)
```
window = [entry_time, entry_time + max_holding_period]
blocking = [e for e in events if e.instrument in (symbol, sector, "MARKET") and e.impact == "high" and e.time in window]
if blocking and strategy.event_policy == "avoid":    drop candidate (reason: EVENT_IN_WINDOW)
if blocking and strategy.event_policy == "reduce":   qty = qty × 0.5
if strategy.event_policy == "trade_event":           allowed (results/index-inclusion setups)
```

## Formulas / examples (INR)
**Index-inclusion event study (method)**:
```
announcement_day A, effective_day E
abnormal_return_t = r_stock_t − β × r_Nifty_t
CAR[A, E] = Σ abnormal returns ; CAR[E+1, E+20] (post-inclusion reversal?)
```
**[Opinion/Evidence]** Indian studies on Nifty/Sensex additions report positive abnormal
returns between announcement and effective date and a partial reversal afterwards. Measure it
ourselves before trading it **[Uncertain]**.

## How to use it in trading/investing
- Every recommendation stores `events_in_window` ([framework](../20-recommendation-playbooks/recommendation-framework.md)).
- Weekly digest for users: next week's high-impact events touching their holdings.

## Common mistakes
- Using a fixed weekday for expiries without the holiday rule.
- Forgetting US events that gap Indian markets the next morning.
- Ignoring index-rebalancing days, when closing-auction volumes can be many times normal.

## Sources
- SEBI LODR Regulations 2015 — Reg. 29 (board-meeting intimation), Reg. 33 (results timelines): https://www.sebi.gov.in/legal/regulations/
- NSE — F&O expiry calendar, holidays, ban list: https://www.nseindia.com/
- NSE Indices — Index methodology and semi-annual review schedule: https://www.niftyindices.com/
- MSCI — Index review calendar: https://www.msci.com/index-review
- RBI — MPC meeting schedule: https://www.rbi.org.in/
- MoSPI — Advance release calendar: https://www.mospi.gov.in/
- Federal Reserve — FOMC calendar: https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm
- EIA — Weekly Petroleum Status Report schedule: https://www.eia.gov/petroleum/supply/weekly/
