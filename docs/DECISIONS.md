# Decisions (newest first, one line each)
- 2026-12-05: Advisor: LLM reasons, Python computes. Recs only via `advisor rec submit` (risk veto final). Evidence = backtest OOS stats until ≥30 paper trades; OOS ≥30 trades with negative expectancy → strategy vetoed. SQLite dev fallback when DATABASE_URL unset (Postgres approved). Scheduling = systemd timers + `claude -p` with $ caps; intraday LLM runs skipped without a broker token.
- 2026-12-05: Advisor design approved (all 7 defaults). NSE ToU forbids automated collection; 23 official NSE RSS feeds added disabled (CDN blocks non-browser clients) + `news probe`. No browser automation or UA spoofing for NSE. NSE-only reports (FII/DII, participant OI, deals) via manual import until a legal feed works.
- 2026-12-05: News sync lives here; storage = backend Postgres, own schema `news` + own Alembic env. Official RSS/APIs only; 403/timeout/paywalled sources skipped, no bot-evasion.
- 2026-12-05: News tagging is deterministic rules (impact playbook), not an LLM; impact reason stored per item. Tier-1 "high" only for release headlines.
- 2026-12-05: Scheduler window 08:00–17:00 IST at full speed, 30 min overnight, catch-up at 08:00; `--always` for 24/7.
- 2026-12-05: Deps pinned `==` in pyproject + `requirements.lock` (pip freeze); mypy strict added.
- 2026-12-04: First data source: yfinance (free, unofficial, ~15 min delay). Provider interface so it can be swapped for a broker API.
- 2026-12-04: Separate repo for market data + strategies. Python 3.12, pytest, ruff. Money as Decimal.
