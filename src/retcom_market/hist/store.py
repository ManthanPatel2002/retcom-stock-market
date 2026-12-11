"""Database access for schema ``hist`` (SQLAlchemy Core, parameterized only)."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import polars as pl
from sqlalchemy import Table, and_, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection, Engine

from retcom_market.hist import db, ddl
from retcom_market.hist.prices import IST, BarRow, to_paise
from retcom_market.hist.schedule import KEY_INDICES, NIGHTS, Task, periods
from retcom_market.md import bulk
from retcom_market.md import db as mddb

EQ_SERIES = ("EQ", "BE", "BZ", "SM", "ST")
CHUNK = 5000
LOCK_KEY = 815_150_015  # pg advisory lock: one hist runner at a time


def _t(model: type[db.Base]) -> Table:
    t = model.__table__
    assert isinstance(t, Table)  # noqa: S101 - declarative tables are Table
    return t


def _chunks(rows: Sequence[dict[str, Any]], n: int = CHUNK) -> Iterable[Sequence[dict[str, Any]]]:
    for i in range(0, len(rows), n):
        yield rows[i : i + n]


def split_symbol(sym: str) -> tuple[str, str]:
    """'RELIANCE-EQ' -> ('RELIANCE', 'EQ'); index names have no series."""
    base, sep, series = sym.rpartition("-")
    if sep and series.isalpha() and series.isupper() and 1 <= len(series) <= 3:
        return base, series
    return sym, ""


# ------------------------------------------------------------------ securities
def sync_securities(engine: Engine, today: date) -> dict[str, int]:
    """Copy today's NSE equities + NSE/BSE indices from md.instruments. New tokens are added,
    renames recorded, tokens missing from the master marked inactive (kept forever)."""
    i = mddb.Instrument
    with engine.connect() as c:
        rows = c.execute(
            select(i.exchange, i.token, i.kind, i.symbol, i.name).where(
                i.active,
                ((i.exchange == "NSE") & (i.kind == "EQ"))
                | ((i.exchange.in_(("NSE", "BSE"))) & (i.kind == "IDX")),
            )
        ).all()
    seen: list[dict[str, Any]] = []
    for ex, tok, kind, sym, name in rows:
        base, series = split_symbol(str(sym)) if kind == "EQ" else (str(sym), "")
        if kind == "EQ" and series not in EQ_SERIES:
            continue
        seen.append(
            {
                "exchange": ex,
                "token": str(tok),
                "kind": kind,
                "symbol": base,
                "series": series,
                "name": str(name)[:100],
                "first_seen": today,
                "last_seen": today,
                "active": True,
            }
        )
    s = _t(db.Security)
    added = renamed = 0
    with engine.begin() as c:
        before = {
            (r.exchange, r.token): (r.security_id, r.symbol, r.series)
            for r in c.execute(
                select(s.c.security_id, s.c.exchange, s.c.token, s.c.symbol, s.c.series)
            )
        }
        for ch in _chunks(seen):
            st = insert(s).values(list(ch))
            c.execute(
                st.on_conflict_do_update(
                    index_elements=["exchange", "token"],
                    set_={
                        "symbol": st.excluded.symbol,
                        "series": st.excluded.series,
                        "name": st.excluded.name,
                        "last_seen": st.excluded.last_seen,
                        "active": True,
                    },
                )
            )
        h = _t(db.SymbolHistory)
        ids = {
            (r.exchange, r.token): r.security_id
            for r in c.execute(select(s.c.security_id, s.c.exchange, s.c.token))
        }
        for r in seen:
            k = (r["exchange"], r["token"])
            old = before.get(k)
            if old is None:
                added += 1
            elif (old[1], old[2]) == (r["symbol"], r["series"]):
                continue
            else:
                renamed += 1
            c.execute(
                insert(h)
                .values(
                    security_id=ids[k], valid_from=today, symbol=r["symbol"], series=r["series"]
                )
                .on_conflict_do_nothing()
            )
        keys = {(r["exchange"], r["token"]) for r in seen}
        gone = [sid for k, (sid, _a, _b) in before.items() if k not in keys]
        if gone and seen:  # an empty master (failed sync) must not deactivate everything
            c.execute(update(s).where(s.c.security_id.in_(gone), s.c.active).values(active=False))
    return {"seen": len(seen), "added": added, "renamed": renamed, "inactive": len(gone)}


@dataclass(frozen=True)
class Sec:
    security_id: int
    exchange: str
    token: str
    kind: str
    symbol: str
    first_bar_1d: date | None


def get_security(c: Connection, security_id: int) -> Sec:
    s = _t(db.Security)
    r = c.execute(
        select(
            s.c.security_id, s.c.exchange, s.c.token, s.c.kind, s.c.symbol, s.c.first_bar_1d
        ).where(s.c.security_id == security_id)
    ).one()
    return Sec(*r)


def bulk_tokens(engine: Engine) -> set[tuple[str, str]]:
    """(exchange, token) covered by the md-bulk Parquet download (imported, not re-downloaded)."""
    return {(j.exchange, j.token) for j in bulk.universe(engine)}


def _traded_value_rank(c: Connection, ids: Sequence[int], days: int = 250) -> list[int]:
    """ids sorted by median daily traded value (close x volume) over the last ``days`` bars."""
    if not ids:
        return []
    rows = c.execute(
        text(
            "SELECT security_id, percentile_cont(0.5) WITHIN GROUP (ORDER BY close_p * volume) v "
            "FROM (SELECT security_id, close_p, volume, row_number() OVER "
            "(PARTITION BY security_id ORDER BY ts DESC) rn FROM hist.candles_1d "
            "WHERE security_id = ANY(:ids) AND ts > now() - interval '500 days') x "
            "WHERE rn <= :days GROUP BY security_id"
        ),
        {"ids": list(ids), "days": days},
    ).all()
    val = {int(r[0]): float(r[1] or 0) for r in rows}  # ranking only, not money maths
    return sorted(ids, key=lambda i: (-val.get(i, 0.0), i))


def universe(engine: Engine, name: str, exclude: set[tuple[str, str]]) -> list[int]:
    """security_ids of a universe, most liquid first, minus ``exclude`` (exchange, token)."""
    s = _t(db.Security)
    with engine.connect() as c:

        def q(*conds: Any) -> list[tuple[int, str, str, str, str]]:
            return [
                (int(r[0]), r[1], r[2], r[3], r[4])
                for r in c.execute(
                    select(s.c.security_id, s.c.exchange, s.c.token, s.c.symbol, s.c.series)
                    .where(*conds)
                    .order_by(s.c.security_id)
                )
            ]

        eq = q(s.c.kind == "EQ", s.c.exchange == "NSE", s.c.active, s.c.series.in_(EQ_SERIES))
        if name == "eq_all":
            rows = eq
        elif name == "idx_all":
            rows = q(s.c.kind == "IDX", s.c.active)
        elif name == "idx_key":
            keys = {k.lower() for k in KEY_INDICES}
            rows = [r for r in q(s.c.kind == "IDX", s.c.active) if r[3].lower() in keys]
        elif name in ("n500", "rest"):
            n500 = set(nifty500_ids(c, eq))
            rows = [r for r in eq if (r[0] in n500) == (name == "n500")]
        elif name == "delisted":
            rows = q(s.c.kind == "EQ", s.c.exchange == "NSE", s.c.active.is_(False))
        else:
            raise ValueError("unknown universe")
        ids = [r[0] for r in rows if (r[1], r[2]) not in exclude]
        return _traded_value_rank(c, ids) if name != "idx_key" else ids


def nifty500_ids(c: Connection, eq: Sequence[tuple[int, str, str, str, str]]) -> list[int]:
    """Latest imported NIFTY500 list; without one, the 500 most traded NSE equities."""
    m = _t(db.IndexMembership)
    latest = c.execute(select(func.max(m.c.as_of)).where(m.c.index_code == "NIFTY500")).scalar()
    if latest is not None:
        syms = set(
            c.execute(
                select(m.c.symbol).where(m.c.index_code == "NIFTY500", m.c.as_of == latest)
            ).scalars()
        )
        return [r[0] for r in eq if r[3] in syms and r[4] in ("EQ", "BE", "BZ")]
    return _traded_value_rank(c, [r[0] for r in eq if r[4] == "EQ"])[:500]


# ------------------------------------------------------------------ jobs
def plan_night(engine: Engine, night: int, exclude: set[tuple[str, str]]) -> int:
    """Insert pending jobs for ``night`` (jobs that already exist are left as they are)."""
    tasks: tuple[Task, ...] = NIGHTS[night]
    j = _t(db.Job)
    n = 0
    prio = 0
    with engine.begin() as c:
        if not tasks:  # final night: retry failures
            r = c.execute(
                update(j)
                .where(j.c.status == "failed")
                .values(status="pending", attempts=0, night=night)
            )
            n = int(r.rowcount or 0)
        rows: list[dict[str, Any]] = []
        for t in tasks:
            ids = universe(engine, t.universe, exclude)
            for p in periods(t):
                for sid in ids:
                    prio += 1
                    rows.append(
                        {
                            "night": night,
                            "priority": prio,
                            "security_id": sid,
                            "interval": t.interval,
                            "period": p,
                            "status": "pending",
                        }
                    )
        for ch in _chunks(rows):
            r = c.execute(
                insert(j)
                .values(list(ch))
                .on_conflict_do_nothing(index_elements=["security_id", "interval", "period"])
                .returning(j.c.id)
            )
            n += len(r.all())
        # A marker row makes "night N planned" visible even when every job already existed.
        c.execute(
            text(
                "INSERT INTO hist.jobs (night, priority, security_id, interval, period, status) "
                "SELECT :n, 0, min(security_id), 'PLAN', 'n' || :n, 'done' FROM hist.securities "
                "ON CONFLICT DO NOTHING"
            ),
            {"n": night},
        )
    return n


def planned_nights(engine: Engine) -> int:
    j = _t(db.Job)
    with engine.connect() as c:
        return int(c.execute(select(func.coalesce(func.max(j.c.night), 0))).scalar() or 0)


def pending_count(engine: Engine) -> int:
    j = _t(db.Job)
    with engine.connect() as c:
        q = select(func.count()).where(j.c.status == "pending", j.c.attempts < MAX_ATTEMPTS)
        return int(c.execute(q).scalar() or 0)


@dataclass(frozen=True)
class JobRow:
    id: int
    night: int
    security_id: int
    interval: str
    period: str
    attempts: int


MAX_ATTEMPTS = 4


def next_job(engine: Engine) -> JobRow | None:
    j = _t(db.Job)
    with engine.begin() as c:
        # Jobs whose run was killed (power off) MAX_ATTEMPTS times would stay pending forever and
        # block the next night: mark them failed (night 15 retries every failure).
        c.execute(
            update(j)
            .where(j.c.status == "pending", j.c.attempts >= MAX_ATTEMPTS)
            .values(status="failed", error="interrupted")
        )
        r = c.execute(
            select(j.c.id, j.c.night, j.c.security_id, j.c.interval, j.c.period, j.c.attempts)
            .where(j.c.status == "pending", j.c.attempts < MAX_ATTEMPTS)
            .order_by(j.c.night, j.c.priority, j.c.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).first()
        if r is None:
            return None
        c.execute(
            update(j)
            .where(j.c.id == r[0])
            .values(attempts=j.c.attempts + 1, updated_at=datetime.now(UTC))
        )
        return JobRow(r[0], r[1], r[2], r[3], r[4], r[5] + 1)


def finish_job(
    engine: Engine,
    job_id: int,
    status: str,
    *,
    calls: int = 0,
    rows: int = 0,
    rounded: int = 0,
    flags: int = 0,
    error: str = "",
) -> None:
    j = _t(db.Job)
    with engine.begin() as c:
        c.execute(
            update(j)
            .where(j.c.id == job_id)
            .values(
                status=status,
                calls=j.c.calls + calls,
                rows=rows,
                rounded=rounded,
                flags=flags,
                error=error[:80],
                updated_at=datetime.now(UTC),
            )
        )


def release_job(engine: Engine, job_id: int) -> None:
    """Back to pending without spending an attempt (rate limit / deadline)."""
    j = _t(db.Job)
    with engine.begin() as c:
        c.execute(
            update(j).where(j.c.id == job_id).values(status="pending", attempts=j.c.attempts - 1)
        )


def fail_job(engine: Engine, job: JobRow, error: str, calls: int) -> None:
    status = "failed" if job.attempts >= MAX_ATTEMPTS else "pending"
    finish_job(engine, job.id, status, calls=calls, error=error)


# ------------------------------------------------------------------ candles
_BAR_COLS = "security_id, ts, open_p, high_p, low_p, close_p, volume, vintage"


def upsert_bars(
    engine: Engine, security_id: int, rows: Sequence[BarRow], daily: bool, vintage: date
) -> int:
    """Bulk upsert: COPY into a session temp table, then one INSERT ... ON CONFLICT. ~50x faster
    than multi-row INSERT for the ~100k rows of a 1-minute security-year."""
    if not rows:
        return 0
    table = "candles_1d" if daily else "candles_1m"
    with engine.begin() as c:
        raw = c.connection.driver_connection
        assert raw is not None  # noqa: S101 - psycopg connection behind the pool
        with raw.cursor() as cur:
            cur.execute(
                "CREATE TEMP TABLE IF NOT EXISTS _hist_bars "
                "(LIKE hist.candles_1m INCLUDING DEFAULTS) ON COMMIT DELETE ROWS"
            )
            with cur.copy(f"COPY _hist_bars ({_BAR_COLS}) FROM STDIN") as cp:
                for r in rows:
                    cp.write_row(
                        (
                            security_id,
                            r.ts,
                            r.open_p,
                            r.high_p,
                            r.low_p,
                            r.close_p,
                            r.volume,
                            vintage,
                        )
                    )
            cur.execute(
                f"INSERT INTO hist.{table} ({_BAR_COLS}) SELECT {_BAR_COLS} FROM _hist_bars "  # noqa: S608 - table is one of two constants
                "ON CONFLICT (security_id, ts) DO UPDATE SET open_p = excluded.open_p, "
                "high_p = excluded.high_p, low_p = excluded.low_p, close_p = excluded.close_p, "
                "volume = excluded.volume, vintage = excluded.vintage"
            )
    return len(rows)


def refresh_first_bars(engine: Engine) -> None:
    """first_bar_1d = IST date of each security's first daily bar (listing proxy)."""
    with engine.begin() as c:
        c.execute(
            text(
                "UPDATE hist.securities s SET first_bar_1d = f.d FROM ("
                " SELECT security_id, (min(ts) AT TIME ZONE 'Asia/Kolkata')::date d"
                " FROM hist.candles_1d GROUP BY security_id) f"
                " WHERE f.security_id = s.security_id"
                " AND s.first_bar_1d IS DISTINCT FROM f.d"
            )
        )


