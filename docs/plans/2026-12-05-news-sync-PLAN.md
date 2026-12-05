# PLAN — Near-real-time news sync (stock-market repo) — APPROVED 5 Dec 2026, IMPLEMENTED

Knowledge used: `knowledge/news/` (sources-us-global, sources-india, primary-sources, economic-calendar,
news-impact-playbook, NEWS-CHECK-WORKFLOW), `knowledge/20-recommendation-playbooks/data-inputs-catalogue.md`
(point-in-time fields, NSE access note), `knowledge/15-sectors/` (sector keywords).

## 1. Ownership (recommendation)
| Part | Where | Why |
|---|---|---|
| Connectors, scheduler, normalise/dedup, tagging, calendar sync, query API + CLI | `stock-market/src/retcom_market/news/` | Your default. Market-data ingestion already lives here; the backend imports this package |
| Storage | Same PostgreSQL as backend (docker `db`), **own schema `news`** | Keeps news tables apart from backend's `public` tables |
| Migrations | **Own Alembic env in stock-market** (`stock-market/migrations/`, version table `news.alembic_version`) | Two Alembic trees can't share one `alembic_version` table. A separate schema + version table avoids coupling releases. (Alternative: put models/migrations in backend; I don't recommend it, because ingestion and its schema would then live in different repos.) |
Backend API endpoints and UI stay out of scope; later the backend calls `retcom_market.news.query`.

## 2. Sources (official first). Probed 5 Dec 2026 with a generic UA; robots.txt checked
| Source | Access | Region / tier | Poll |
|---|---|---|---|
| RBI press releases + notifications | RSS `rbi.org.in/pressreleases_rss.xml`, `notifications_rss.xml` | IN / 1 | 2 min |
| SEBI | RSS `sebi.gov.in/sebirss.xml` | IN / 1 | 2 min |
| Federal Reserve press releases | RSS `federalreserve.gov/feeds/press_all.xml` | US / 1 | 2 min |
| BLS latest releases | RSS `bls.gov/feed/bls_latest.rss` | US / 1 | 2 min |
| BEA releases | RSS `apps.bea.gov/rss/rss.xml` | US / 1 | 5 min |
| EIA | RSS `eia.gov/rss/todayinenergy.xml` | Global / 1 | 15 min |
| ECB press | RSS `ecb.europa.eu/rss/press.html` | Global / 1 | 10 min |
| Economic Times markets (+ economy feed) | RSS | IN / 3 | 2 min |
| Mint markets | RSS | IN / 3 | 3 min |
| BusinessLine markets | RSS | IN / 3 | 5 min |
| CNBC markets / economy | RSS | US / 3 | 3 min |
| **Calendar**: BLS schedule | ICS `bls.gov/schedule/news_release/bls.ics` | US | daily |
| **Calendar**: FOMC dates | Fed calendar page (published a year ahead) → checked-in TOML with source URL, weekly parse check | US | weekly |
| **Calendar**: RBI MPC, India CPI/GDP/IIP/WPI, Budget, GST | Checked-in TOML from RBI's MPC schedule and the MoSPI advance release calendar (PDF; manual update) | IN | manual + reminder |
| **Actuals**: US CPI, NFP, unemployment | BLS public API v2 (`BLS_API_KEY` optional, env only), polled every 2 min for 30 min after release | US | event-driven |
| **Actuals**: India | Phase 1: CLI `calendar set-actual` (from MoSPI/RBI press release); automate later | IN | manual |
**Skipped (no allowed automated access)**:
- **NSE announcements/RSS**: times out for non-browser clients. I'll build the connector but leave it **disabled** in config; it can be enabled only if NSE serves it.
- **BSE**, **PIB**, **Moneycontrol**, **Business Standard**: HTTP 403 to automated clients. I won't evade bot protection.
- **Reuters**: no public RSS. **Bloomberg/WSJ/FT**: paywalled, so not in phase 1.
- **Investing.com / Trading Economics**: terms forbid scraping, or the API is paid. **CME FedWatch**: no free API.
- **SEC EDGAR**: its access policy requires a contact e-mail in the User-Agent. Skip unless you provide one via env.
Politeness: conditional GET (ETag/If-Modified-Since), ≤ 1 request per source per interval, a per-host rate limit, and a UA of `retcom-newsbot/0.1` (no personal data).

