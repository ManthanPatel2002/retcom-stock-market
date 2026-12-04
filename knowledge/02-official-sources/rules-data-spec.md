# Rules Snapshot Spec — Market Rules as Dated Data

## Summary
Many numbers in this knowledge base change often: **lot sizes, STT and other charges, tax
rates, expiry weekdays, price bands, margin add-ons, MWPL, surveillance stages, trading hours,
repo rate, holidays**. If code hard-codes them, backtests on old data use today's rules and
give wrong P&L, and live suggestions break silently when a circular changes a value. This
spec defines one **versioned, effective-dated rules table** that both backtests and live code
read with `as_of` a timestamp. It is a design for the `stock-market` repo (Markdown spec only;
implementation follows project rules: Decimal for money/rates, UTC timestamps, Pydantic
validation, unit tests).

## Detailed explanation

### Principles
1. **Every rule value has `effective_from` (inclusive) and optional `effective_to` (exclusive)**, in IST date or UTC timestamp.
2. **Bitemporal**: also store `recorded_at` (when we learned it) so we can replay what we *knew* on a date vs what was *true* (avoids look-ahead in backtests when a rule was announced late).
3. **Source required**: every row cites a circular number / URL and a `verified` flag.
4. **No overlap**: for the same `(rule_key, scope)` at most one row is active at any instant.
5. **Immutability**: corrections create a new row; old row gets `superseded_by`.
6. **Decimals as strings** in files (`"0.0005"`), parsed to `Decimal`; never floats.

### Record schema
| Field | Type | Example | Notes |
|---|---|---|---|
| `rule_key` | str (enum) | `stt.futures.sell` | Dotted namespace, see catalogue |
| `scope` | str | `NSE:NIFTY` / `ALL` / `SEGMENT:FO` | What the rule applies to |
| `value` | Decimal \| int \| str \| JSON | `"0.0005"` | Type fixed per `rule_key` |
| `unit` | str | `fraction_of_turnover` | `fraction`, `inr`, `inr_per_crore`, `shares`, `weekday`, `minutes`, `pct` |
| `basis` | str? | `sell_value` | What the rate multiplies |
| `effective_from` | date/datetime | `2026-04-01` | Inclusive |
| `effective_to` | date/datetime? | null | Exclusive; null = open |
| `applies_to_contracts` | str? | `expiry>=2026-01-27` | For lot changes that apply by expiry, not trade date |
| `source_ref` | str | `Finance Act 2026; BS 2026-02-01` | Circular no. preferred |
| `source_url` | url | | |
| `verified` | bool | true | false = from secondary source, mark [Uncertain] |
| `recorded_at` | datetime UTC | | When added |
| `superseded_by` | id? | | Correction chain |

### Rule catalogue (initial keys; values from this knowledge base, check before loading)
| rule_key | scope | Current value | Effective from | Source file |
|---|---|---|---|---|
| `stt.delivery.buy` / `.sell` | EQ | 0.001 | 2008 (rate) | [taxes-and-costs](../01-history-and-basics/taxes-and-costs.md) |
| `stt.intraday.sell` | EQ | 0.00025 | | same |
| `stt.futures.sell` | FO | 0.0005 (was 0.0002) | 2026-04-01 | same |
| `stt.options.sell_premium` | FO | 0.0015 (was 0.001) | 2026-04-01 | same |
| `stt.options.exercise_intrinsic` | FO | 0.0015 **[Uncertain]** | 2026-04-01 | same |
| `stamp.delivery.buy` / `stamp.intraday.buy` / `stamp.futures.buy` / `stamp.options.buy` | all | 0.00015 / 0.00003 / 0.00002 / 0.00003 | 2020-07-01 | same |
| `fee.sebi_turnover` | all | 10 INR per crore | | same |
| `gst.on_charges` | all | 0.18 | 2017-07-01 | same |
| `tax.stcg.equity` / `tax.ltcg.equity` / `tax.ltcg.exemption_inr` | individuals | 0.20 / 0.125 / 125000 | 2024-07-23 | same |
| `lot.index` | NSE:NIFTY | 65 (was 75) | by expiry, see [fo-rules](fo-rules.md) **[Uncertain — exact date]** | [fo-rules](fo-rules.md) |
| `lot.index` | NSE:BANKNIFTY / FINNIFTY / MIDCPNIFTY / NIFTYNXT50 | 30 / 60 / 120 / 25 | same | same |
| `expiry.weekday` | NSE / BSE | TUE / THU | 2025-09-01 | same |
| `expiry.weekly_allowed` | NSE / BSE | NIFTY / SENSEX | 2024-11-20 | same |
| `margin.elm_expiry_short_index_options` | FO | 0.02 | 2024-11-20 | same |
| `margin.calendar_benefit_on_expiry` | FO | false | 2025-02-01 | same |
| `mwpl.formula` | FO stocks | min(15% free float, 65× avg daily delivery value) | per circular CIR/2025/79 | same |
| `fo_ban.entry_pct` / `.exit_pct` | FO stocks | 0.95 / 0.80 | | [circuit-limits](circuit-limits-and-surveillance.md) |
| `mwcb.levels` | index | JSON halt table (10/15/20%) | 2013-10-11 (NSE/CMTR/24709) | same |
| `band.flex_steps` | FO stocks | [5,5,3,3,2,...] pct | per NSE/FAOP circulars | same |
| `session.normal` / `session.preopen` | EQ | 09:15–15:30 / 09:00–09:08 IST | | [trading-hours](trading-hours-and-sessions.md) |
| `session.preopen_futures` | FO | enabled | 2025-12-06 | same |
| `settlement.cycle` | EQ | T+1 | 2023-01-27 (full) | [market-infrastructure](../01-history-and-basics/market-infrastructure.md) |
| `macro.repo_rate` | RBI | 0.0600 | 2026-12-04 | [rbi-and-macro](rbi-and-macro.md) |
| `ra.fee_cap_family_inr` | RA/IA | 151000 | 2025-01-08 | [compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md) |
| `holiday.trading` | NSE | list of dates per year | yearly circular | NSE holiday circular |
| `gsm.stage_actions` / `asm.stage_actions` | EQ | JSON per stage | | [circuit-limits](circuit-limits-and-surveillance.md) |