def refresh_calendar(engine: Engine) -> int:
    """Trading days = days with a NIFTY 50 daily bar (exact for days actually traded)."""
    with engine.begin() as c:
        r = c.execute(
            text(
                "INSERT INTO hist.calendar (day, segment, kind, source) "
                "SELECT DISTINCT (c.ts AT TIME ZONE 'Asia/Kolkata')::date, 'NSE_EQ', "
                " CASE WHEN extract(isodow FROM (c.ts AT TIME ZONE 'Asia/Kolkata')) > 5"
                " THEN 'special' ELSE 'normal' END, 'nifty50_1d' "
                "FROM hist.candles_1d c JOIN hist.securities s USING (security_id) "
                "WHERE s.exchange = 'NSE' AND s.kind = 'IDX' AND s.token = '99926000' "
                "ON CONFLICT DO NOTHING"
            )
        )
        return int(r.rowcount or 0)


# ------------------------------------------------------------------ md-bulk Parquet lake
def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


PX_COLS = ["open", "high", "low", "close"]


def _lake_rows(df: pl.DataFrame) -> list[BarRow]:
    """Parquet (Decimal rupees) -> paise rows. Fast vectorised path when every price is a whole
    number of paise (SmartAPI: 2 decimals); otherwise the exact HALF_UP path row by row."""
    scaled = df.select([(pl.col(k) * 100).alias(k) for k in PX_COLS])
    whole = scaled.select([(pl.col(k) == pl.col(k).cast(pl.Int64)).all() for k in PX_COLS]).row(0)
    out = []
    if all(whole):
        ints = scaled.select([pl.col(k).cast(pl.Int64) for k in PX_COLS])
        for ts, v, (o, h, lo, cl) in zip(
            df["ts"].to_list(), df["volume"].to_list(), ints.iter_rows(), strict=True
        ):
            out.append(BarRow(ts if ts.tzinfo else ts.replace(tzinfo=UTC), o, h, lo, cl, int(v)))
        return out
    for ts, o, h, lo, cl, v in df.select(["ts", *PX_COLS, "volume"]).iter_rows():
        out.append(
            BarRow(
                ts if ts.tzinfo else ts.replace(tzinfo=UTC),
                to_paise(o)[0],
                to_paise(h)[0],
                to_paise(lo)[0],
                to_paise(cl)[0],
                int(v),
            )
        )
    return out


