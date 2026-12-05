# Retcom stock-market

Market data, news and strategy signals for Retcom (Python 3.12+). Used by the backend as a library.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q            # DB tests run only when TEST_DATABASE_URL is set
ruff check . && ruff format --check . && mypy
```

## News sync (near real time)

Pulls Indian, US and global market news, official announcements and the economic calendar,
tags each item (category, impact, sectors, NSE symbols) and stores it in PostgreSQL
(schema `news`). Code: `src/retcom_market/news/`. Design and source decisions: `PLAN.md`.

### Setup (once)
1. Start PostgreSQL. The backend's container works: `cd ../backend && docker compose up -d db`.
2. Create `stock-market/.env` (git-ignored) with:
   ```
   DATABASE_URL=postgresql+psycopg://<user>:<password>@127.0.0.1:5433/<db>
   # optional: higher BLS API limits (https://data.bls.gov/registrationEngine/)
   BLS_API_KEY=
   LOG_LEVEL=INFO
   ```
3. Create the tables: `alembic upgrade head` (own version table `news.alembic_version`;
   independent of the backend's migrations).

### Run
```bash
python -m retcom_market.news run            # scheduler: fast 08:00-17:00 IST, every 30 min overnight
python -m retcom_market.news run --always   # 24/7 at full speed
python -m retcom_market.news once           # one pass over all sources + calendar
```
To keep it running every day (and after reboot), install the systemd user service:
see the header of `deploy/retcom-news.service`.

How the day works:
- **Overnight (17:00–08:00 IST)**: every source is polled every 30 minutes, so US/Europe news is
  collected while India sleeps.
- **08:00 IST**: every source runs at once (morning catch-up). Then `digest` shows everything since
  the last Indian close (15:30 IST previous weekday).
- **08:00–17:00 IST**: official sources and fast media every 2 minutes, others every 3–15 minutes.
- US data actual values (CPI, payrolls, PPI) are filled from the BLS API right after release.

### Read
```bash
python -m retcom_market.news digest                      # morning check: since last India close
python -m retcom_market.news latest --min-impact high    # last 24 h, high only
python -m retcom_market.news latest --symbol INFY --hours 72
python -m retcom_market.news latest --sector banks --region IN --json
python -m retcom_market.news events --days 14            # upcoming high-impact events (IST)
python -m retcom_market.news sources                     # health of each source
```
Indian actual values are entered by hand after the official release:
```bash
python -m retcom_market.news calendar set --key IN_CPI --date 2026-12-14 --actual 5.90
```
Hand-maintained calendar (FOMC, RBI MPC, India CPI/GDP/IIP/WPI, Budget):
`src/retcom_market/news/defaults/calendar.toml` (review monthly; `status = "tentative"` = not yet
confirmed). Sources: `defaults/sources.toml`. Company-name → symbol map: `defaults/symbols.csv`
(Nifty 50-style seed; pass `--symbols <csv>` for a fuller list).
Retention: `raw_items` 30 days, `fetch_runs` 14 days (daily job, or `prune`). News items are kept.

### Python API (backend / advisor agent)
```python
from retcom_market.news import query
from retcom_market.news.models import Impact

with session_factory() as s:
    digest = query.overnight_digest(s)  # 08:00 IST routine
    high = query.latest_news(s, min_impact=Impact.HIGH, since=...)
    infy = query.latest_news(s, symbol="INFY", limit=20)
    events = query.upcoming_events(s, days=14)  # feed NEWS-CHECK-WORKFLOW step 1
```
Every record carries the original URL, source, tier and UTC times: cite them; never treat a
summary as the source (`knowledge/news/news-impact-playbook.md` §7).

### Sources skipped (no allowed automated access, checked 5 Dec 2026)
NSE announcements (times out for non-browser clients; connector present but `enabled = false`),
BSE, PIB, Moneycontrol, Business Standard (HTTP 403), Reuters (no public RSS), Bloomberg/WSJ/FT
(paywall), Investing.com / Trading Economics / CME FedWatch (terms or paid API), SEC EDGAR (needs a
contact e-mail; not configured), BEA release schedule (no machine-readable calendar; BEA releases
still arrive as news).

### Safety notes
Feeds are untrusted: XML parsed with `defusedxml` (no DTD/entities), every entry validated with
strict Pydantic schemas, HTML stripped to plain text with `nh3`, URLs must be http(s), 2 MB size
cap and 10 s timeout per request, HTTPS-only sources, ≥ 2 s between requests to the same host,
conditional GET. Only headline, short summary, link and metadata are stored. Stored text is plain
text: escape it when rendering. Logs are JSON lines with per-source counts, latency and error kind
(no secrets, no full bodies).