## 3. Data model (schema `news`, SQLAlchemy 2 ORM, UTC `timestamptz`)
- `sources`: id, key, name, kind (rss/ics/api), url, region, tier, interval_s, enabled, etag, last_modified, last_success_at, consecutive_failures.
- `items`: id, source_id, external_id, url (canonical), url_hash (unique), title (≤ 500), summary (≤ 2,000, plain text after sanitising), published_at, fetched_at, region, tier, raw_categories[], categories[], impact (high/medium/low), impact_reason, sectors[], symbols[] (e.g. `NSE:INFY`), duplicate_of (nullable), created_at. Headline, summary, link and metadata only; no article bodies.
- `raw_items`: id, source_id, fetched_at, external_id, payload (jsonb of validated fields). **Retention 30 days.**
- `fetch_runs`: source_id, started_at, duration_ms, status, fetched, new, error_type (no URLs with keys). Retention 14 days.
- `calendar_events`: id, event_key (e.g. `US_CPI`, `IN_RBI_MPC`), title, country, category, impact, scheduled_at (UTC), period, unit, consensus/actual/previous (`Numeric`, Decimal), status (scheduled/released/revised), source_url, updated_at; unique (event_key, scheduled_at).
- Indexes: items(published_at desc); items(impact, published_at desc); GIN on symbols, sectors, categories; unique (source_id, external_id); calendar(scheduled_at), calendar(impact, scheduled_at).

## 4. Pipeline and tagging (deterministic rules first; rule tables in code, from the knowledge base)
1. **Fetch** (httpx async, 10 s timeout, 2 MB size cap) → **parse** with `defusedxml` (no XXE) → **validate** with strict Pydantic (`extra="forbid"`; URL http(s) only; lengths; required times) → **sanitise** HTML to plain text (`nh3` strip-all + entity unescape).
2. **Normalise**: canonical URL (strip `utm_*` etc.), published time → UTC (missing → fetched time and flagged), region from source.
3. **Dedup**: exact url_hash; then title similarity (`rapidfuzz` token_set_ratio ≥ 90) against items from the last 48 h → `duplicate_of` set (keep the higher-tier source as primary).
4. **Category**: keyword/regex rules + source defaults (RBI → monetary_policy/regulation; BLS → inflation/jobs, etc.). Categories: monetary_policy, inflation, jobs, growth, fiscal_budget, geopolitics, elections, government_policy, regulation, earnings, corporate_action, management_change, m_and_a, credit_rating, order_win, commodities, fx_rates, markets_general.
5. **Impact** (impact playbook + calendar): **high** if a tier-1 source and category ∈ {monetary_policy, inflation, jobs, growth, fiscal_budget}, or within ±3 h of a High calendar event on a matching topic, or high-impact keywords ("repo rate", "FOMC", "rate hike", "war", "sanctions"…). **Medium** for SEBI/RBI regulation, Nifty 50 company results/M&A/rating changes, oil/OPEC. Otherwise **low**. The rule that fired is stored in `impact_reason`.
6. **Symbols**: company-name/alias → symbol map loaded from a CSV (`data/reference/symbols.csv`, columns symbol, exchange, name, aliases, sector). Committed seed: Nifty 50. A full list can be added from an exchange download you place there. Word-boundary matching, minimum alias length, stop-list for ambiguous names.
7. **Sectors**: from matched symbols, plus sector keyword rules (from `knowledge/15-sectors`).

## 5. Scheduler
asyncio loop, one task per source; jitter ±10%; per-source exponential backoff on failure (×2 up to 30 min); circuit breaker after 5 failures (retry every 30 min); per-host semaphore + minimum spacing; a failure is caught and logged per source, so other sources keep running; graceful shutdown on SIGINT/SIGTERM. Daily retention job.