def import_lake(engine: Engine, root: Path, vintage: date) -> dict[str, int]:
    """Import changed md-bulk Parquet files (<root>/<EX>/<INTERVAL>/<token>/<year>.parquet).
    Unchanged files (same size + mtime) are skipped. Unknown tokens are skipped."""
    s, log_t = _t(db.Security), _t(db.ImportLog)
    out = {"files": 0, "rows": 0, "skipped": 0}
    with engine.connect() as c:
        ids = {
            (r[1], r[2]): int(r[0])
            for r in c.execute(select(s.c.security_id, s.c.exchange, s.c.token))
        }
        done = {
            r[0]: (int(r[1]), float(r[2]))
            for r in c.execute(select(log_t.c.path, log_t.c.size, log_t.c.mtime))
        }
    for p in sorted(root.glob("*/*/*/*.parquet")):
        ex, interval, token = p.parts[-4], p.parts[-3], p.parts[-2]
        if interval not in ("ONE_DAY", "ONE_MINUTE"):
            continue
        st = p.stat()
        key = str(p.relative_to(root))
        prev = done.get(key)
        if prev is not None and prev[0] == st.st_size and abs(prev[1] - st.st_mtime) < 1e-3:
            continue  # unchanged since the last import
        sid = ids.get((ex, token))
        if sid is None:
            out["skipped"] += 1
            continue
        df = pl.read_parquet(p).sort("ts")
        rows = _lake_rows(df)
        n = upsert_bars(engine, sid, rows, interval == "ONE_DAY", vintage)
        if interval == "ONE_MINUTE" and rows:
            rollup(engine, sid, rows[0].ts, rows[-1].ts + timedelta(minutes=1))
        with engine.begin() as c:
            stmt = insert(log_t).values(
                path=key,
                kind="md_bulk_parquet",
                size=st.st_size,
                mtime=round(st.st_mtime, 6),
                sha256=_sha256(p),
                rows=n,
                imported_at=datetime.now(UTC),
            )
            c.execute(
                stmt.on_conflict_do_update(
                    index_elements=["path"],
                    set_={
                        k: stmt.excluded[k]
                        for k in ("size", "mtime", "sha256", "rows", "imported_at")
                    },
                )
            )
        out["files"] += 1
        out["rows"] += n
    return out


