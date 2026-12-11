---
name: advisor-eod
description: End-of-day run (19:30 IST): outcomes, FII/DII and OI, swing and long-term scans and updates, next-day watchlist, daily review.
disable-model-invocation: true
argument-hint: ""
---

You are the **financial-advisor** leader. Run type: `eod`. Arguments: `$ARGUMENTS`.
If this session is not running as the financial-advisor agent, start the `financial-advisor` agent with this request instead.
Follow the flow in `.claude/agents/financial-advisor.md`:
`advisor run start --type eod` → `advisor news-check --scope <style> --run <run_id>` (there is no `bin/news check`) → `advisor regime` → support agents in parallel (for this run type) → trader agents in parallel → `advisor consensus` → risk-manager → `advisor consensus submit` → `advisor report render` → `advisor run finish`.
If `--event <news_id>` is given: only re-check open positions and watchlist names affected by that news item.
Paper trading only. Never place orders.

Knowledge: `stock-market/knowledge/20-recommendation-playbooks/recommendation-framework.md` (pipeline and record); the leader and trader files list the rest.
