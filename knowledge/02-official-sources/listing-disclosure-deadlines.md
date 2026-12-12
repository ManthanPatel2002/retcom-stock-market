---
id: market.official-sources.listing-disclosure-deadlines
title: Listing Disclosure Deadlines — Results, Shareholding Pattern, Board Meetings (SEBI LODR)
domain: market-data
subdomain: official-sources
topics: [lodr, financial-results, shareholding-pattern, board-meeting, filing-deadlines, point-in-time]
markets: [india]
asset_classes: [equity]
tech_stack: [python]
doc_type: reference
sources: [https://www.nseindia.com/static/companies-listing/compliance-information-compliance-calendar-main-board, https://nsearchives.nseindia.com/web/mediaattachment/2025-11/FAQs_on_submission_of_financial_results_as_per_Regulation_33_of_SEBI_LODR_Regulations_2015_20251117171024.pdf, https://www.sebi.gov.in/sebi_data/meetingfiles/oct-2024/1728300135040_1.pdf, https://www.taxmann.com/post/blog/sebi-simplifies-filing-under-lodr-introduces-integrated-filing]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-03-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [fundamental-trader, news-trader, coding-agents]
related: [../23-financial-data/point-in-time-data.md, ../23-financial-data/data-freshness-methodology.md, ../19-events/results-season-playbook.md, sebi-overview.md]
tags: [regulation-33, regulation-31, regulation-30, regulation-29, integrated-filing, available-at, lag-rule]
---
# Listing Disclosure Deadlines — Results, Shareholding Pattern, Board Meetings (SEBI LODR)

## Summary
A backtest may use a company's numbers only from the moment the market could see them. For
Indian listed companies the SEBI Listing Obligations and Disclosure Requirements (LODR)
Regulations, 2015 set the **latest** dates for each disclosure. The deadline is an upper bound,
not the filing date: most companies file earlier, so a deadline-based "available from" date is
safe (no look-ahead) but late. The real filing timestamp is always better when it is known.

## Detailed explanation

| Disclosure | Rule | Latest by | Marker |
|---|---|---|---|
| Quarterly results (Q1–Q3) | LODR Reg 33(3)(a) | 45 days after quarter end | **[Fact]** (NSE calendar, NSE Reg 33 FAQ) |
| Annual audited results + Q4 | LODR Reg 33(3)(d) | 60 days after the financial year end | **[Fact]** |
| First results after listing | NSE Reg 33 FAQ (Nov 2025) | 21 days from listing or the normal due date, whichever is later | **[Uncertain]** (read from a truncated FAQ excerpt) |
| Outcome of the board meeting (results) | LODR Reg 30 | within 30 minutes of the meeting's close | **[Fact]**; a later 3-hour window for meetings ending after market hours is reported by secondary sources only → **[Uncertain]** |
| Prior notice of a results board meeting | LODR Reg 29 | at least 2 working days before (excluding both dates) | **[Changes often]** (older rule: 5 days; a 2020 relaxation also existed) |
| Shareholding pattern (main board) | LODR Reg 31(1)(b) | 21 days after quarter end | **[Changes often]**: one NSE calendar view lists 30 days, which matches the *Integrated Filing (Governance)* timeline introduced by SEBI's Dec 2024 integrated-filing circular; confirm which applies before hardcoding |
| Shareholding pattern (SME) | LODR Reg 31(1)(b) | 21 days after the half-year | **[Fact]** (NSE SME calendar) |
| Shareholding change of ±2% of capital | LODR Reg 31(1)(c) | 10 days | **[Fact]** |
| Integrated Filing (Financial) | SEBI circular, Dec 2024 | 45 days (60 for Q4) | **[Changes often]** |
| Integrated Filing (Governance) | SEBI circular, Dec 2024; exchange circulars 2025 | 30 days | **[Changes often]** |

## Formulas / examples (INR)
- `latest_results_day(period_end) = period_end + 45 days` (quarter) or `+ 60 days` (year end).
- Platform rule (`advisor/data/fundamentals_yahoo.py`): when no results date is known,
  `filed_on = period_end + 60 days + 1 day` (usable from the next day). Example: FY ending
  31 Mar 2026 → usable from 31 May 2026. This is the deadline bound, so it never looks ahead.
- When a results date *is* known, the platform uses `results_date + 1 day` (time of day unknown:
  the filing may come after the close).

## How to use it
1. Prefer a real filing timestamp (exchange announcement time). Treat a vendor "earnings date"
   with care: vendors also list **scheduled** dates. A date after today is a schedule, not a
   filing (seen in the platform's data: a FY2026 row with a 2027 date).
2. Without a timestamp, use the deadline bound above and record it as `lag_rule`.
3. For shareholding data, use the filing date (or the 21/30-day bound) as `available_at`,
   never the quarter end.

## Common mistakes
- Using the period end as the availability date (look-ahead by up to 60 days).
- Using the deadline as if it were the filing date for event studies (the event is earlier).
- Treating a vendor's future earnings date as a past filing.

## Sources
- NSE compliance calendar (main board, SME): https://www.nseindia.com/static/companies-listing/compliance-information-compliance-calendar-main-board
- NSE FAQs on Regulation 33 (Nov 2025): https://nsearchives.nseindia.com/web/mediaattachment/2025-11/FAQs_on_submission_of_financial_results_as_per_Regulation_33_of_SEBI_LODR_Regulations_2015_20251117171024.pdf
- SEBI board meeting papers (LODR changes): https://www.sebi.gov.in/sebi_data/meetingfiles/oct-2024/1728300135040_1.pdf
- Integrated filing summary (secondary): https://www.taxmann.com/post/blog/sebi-simplifies-filing-under-lodr-introduces-integrated-filing
- Checked 2026-12-12 by web search; the consolidated SEBI LODR text itself was not read, so
  every **[Changes often]** row must be re-checked against sebi.gov.in before use in code.