# ------------------------------------------------------------------ maintenance
def compress_old_chunks(engine: Engine, older_than_days: int = 45) -> int:
    """Compress (or recompress partially written) chunks older than N days of every candle table.
    Runs after the night's downloads, so it never competes with the writers."""
    n = 0
    eng = engine.execution_options(isolation_level="AUTOCOMMIT")
    with eng.connect() as c:
        for t in db.HYPERTABLES:
            chunks = (
                c.execute(
                    text(
                        "SELECT show_chunks(CAST(:t AS regclass),"
                        " older_than => CAST(:d AS interval))"
                    ),
                    {"t": f"hist.{t}", "d": f"{older_than_days} days"},
                )
                .scalars()
                .all()
            )
            for ch in chunks:
                c.execute(
                    text("SELECT compress_chunk(CAST(:c AS regclass), if_not_compressed => true)"),
                    {"c": str(ch)},
                )
                n += 1
    return n


def rollup(engine: Engine, security_id: int, start: datetime, end: datetime) -> None:
    """Rebuild 5m, 15m, 1h bars of one security for [start, end) from its 1m bars. ``start`` is
    moved back to 00:00 IST of its day so a partial day is rebuilt whole."""
    a = datetime.combine(start.astimezone(IST).date(), datetime.min.time(), IST)
    with engine.begin() as c:
        for sql in ddl.ROLLUP_SQL:
            c.execute(text(sql), {"sid": security_id, "a": a, "b": end})