## Formulas / examples (INR)
**Lookup** (code-ready):
```
def get_rule(key, scope, as_of, known_as_of=None):
    rows = [r for r in RULES if r.rule_key == key and r.scope in (scope, "ALL")
            and r.effective_from <= as_of and (r.effective_to is None or as_of < r.effective_to)
            and (known_as_of is None or r.recorded_at <= known_as_of)
            and r.superseded_by is None]
    prefer exact scope over "ALL"; if 0 rows → raise MissingRule; if >1 → raise OverlapError
    return rows[0].value
```
**Lot-size special case**: lot size applies to the **contract** (by expiry/series), not the
trade date: `get_rule("lot.index", "NSE:NIFTY", as_of=contract.expiry)` using `applies_to_contracts`.

**Example** — same trade, two dates. Sell 1 Nifty futures lot, value ₹16,25,000 (65 × 25,000):
- trade on 2026-03-31 → STT 0.0002 × 16,25,000 = **₹325**
- trade on 2026-04-01 → STT 0.0005 × 16,25,000 = **₹812.50**
A backtest that hard-codes today's rate overstates March costs by ₹487.50 per lot.

**Validation checks** (run on load and in CI):
```
no overlapping intervals per (rule_key, scope)
effective_from < effective_to
value type matches rule_key schema; rates in [0, 1)
every row has source_ref; unverified rows logged as warnings
coverage: for each key required by backtest period [start, end], no gaps
```

**File format** (`data/rules/*.yaml` or a DB table `market_rule`):
```yaml
- rule_key: stt.futures.sell
  scope: SEGMENT:FO
  value: "0.0005"
  unit: fraction
  basis: sell_value
  effective_from: 2026-04-01
  source_ref: "Finance Act 2026"
  source_url: https://www.business-standard.com/markets/news/markets-fm-hikes-stt-on-fo-trades-surprise-move-126020100888_1.html
  verified: true
```
(Load with a **safe** YAML loader only, then validate with Pydantic, `extra="forbid"`.)

## How to use it in trading/investing
- Backtests call `get_rule(..., as_of=bar_time)`; live code calls with `as_of=now()`.
- A daily job compares exchange files (e.g., NSE `fo_mktlots`, holiday list, ban list) with
  the table and opens an alert on mismatch — a human adds the dated row with its circular.
- Show the rule version used in each suggestion's audit record.

## Common mistakes
- Updating a value in place (destroys history).
- Using trade date for lot size instead of contract expiry.
- Treating announcement date as effective date (look-ahead).
- Storing rates as floats.

## Sources
- NSE — Circulars (lot sizes, bands, holidays): https://www.nseindia.com/resources/exchange-communication-circulars
- NSE archives — F&O market lots file: https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv
- SEBI — Circulars: https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListingAll=yes&sid=1&ssid=7&smid=0
- Snodgrass, R. *Developing Time-Oriented Database Applications in SQL* (bitemporal modelling)
- Fowler, M. — Temporal patterns (Effectivity, Temporal Property): https://martinfowler.com/eaaDev/timeNarrative.html
- Knowledge-base source files linked in the catalogue above (each has its own primary sources).
