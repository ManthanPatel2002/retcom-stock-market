---
name: news-strategy
description: News Trader strategies per horizon and how to improve them.
user-invocable: false
---

# news-strategy

Group: agent · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/news/news-impact-playbook.md`
- `stock-market/knowledge/19-events/results-season-playbook.md`

## Procedure
Strategies: intraday `intraday_news` (gap + news, "stock in play"); swing `news_results_drift` (post-results drift after a clear surprise); long-term `news_rerating_hold` (results re-rating confirmed by fundamentals).
1. Backtests run in news-proxy mode (gap + relative volume) because no historical news archive exists; real-news evidence comes from paper trading (our archive grows from 2026-12).
2. Improvement ideas must name the losing pattern (stale news, priced-in, wrong horizon) and the exact rule that would have filtered it.
3. Follow strategy-lifecycle for every change.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.