## 6. Libraries to add (pinned; `pip-audit` before merge)
`httpx` (async HTTP, timeouts, MockTransport for tests), `pydantic` + `pydantic-settings` (strict schemas, env config; same as backend), `sqlalchemy` 2 + `psycopg[binary]` + `alembic` (same stack as backend), `defusedxml` (safe XML), `nh3` (HTML sanitising, maintained Rust-based), `rapidfuzz` (fast title similarity), `icalendar` (BLS ICS). Dev: `mypy` (strict; repo has none yet), `pytest-asyncio`. Logging: stdlib `logging` with a small JSON formatter (no new dep). Pinned versions in a lock file (`requirements.lock` via `pip-compile`, or pinned `==` in pyproject). Which one do you prefer? Default: pinned `==` plus `pip freeze` lock.

## 7. Query interface and CLI
`retcom_market.news.query`: `latest_news(session, *, impact=None, region=None, symbol=None, sector=None, category=None, since=None, limit=50)` and `upcoming_events(session, *, days=14, min_impact="high", country=None)`, both returning frozen dataclasses.
CLI `python -m retcom_market.news`: `run` (scheduler), `once` (single pass), `latest …`, `events …`, `calendar set-actual …`, `prune`, `sources` (status).

## 8. Phases and test plan
| Phase | Deliverable | Tests |
|---|---|---|
| P1 | deps, settings, logging, models, Alembic env + migration 0001 | migration up/down on the test DB |
| P2 | connector interface + RSS/ICS/BLS-API connectors from TOML config | per-connector fixtures (synthetic samples shaped like each real feed; no live network), malformed XML, XXE attempt, oversize, timeout |
| P3 | normalise, sanitise, dedup | HTML/script stripping, URL canonicalisation, timezone handling, duplicate detection |
| P4 | tagging (category/impact/sectors/symbols) | rule tables per category, impact edge cases, ambiguous names |
| P5 | scheduler | fake clock: intervals, backoff, circuit breaker, failure isolation |
| P6 | calendar sync + actuals | ICS parsing, upsert, actual updates |
| P7 | storage repo + query + CLI + retention | DB integration tests (`TEST_DATABASE_URL`, Postgres test DB from backend docker; skipped if unset) |
| P8 | README "how to run", NOTES, ARCHITECTURE/DECISIONS lines | ruff, mypy --strict, pytest all green |

## Status (5 Dec 2026)
- [x] P1 deps (pinned, pip-audit clean), settings, JSON logging, models, Alembic env + 0001
- [x] P2 connector interface + RSS/Atom connector from TOML config
- [x] P3 normalise, sanitise, dedup
- [x] P4 tagging
- [x] P5 scheduler (+ user requirement: 08:00–17:00 IST window, overnight slow polling, 08:00 catch-up, `--always`)
- [x] P6 calendar sync + BLS actuals
- [x] P7 store, query, CLI (`digest` added for the morning check), retention
- [x] P8 README, NOTES, ARCHITECTURE/DECISIONS, systemd unit
Changes from the plan: BLS "latest" feed (one rolling item) replaced by per-release feeds (CPI, jobs, PPI, JOLTS);
ET stocks, Mint/BusinessLine economy feeds added; config files live in `news/defaults/`; symbols seed in
`news/defaults/symbols.csv`; tier-1 "high" limited to release headlines after a dry run on real feeds; items
older than 30 days skipped; BEA schedule skipped (no machine-readable calendar).

## Decisions (answered: all approved)
1. Approve the **separate `news` schema + own Alembic env in stock-market** (or move migrations to backend).
2. Approve the source list and the **skipped list**. Do you want SEC EDGAR (needs a contact e-mail in env) or a BLS API key?
3. Lock-file style (default: pinned versions in pyproject + `pip freeze` lock).
