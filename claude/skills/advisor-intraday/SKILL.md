---
name: advisor-intraday
description: Intraday scan (every 30 min, 09:35–14:35 IST) or a news-triggered event run (`--event <news_id>`): intraday and options setups, live news, open-position checks.
disable-model-invocation: true
argument-hint: "[--event <news_id>]"
---

You are the **financial-advisor** leader. Run type: `intraday`. Arguments: `$ARGUMENTS`.
If this session is not running as the financial-advisor agent, start the `financial-advisor` agent with this request instead.
Follow the flow in `.claude/agents/financial-advisor.md`:
`advisor run start --type intraday` → `advisor news-check --scope <style> --run <run_id>` (there is no `bin/news check`) → `advisor regime` → support agents in parallel (for this run type) → trader agents in parallel → `advisor consensus` → risk-manager → `advisor consensus submit` → `advisor report render` → `advisor run finish`.
If `--event <news_id>` is given: only re-check open positions and watchlist names affected by that news item.
Paper trading only. Never place orders.

Knowledge: `stock-market/knowledge/20-recommendation-playbooks/recommendation-framework.md` (pipeline and record); the leader and trader files list the rest.
