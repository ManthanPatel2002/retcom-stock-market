# Production image for the stock-market services (md live feed, news sync, cron jobs, migrations).
# Dependencies: requirements-prod.lock (pinned + hashed, no dev tools; regenerate with
#   uv pip compile --universal --python-version 3.12 --generate-hashes pyproject.toml -o requirements-prod.lock).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MD_DATA_DIR=/data/md ADVISOR_DATA_DIR=/data/advisor ADVISOR_REPORTS_DIR=/data/reports \
    ADVISOR_INBOX_DIR=/data/inbox
WORKDIR /app

COPY requirements-prod.lock ./
RUN pip install --require-hashes -r requirements-prod.lock

COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-deps .

COPY alembic.ini ./
COPY migrations ./migrations

RUN useradd --create-home --uid 10001 app && mkdir -p /data && chown app /data
USER app
VOLUME ["/data"]

# Default: news sync. docker-compose.prod.yml (backend repo) sets the command per service.
CMD ["python", "-m", "retcom_market.news", "run"]
