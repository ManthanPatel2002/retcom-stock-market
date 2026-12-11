"""TimescaleDB DDL for schema ``hist`` beyond plain tables: hypertables, compression settings,
derived-timeframe views, roll-up SQL and convenience views in rupees.
Used by migration 0005 and by the DB tests. All names are constants from ``db`` (no user input)."""

# ruff: noqa: S608 - every SQL string here is built only from module constants (no input).
from __future__ import annotations

from retcom_market.hist.db import (
    DAILY_VIEWS,
    HYPERTABLES,
    INTRADAY_VIEWS,
    ORIGIN_0915,
    ROLLUPS,
    SCHEMA,
)

_COLS = (
    "first(open_p, ts) AS open_p, max(high_p) AS high_p, min(low_p) AS low_p, "
    "last(close_p, ts) AS close_p, sum(volume)::bigint AS volume, max(vintage) AS vintage"
)


def hypertable_sql() -> list[str]:
    out = []
    for table, chunk in HYPERTABLES.items():
        out.append(
            f"SELECT create_hypertable('{SCHEMA}.{table}', by_range('ts', INTERVAL '{chunk}'),"
            " if_not_exists => TRUE, migrate_data => TRUE)"
        )
        # No compression *policy*: the nightly runner compresses finished chunks itself, so a
        # policy job never competes with the backfill writing into the same chunk.
        out.append(
            f"ALTER TABLE {SCHEMA}.{table} SET (timescaledb.compress,"
            " timescaledb.compress_segmentby = 'security_id',"
            " timescaledb.compress_orderby = 'ts')"
        )
    return out


def _bucket(width: str) -> str:
    return f"time_bucket(INTERVAL '{width}', ts, origin => TIMESTAMPTZ '{ORIGIN_0915}')"


def view_sql() -> list[str]:
    out = []
    for name, src, width in INTRADAY_VIEWS:
        out.append(
            f"CREATE OR REPLACE VIEW {SCHEMA}.{name} AS SELECT security_id, {_bucket(width)} AS ts,"
            f" {_COLS} FROM {SCHEMA}.{src} GROUP BY security_id, 2"
        )
    for name, width in DAILY_VIEWS:
        out.append(
            f"CREATE OR REPLACE VIEW {SCHEMA}.{name} AS SELECT security_id,"
            f" time_bucket(INTERVAL '{width}', ts, 'Asia/Kolkata') AS ts, {_COLS}"
            f" FROM {SCHEMA}.candles_1d GROUP BY security_id, 2"
        )
    return out


def rollup_sql(target: str, source: str, width: str) -> str:
    """Rebuild ``target`` buckets from ``source`` for one security and [:a, :b). Upsert, so a
    re-run (or a re-adjusted download) overwrites the same buckets."""
    return (
        f"INSERT INTO {SCHEMA}.{target} (security_id, ts, open_p, high_p, low_p, close_p, volume,"
        f" vintage) SELECT security_id, {_bucket(width)} AS b, {_COLS}"
        f" FROM {SCHEMA}.{source} WHERE security_id = :sid AND ts >= :a AND ts < :b"
        " GROUP BY security_id, 2"
        " ON CONFLICT (security_id, ts) DO UPDATE SET open_p = excluded.open_p,"
        " high_p = excluded.high_p, low_p = excluded.low_p, close_p = excluded.close_p,"
        " volume = excluded.volume, vintage = excluded.vintage"
    )


ROLLUP_SQL: tuple[str, ...] = tuple(rollup_sql(t, s, w) for t, s, w in ROLLUPS)


def rupee_view_sql() -> list[str]:
    """``hist.v_candles_1d`` / ``v_candles_1m``: symbol + prices as NUMERIC rupees (for humans)."""
    out = []
    for tf in ("1d", "1m"):
        out.append(
            f"CREATE OR REPLACE VIEW {SCHEMA}.v_candles_{tf} AS SELECT s.symbol, s.exchange, "
            "c.security_id, c.ts, (c.ts AT TIME ZONE 'Asia/Kolkata') AS ts_ist, "
            "(c.open_p / 100.0)::numeric(18, 2) AS open,"
            " (c.high_p / 100.0)::numeric(18, 2) AS high,"
            " (c.low_p / 100.0)::numeric(18, 2) AS low,"
            " (c.close_p / 100.0)::numeric(18, 2) AS close, "
            "c.volume, c.vintage "
            f"FROM {SCHEMA}.candles_{tf} c JOIN {SCHEMA}.securities s USING (security_id)"
        )
    return out


def drop_derived_sql() -> list[str]:
    names = [f"v_candles_{tf}" for tf in ("1d", "1m")]
    names += [n for n, _s, _w in INTRADAY_VIEWS] + [n for n, _w in DAILY_VIEWS]
    return [f"DROP VIEW IF EXISTS {SCHEMA}.{n}" for n in names]