def rollup_all(engine: Engine) -> int:
    """Rebuild roll-ups for every security that has 1m bars, one security-year at a time."""
    with engine.connect() as c:
        pairs = c.execute(
            text(
                "SELECT security_id, extract(year FROM ts)::int y FROM hist.candles_1m"
                " GROUP BY 1, 2 ORDER BY 1, 2"
            )
        ).all()
    for sid, y in pairs:
        rollup(
            engine,
            int(sid),
            datetime(int(y), 1, 1, tzinfo=UTC),
            datetime(int(y) + 1, 1, 1, tzinfo=UTC),
        )
    return len(pairs)


def try_lock(c: Connection) -> bool:
    return bool(c.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": LOCK_KEY}).scalar())


def job_summary(engine: Engine) -> list[tuple[int, str, str, int, int, int]]:
    """(night, interval, status, jobs, calls, rows) excluding plan markers."""
    j = _t(db.Job)
    with engine.connect() as c:
        rows = c.execute(
            select(
                j.c.night,
                j.c.interval,
                j.c.status,
                func.count(),
                func.sum(j.c.calls),
                func.sum(j.c.rows),
            )
            .where(j.c.interval != "PLAN")
            .group_by(j.c.night, j.c.interval, j.c.status)
            .order_by(j.c.night, j.c.interval, j.c.status)
        ).all()
    return [
        (int(a), str(b), str(c_), int(d), int(e or 0), int(f or 0)) for a, b, c_, d, e, f in rows
    ]


def recent_errors(engine: Engine, since: datetime, limit: int = 10) -> list[tuple[str, int]]:
    j = _t(db.Job)
    with engine.connect() as c:
        rows = c.execute(
            select(j.c.error, func.count())
            .where(j.c.error != "", j.c.updated_at >= since)
            .group_by(j.c.error)
            .order_by(func.count().desc())
            .limit(limit)
        ).all()
    return [(str(a), int(b)) for a, b in rows]


def table_sizes(engine: Engine) -> list[tuple[str, int]]:
    with engine.connect() as c:
        out = []
        for t in ("candles_1d", "candles_1m"):
            b = c.execute(
                text("SELECT hypertable_size(CAST(:t AS regclass))"), {"t": f"hist.{t}"}
            ).scalar()
            out.append((t, int(b or 0)))
        return out


def coverage(engine: Engine) -> dict[str, int]:
    j = _t(db.Job)
    with engine.connect() as c:

        def cnt(*conds: Any) -> int:
            return int(
                c.execute(
                    select(func.count(func.distinct(j.c.security_id))).where(and_(*conds))
                ).scalar()
                or 0
            )

        return {
            "daily_done": cnt(j.c.interval == "ONE_DAY", j.c.status.in_(("done", "nodata"))),
            "minute_any": cnt(j.c.interval == "ONE_MINUTE", j.c.status == "done"),
        }


def ist_today(now: datetime | None = None) -> date:
    return (now or datetime.now(UTC)).astimezone(IST).date()


# ------------------------------------------------------------- daily incremental (after night 15)
INC_PREFIX = "d"


def plan_incremental(engine: Engine, today: date, night: int, exclude: set[tuple[str, str]]) -> int:
    """One daily + one 1-minute top-up job per active security for ``today``."""
    j = _t(db.Job)
    period = f"{INC_PREFIX}{today:%Y%m%d}"
    ids = universe(engine, "eq_all", exclude) + universe(engine, "idx_all", exclude)
    rows = [
        {
            "night": night,
            "priority": k,
            "security_id": sid,
            "interval": iv,
            "period": period,
            "status": "pending",
        }
        for k, sid in enumerate(ids)
        for iv in ("ONE_DAY", "ONE_MINUTE")
    ]
    n = 0
    with engine.begin() as c:
        for ch in _chunks(rows):
            r = c.execute(
                insert(j)
                .values(list(ch))
                .on_conflict_do_nothing(index_elements=["security_id", "interval", "period"])
                .returning(j.c.id)
            )
            n += len(r.all())
    return n


def closes_since(engine: Engine, security_id: int, since: datetime) -> dict[datetime, int]:
    t = _t(db.Candle1d)
    with engine.connect() as c:
        return {
            r[0]: int(r[1])
            for r in c.execute(
                select(t.c.ts, t.c.close_p).where(t.c.security_id == security_id, t.c.ts >= since)
            )
        }


def last_minute_ts(engine: Engine, security_id: int) -> datetime | None:
    t = _t(db.Candle1m)
    with engine.connect() as c:
        v = c.execute(select(func.max(t.c.ts)).where(t.c.security_id == security_id)).scalar()
    return v if isinstance(v, datetime) else None


def reset_history(engine: Engine, security_id: int, night: int) -> int:
    """Prices were re-adjusted by the source (split/bonus): queue the security's full daily and
    1-minute history again; the new download overwrites with a newer vintage."""
    j = _t(db.Job)
    with engine.begin() as c:
        r = c.execute(
            update(j)
            .where(
                j.c.security_id == security_id,
                j.c.interval.in_(("ONE_DAY", "ONE_MINUTE")),
                ~j.c.period.like(f"{INC_PREFIX}%"),
            )
            .values(status="pending", attempts=0, night=night)
        )
        return int(r.rowcount or 0)
