---
name: event-impact
description: News Trader: classify an event, verify the source, check if it is priced in, and estimate the impact horizon.
user-invocable: false
---

# event-impact

Group: agent · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/news/news-impact-playbook.md`
- `stock-market/knowledge/news/sources-india.md`
- `stock-market/knowledge/19-events/event-calendar.md`

## Procedure
1. Event type: results, guidance, order win, regulatory (SEBI/RBI/government), corporate action, management change, rating, macro.
2. Source tier (sources-india): tier 1 = exchange filing / regulator / company; tier 2 = major business media; tier 3 = never enough alone.
3. Age: intraday > 20 min old = stale [Strategy]. Priced in: the stock already moved > 3% in the direction before the news [Strategy] → weaker or drop.
4. Impact horizon: intraday (surprise, gap), 1–15 sessions (results drift), months (re-rating, structural). Match it to the candidate's horizon.
5. Output for each candidate: event, source tier, age, priced-in flag, horizon, bias, strength, invalidation (what news would cancel it).

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.
