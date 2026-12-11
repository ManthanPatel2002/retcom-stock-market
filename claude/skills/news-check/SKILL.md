---
name: news-check
description: Run the NEWS-CHECK workflow before any idea: scheduled high-impact events, current news state, company/sector news, decide effect, record the check.
user-invocable: false
---

# news-check

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/news/NEWS-CHECK-WORKFLOW.md`
- `stock-market/knowledge/news/news-impact-playbook.md`
- `stock-market/knowledge/news/economic-calendar.md`
- `stock-market/knowledge/19-events/event-calendar.md`

## Procedure
1. Scope: style + holding window + symbols (Step 0).
2. `stock-market/bin/advisor news-check --scope <style> --symbols A,B --window-days N`. It returns events in the window, the high-impact digest since the last close, per-symbol items, and source health.
3. Apply `news/NEWS-CHECK-WORKFLOW.md` Step 4:
   - A high-impact event inside the window → event mode (size × 0.5, or no new trades in the last hour or before the release).
   - Stock news against the idea → drop it, or wait for confirmation.
   - Only tier-3 media → it can't be the main reason.
4. Record (Step 5): `news_check` block = events, items (ids), decision, sources down. Every report includes it.
5. If the news sync is down or stale (> 30 min in market hours), put it in `missing_data` and lower confidence by one band.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.
