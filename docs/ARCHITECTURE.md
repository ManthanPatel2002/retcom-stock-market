# Architecture
- `models.py` — `Quote` (Decimal price + ISO currency + UTC time), `Exchange` (NSE/BSE).
- `providers/` — `QuoteProvider` protocol; `YahooQuoteProvider` (float → Decimal via str, 2 dp HALF_UP at input).
- `errors.py` — `MarketDataError`, `QuoteNotFoundError`.
- `news/` — news sync (see README "News sync"): `connectors/` (RSS/Atom, defusedxml + strict
  Pydantic) → `normalize` (nh3 plain text, canonical URL, UTC) → `tagging` (rules: category, impact,
  sectors, symbols) → `store` (SQLAlchemy, schema `news`, dedup by URL + title similarity) ←
  `scheduler` (asyncio, per-source interval, backoff, circuit breaker, 08:00–17:00 IST window).
  `calendar_sync` (BLS ICS, manual TOML, BLS API actuals), `query` (read API), `cli`. Migrations in
  `migrations/` (own Alembic env, `news.alembic_version`).
- Used by the backend as a library (`pip install -e ../stock-market`).
- `advisor/` — Financial Advisor engine (design: ../ARCHITECTURE.md; how-to: ADVISOR-HOW-TO.md):
  `rules` (dated charges/lots/expiry/holidays/repo) · `costs` · `indicators` · `regime` · `scan` (S1/S2 swing,
  long-term P3) · `options` (PCR, max pain, IV rank, liquidity, debit spreads) · `fundamentals` (scorecard) ·
  `risk` (sizing + vetoes) · `confidence` · `models` (strict Pydantic records) · `paper` (fill simulator) ·
  `perf` (metrics, agent scores, phase gate) · `backtest` (walk-forward, gates 2–3) · `newscheck` (reuses news) ·
  `data/` (Angel One daily/options for India, Yahoo for global cues + fundamentals, manual NSE imports) · `db`/`store` (schema `advisor`, migration 0002;
  SQLite fallback for dev) · `report` · `cli` (`bin/advisor`). Agents/skills/commands live in `../.claude/`.
