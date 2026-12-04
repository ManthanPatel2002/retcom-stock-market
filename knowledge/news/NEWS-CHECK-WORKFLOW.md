# NEWS-CHECK WORKFLOW — Run Before Any Trading or Investing Research or Suggestion

## Summary
A fixed checklist to run **before** writing any trade idea, investment suggestion or
market research. It takes 5–15 minutes. It answers four questions: (1) Which **high-impact
events** fall inside the idea's holding period? (2) What is the **latest global and Indian
news** state (regime)? (3) Are there **company/sector-specific announcements** (filings,
results date, corporate actions, rumours, bans)? (4) Given all that, should the idea be
**kept, resized, delayed, hedged or dropped**? The output is a short **news-check record**
attached to the idea. It uses [primary sources](primary-sources.md), the
[economic calendar](economic-calendar.md), the [impact playbook](news-impact-playbook.md), the
[event calendar](../19-events/event-calendar.md) and the latest dated [snapshot](snapshots/).
(Created 5 Dec 2026.)

## Details

### Step 0 — Set the scope
- [ ] Instrument(s), style (intraday / swing / positional / long-term / options / commodity), and **holding window** (start → planned exit date).
- [ ] Latest snapshot in `news/snapshots/`. If it is older than **7 days**, refresh the event and news state (Steps 1–2) from primary sources and, if asked, save a **new** dated snapshot. **Never edit old snapshots.**

### Step 1 — Scheduled high-impact events in the window
- [ ] **US**: FOMC (statement 00:30/23:30 IST), CPI, NFP, PCE, GDP, major tariff or trade deadlines.
- [ ] **India**: RBI MPC, CPI (16:00), GDP, Union Budget, elections, GST/auto data (sector ideas).
- [ ] **Market structure**: F&O expiry days (Nifty Tuesday, Sensex Thursday; monthly last Tuesday), exchange holidays, index rebalances, MSCI reviews.
- [ ] **Company**: results date (board-meeting intimation on NSE/BSE), AGM, record dates, lock-in expiries, F&O ban/ASM/GSM status.
- [ ] Mark each event **High / Medium / Low** and whether it is **inside the holding window**.

### Step 2 — Current global and Indian news state
- [ ] Global: US indices and Nasdaq trend, US 10Y and DXY, Brent, GIFT Nifty, Asian session, geopolitical flashpoints (wars, sanctions, shipping attacks).
- [ ] India: Nifty/Bank Nifty trend, India VIX, FII/DII flows (last 5 days), INR, 10Y G-sec, latest RBI/government/SEBI actions.
- [ ] Classify the news regime: **calm / event-heavy / stress** (stress if India VIX > 25, or a war or market-wide shock in the last 3 days) → feeds the regime classifier ([recommendation framework](../20-recommendation-playbooks/recommendation-framework.md)).

### Step 3 — Company and sector news (stock-level ideas)
- [ ] NSE/BSE announcements for the company (last 30 days): results, orders, M&A, management changes, pledges, credit ratings, insider/SAST trades, clarifications.
- [ ] Sector news: regulation (SEBI/RBI/ministry), commodity prices for input-heavy sectors, peers' results.
- [ ] Any **rumour** in the media? Has the company confirmed or denied it (LODR Reg 30(11))? Unverified → treat as volatility ([verification steps](news-impact-playbook.md#6-verifying-news)).
- [ ] Red flags: auditor resignation, pledge increase, SEBI order, default/downgrade → **drop for long-term ideas** ([earnings quality](../03-fundamental-analysis/earnings-quality-red-flags.md)).

### Step 4 — Decide the effect on the idea
| Finding | Action |
|---|---|
| High-impact event inside the window, idea not built for it | Delay entry until after the event, **or** halve size, **or** add a defined-risk hedge |
| Results inside the window (stock idea) | Swing: exit or skip before results unless it is a deliberate results trade. Long-term: hold if the thesis is intact, no new tranche on the day before |
| Options idea across an event | Account for IV crush; use the event rules in the [options playbook](../20-recommendation-playbooks/options-playbook.md) |
| News regime = stress | Only defined-risk or no new trades; long-term buys staggered |
| Fresh negative company news (tier 1–2) | Drop or wait for the full facts and the market's reaction (≥ 1 session) |
| Positive news already priced (run-up > 2× normal) | No chase; wait for a pullback setup |
| Only tier 4–5 news (TV, social) | Ignore for decisions; note it as a possible volatility source |
| Nothing relevant | Proceed; record "news check: clear" |

### Step 5 — Record the news check (attach to every idea)
```
news_check:
  checked_at_ist: 2026-12-05 11:00
  snapshot_used: news/snapshots/2026-12-05.md
  window: 2026-12-07 → 2026-12-18
  events_in_window: [FOMC 2026-12-10 00:30 IST (High), US CPI 2026-12-10 19:00 IST (High), India CPI 2026-12-14 16:00 IST (High)]
  regime: event-heavy
  company_news: [2026-12-02 NSE filing: order win ₹850 cr (tier 1)]
  decision: halve size; entry after FOMC reaction
  sources: [URLs of primary documents]
```

## Flows / rules / examples (INR)
```mermaid
flowchart TD
  A[New idea or research request] --> B["Step 0: scope + snapshot age"]
  B --> C["Step 1: scheduled events in window"]
  C --> D["Step 2: global and India news regime"]
  D --> E["Step 3: company and sector filings, rumours"]
  E --> F{"Step 4: effect"}
  F -->|clear| G[Proceed]
  F -->|event risk| H["Delay / halve size / hedge"]
  F -->|negative tier-1 news| I[Drop or wait]
  G --> J["Step 5: attach news_check record"]
  H --> J
  I --> J
```
**Example**: swing long in a capital-goods stock, ₹3,00,000 planned size, 2-week window from Mon 7 Dec 2026.
Step 1 finds FOMC (00:30 IST Thu 10 Dec), US CPI (19:00 IST Thu 10 Dec) and India CPI (Mon 14 Dec) → High
events inside the window. Step 2: regime event-heavy (RBI surprise hike on 4 Dec, AI-led Nasdaq sell-off).
Step 3: an order win filed on NSE (tier 1, positive). Step 4: halve size to ₹1,50,000, enter after the FOMC
reaction on 10 Dec, stop unchanged. Step 5: record attached.

## Relevance for Retcom
- This is the human/AI checklist now. Later it becomes code: an event table, an announcements feed, a regime
  flag and a `news_check` field in each recommendation record.
- A one-line rule can be added to the workspace `CLAUDE.md` to make this workflow mandatory (suggested in the
  Part 6 summary; not applied).

## Sources
- Knowledge-base files linked above (primary sources, economic calendar, impact playbook, event calendar, recommendation framework).
- SEBI — LODR Reg 30(11) market-rumour verification: https://www.sebi.gov.in/legal/circulars/
- NSE — Corporate announcements: https://www.nseindia.com/companies-listing/corporate-filings-announcements
