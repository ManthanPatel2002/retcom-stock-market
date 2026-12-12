---
id: market.derivatives.historical-fo-universe-methodology
title: Historical F&O Universe Methodology — Eligibility Rules, Entry/Exit, Rebuilding Past Lists
domain: market-data
subdomain: derivatives
topics: [fo-universe, stock-derivatives, eligibility-criteria, survivorship-bias, point-in-time]
markets: [india]
asset_classes: [derivatives, equity]
tech_stack: [python]
doc_type: reference
sources: [https://nsearchives.nseindia.com/web/sites/default/files/inline-files/SEBI_Circular_30Aug2024.pdf, https://www.nseindia.com/static/products-services/equity-derivatives-selection-criteria, https://www.sebi.gov.in/sebi_data/meetingfiles/jul-2024/1720932411247_1.pdf]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-03-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [option-trader, technical-trader, coding-agents]
related: [../02-official-sources/fo-rules.md, ../17-quant/survivorship-bias.md, ../23-financial-data/point-in-time-data.md]
tags: [mwpl, mqsos, addv, product-success-framework, inclusion, exclusion]
---
# Historical F&O Universe Methodology — Eligibility Rules, Entry/Exit, Rebuilding Past Lists

## Summary
The set of stocks with futures and options changes over time: SEBI sets eligibility criteria
and the exchanges add and remove stocks by circular. Using today's F&O list for past years is a
survivorship bias ([survivorship](../17-quant/survivorship-bias.md)). A historical universe must
be rebuilt from dated inclusion and exclusion notices, not from today's criteria applied
backwards (the criteria themselves changed).

## Detailed explanation
| Item | Value | Marker |
|---|---|---|
| Latest revision found | SEBI circular 30 Aug 2024 (SEBI/HO/MRD/MRD-PoD-2/P/CIR/2024/116) | **[Changes often]** (later circulars not checked) |
| Median quarter-sigma order size (MQSOS) | raised from ₹25 lakh to ₹75 lakh, rolling 6 months | **[Changes often]** |
| Market-wide position limit (MWPL) | raised from ₹500 crore to ₹1,500 crore | **[Changes often]** |
| Average daily delivery value | ₹35 crore (reported by secondary sources) | **[Uncertain]** |
| Trading frequency | traded on at least 75% of trading days in the review period | **[Uncertain]** (from summaries) |
| Exit | a stock that fails the criteria for 3 continuous months leaves the segment | **[Fact]** (NSE criteria page) |
| Product Success Framework | extended to stock derivatives; reviewed monthly | **[Changes often]** |
| Earlier frameworks | 2012 and 2018 reviews | **[Fact]** |

Quarter-sigma order size: the order value needed to move the price by a quarter of a standard
deviation (NSE definition).

## How to rebuild a past list
1. Collect the exchange circulars that announce inclusions and exclusions (dated; effective
   from a stated expiry). Download them **manually** (NSE terms forbid automated collection).
2. Build intervals per stock: `valid_from` = first expiry the stock was available, `valid_to` =
   the effective exclusion date (exclusive).
3. Store it as a `universe-history.v1` file (`strategies universe import-csv`) with the
   circulars cited in `source_ref`; the backtest offers a stock only inside its interval.
4. Where months are missing, leave them uncovered: the manifest then reports the static-list
   fallback days, and the run stays marked survivorship-biased.

## Common mistakes
- Applying 2024 thresholds to 2015 data to "infer" membership.
- Forgetting that excluded stocks keep existing contracts until their expiry.
- Using today's lot sizes for past contracts (lot sizes are revised often).

## Sources
- SEBI circular 30 Aug 2024 (NSE copy): https://nsearchives.nseindia.com/web/sites/default/files/inline-files/SEBI_Circular_30Aug2024.pdf
- NSE equity derivatives selection criteria: https://www.nseindia.com/static/products-services/equity-derivatives-selection-criteria
- SEBI board meeting (Jul 2024): https://www.sebi.gov.in/sebi_data/meetingfiles/jul-2024/1720932411247_1.pdf
- Checked 2026-12-12 by web search; circular PDFs were not read in full: re-check thresholds
  before any use in code.
