"""hist end-to-end on TimescaleDB with a fake SmartAPI. Needs TEST_DATABASE_URL (disposable DB
with the timescaledb extension); skipped otherwise."""

from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, func, select, text, update

from retcom_market.hist import db, ddl, importers, runner, store
from retcom_market.hist.prices import IST
from retcom_market.md import bulk
from retcom_market.md import db as mddb
from retcom_market.md.candles import Candle
from retcom_market.md.smartapi import SmartApiError

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [pytest.mark.db, pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")]
D = Decimal
TODAY = date(2026, 2, 10)
LISTED = {"1": date(2010, 5, 3), "2": date(2025, 11, 3), "99926000": date(2000, 1, 3)}


def _inst(
    token: str, exchange: str, kind: str, symbol: str, underlying: str = ""
) -> dict[str, object]:
    return {
        "token": token,
        "exchange": exchange,
        "kind": kind,
        "symbol": symbol,
        "underlying": underlying or symbol,
        "name": symbol.split("-")[0],
        "lot_size": 1,
        "tick_size": D("0.05"),
        "expiry": date(2026, 12, 31) if kind == "FUT" else None,
        "strike": None,
        "multiplier": D(1),
        "settlement": "physical",
        "underlying_token": None,
        "is_index_underlying": False,
        "active": True,
        "updated_at": datetime(2026, 2, 10, tzinfo=UTC),
    }


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    eng = create_engine(URL or "")
    with eng.begin() as c:
        c.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb"))
        c.execute(text("DROP SCHEMA IF EXISTS hist CASCADE"))
        c.execute(text("DROP SCHEMA IF EXISTS md CASCADE"))
        c.execute(text("CREATE SCHEMA md"))
        c.execute(text("CREATE SCHEMA hist"))
    mddb.metadata.create_all(eng)
    db.metadata.create_all(eng)
    with eng.begin() as c:
        for s in ddl.hypertable_sql() + ddl.view_sql() + ddl.rupee_view_sql():
            c.execute(text(s))
    with eng.begin() as c:
        c.execute(
            mddb.Instrument.__table__.insert(),  # type: ignore[attr-defined]
            [
                _inst("2885", "NSE", "EQ", "RELIANCE-EQ"),
                _inst("50001", "NFO", "FUT", "RELIANCE26DECFUT", "RELIANCE"),
                _inst("1", "NSE", "EQ", "ALPHA-EQ"),
                _inst("2", "NSE", "EQ", "BETA-EQ"),
                _inst(
                    "4", "NSE", "EQ", "GAMMA-BE"
                ),  # trade-to-trade: not in the Nifty 500 fallback
                _inst("3", "NSE", "EQ", "ODD-XX"),  # series not tracked
                _inst("99926000", "NSE", "IDX", "Nifty 50"),  # md-bulk index
                _inst("99926004", "NSE", "IDX", "Nifty 500"),
            ],
        )
    yield eng
    with eng.begin() as c:
        c.execute(text("DROP SCHEMA IF EXISTS hist CASCADE"))
        c.execute(text("DROP SCHEMA IF EXISTS md CASCADE"))
    eng.dispose()


def _days(a: datetime, b: datetime, first: date) -> list[date]:
    d = max(a.astimezone(IST).date(), first)
    out = []
    while d <= b.astimezone(IST).date():
        if d.weekday() < 5 and d <= TODAY:
            out.append(d)
        d += timedelta(days=1)
    return out


class FakeApi:
    def __init__(self) -> None:
        self.calls = 0
        self.fail: str | None = None
        self.price = D(100)

    async def __call__(self, ex: str, tok: str, iv: str, a: datetime, b: datetime) -> list[Candle]:
        self.calls += 1
        if self.fail:
            raise SmartApiError(self.fail)
        first = LISTED.get(tok, date(2000, 1, 3))
        out = []
        for d in _days(a, b, first):
            if iv == "ONE_DAY":
                ts = datetime.combine(d, time(0, 0), IST)
                out.append(
                    Candle(
                        ts.astimezone(UTC),
                        self.price,
                        self.price + 2,
                        self.price - 1,
                        self.price + 1,
                        1000,
                    )
                )
            else:
                for m in range(3):
                    ts = datetime.combine(d, time(9, 15 + m), IST).astimezone(UTC)
                    if a <= ts <= b:
                        out.append(Candle(ts, D("10.5"), D("11"), D("10"), D("10.75"), 10 + m))
        return out


FAR = (datetime.now(UTC) + timedelta(hours=1)).timestamp()


async def test_full_flow(engine: Engine, tmp_path: Path) -> None:
    # --- securities from the master; bulk universe (F&O stock) excluded from API work
    r = store.sync_securities(engine, TODAY)
    assert (r["seen"], r["added"]) == (6, 6)  # ODD-XX skipped
    exclude = store.bulk_tokens(engine)
    assert {("NSE", "2885"), ("NSE", "99926000")} <= exclude

    # --- night 1: daily for equities + indices, 1m for key indices
    n = store.plan_night(engine, 1, exclude)
    assert store.planned_nights(engine) == 1
    j = db.Job.__table__
    with engine.connect() as c:
        kinds = c.execute(
            select(j.c.interval, func.count()).where(j.c.interval != "PLAN").group_by(j.c.interval)
        ).all()
    assert dict(kinds) == {"ONE_DAY": 4, "ONE_MINUTE": 12}  # 3 stocks + N500; N500 2015..2026
    assert n == 16
    api = FakeApi()
    st = await runner.run(engine, api, FAR, TODAY)
    assert st.stopped == "empty" and st.failed == 0
    assert store.pending_count(engine) == 0
    store.refresh_first_bars(engine)
    # Nifty 50 daily comes from the md-bulk lake in production; write it directly here.
    with engine.connect() as c:
        n50 = c.execute(
            select(db.Security.__table__.c.security_id).where(
                db.Security.__table__.c.token == "99926000"
            )
        ).scalar()
    nifty = await runner.download_daily(
        api, store.Sec(n50, "NSE", "99926000", "IDX", "Nifty 50", None), TODAY
    )
    store.upsert_bars(engine, n50, nifty, True, TODAY)
    assert store.refresh_calendar(engine) > 6000
    s = db.Security.__table__
    with engine.connect() as c:
        first = dict(c.execute(select(s.c.token, s.c.first_bar_1d)).all())
        statuses = dict(
            c.execute(
                select(j.c.period, j.c.status).where(
                    j.c.interval == "ONE_MINUTE", j.c.period.in_(("2026", "2014"))
                )
            ).all()
        )
    assert first["1"] == LISTED["1"] and first["2"] == LISTED["2"]
    assert statuses == {"2026": "done"}

    # --- night 2: Nifty 500 fallback = most traded equities; 2026 + 2025 one-minute years
    store.plan_night(engine, 2, exclude)
    api.calls = 0
    st = await runner.run(engine, api, FAR, TODAY)
    assert st.stopped == "empty"
    with engine.connect() as c:
        beta = c.execute(
            select(j.c.status, j.c.calls).where(
                j.c.period == "2025",
                j.c.security_id
                == select(s.c.security_id).where(s.c.token == "2").scalar_subquery(),
            )
        ).one()
    assert beta.status == "done" and beta.calls == 3  # listed 3 Nov 2025: 59 days = 3 windows

    # --- derived timeframes + compression
    assert store.rollup_all(engine) > 0
    store.compress_old_chunks(engine)
    with engine.connect() as c:
        n5 = c.execute(text("SELECT count(*) FROM hist.candles_5m")).scalar()
        one = c.execute(
            text(
                "SELECT open_p, high_p, low_p, close_p, volume FROM hist.candles_5m"
                " ORDER BY ts LIMIT 1"
            )
        ).one()
        n3 = c.execute(text("SELECT count(*) FROM hist.candles_3m WHERE security_id = 1")).scalar()
        wk = c.execute(text("SELECT count(*) FROM hist.candles_1w")).scalar()
        rupees = c.execute(text("SELECT close FROM hist.v_candles_1m LIMIT 1")).scalar()
    assert n5 and tuple(one) == (1050, 1100, 1000, 1075, 33)
    assert n3 is not None and wk
    assert rupees == D("10.75")


async def test_errors_deadline_and_retries(engine: Engine) -> None:
    store.sync_securities(engine, TODAY)
    j = db.Job.__table__
    with engine.begin() as c:
        sid = c.execute(
            select(db.Security.__table__.c.security_id).where(db.Security.__table__.c.token == "1")
        ).scalar()
        c.execute(
            j.insert().values(
                night=9,
                priority=0,
                security_id=sid,
                interval="ONE_MINUTE",
                period="2024",
                status="pending",
            )
        )
    api = FakeApi()
    # deadline already passed / disk nearly full: nothing consumed
    st = await runner.run(engine, api, 0.0, TODAY)
    assert st.stopped == "deadline" and api.calls == 0
    st = await runner.run(engine, api, FAR, TODAY, disk_ok=lambda: False)
    assert st.stopped == "disk" and api.calls == 0
    # rate limit: job released without spending an attempt
    api.fail = "rate_limited"

    async def nosleep(_s: float) -> None:
        return None

    st = await runner.run(
        engine, api, FAR, TODAY, sleep=nosleep, clock=lambda: 0.0 if api.calls < 3 else FAR
    )
    with engine.connect() as c:
        row = c.execute(
            select(j.c.status, j.c.attempts).where(j.c.period == "2024", j.c.security_id == sid)
        ).one()
    assert row.status == "pending" and row.attempts == 0
    # auth: fatal stop, job kept
    api.fail = "auth"
    st = await runner.run(engine, api, FAR, TODAY)
    assert st.stopped == "fatal:auth"
    # other errors: failed after MAX_ATTEMPTS
    api.fail = "timeout"
    for _ in range(store.MAX_ATTEMPTS):
        await runner.run(engine, api, FAR, TODAY, sleep=nosleep)
    with engine.connect() as c:
        row = c.execute(
            select(j.c.status, j.c.error).where(j.c.period == "2024", j.c.security_id == sid)
        ).one()
    assert (row.status, row.error) == ("failed", "timeout")
    # a job killed by power-off MAX_ATTEMPTS times is failed, not left pending forever
    with engine.begin() as c:
        c.execute(
            j.insert().values(
                night=9,
                priority=1,
                security_id=sid,
                interval="ONE_MINUTE",
                period="2023",
                status="pending",
                attempts=store.MAX_ATTEMPTS,
            )
        )
    assert store.pending_count(engine) == 0
    store.next_job(engine)
    with engine.connect() as c:
        row = c.execute(
            select(j.c.status, j.c.error).where(j.c.period == "2023", j.c.security_id == sid)
        ).one()
    assert (row.status, row.error) == ("failed", "interrupted")
    # final night resets failures
    store.plan_night(engine, 15, set())
    with engine.connect() as c:
        assert (
            c.execute(
                select(j.c.status).where(j.c.period == "2024", j.c.security_id == sid)
            ).scalar()
            == "pending"
        )
    with engine.begin() as c:
        c.execute(j.delete().where(j.c.night.in_((9, 15))))


async def test_incremental_detects_readjustment(engine: Engine) -> None:
    store.sync_securities(engine, TODAY)
    s, j = db.Security.__table__, db.Job.__table__
    with engine.connect() as c:
        sid = c.execute(select(s.c.security_id).where(s.c.token == "1")).scalar()
    api = FakeApi()
    with engine.begin() as c:
        c.execute(
            update(j).where(j.c.security_id == sid, j.c.period == "all").values(status="done")
        )
    store.plan_incremental(engine, TODAY, 16, set())
    api.price = D(50)  # source now returns re-adjusted (halved) history
    now_real = datetime.now(UTC)
    # stored bars must overlap "last 30 days" relative to now: write one
    store.upsert_bars(
        engine,
        sid,
        [runner.BarRow(now_real - timedelta(days=3), 10100, 10200, 10000, 10100, 5)],
        True,
        TODAY,
    )
    with engine.begin() as c:
        c.execute(
            update(j).where(j.c.period.like("d%"), j.c.security_id != sid).values(status="done")
        )

    async def fetch(ex: str, tok: str, iv: str, a: datetime, b: datetime) -> list[Candle]:
        ts = now_real - timedelta(days=3)
        return [
            Candle(ts, D(50), D(51), D(49), D("50.5"), 1),
            Candle(now_real - timedelta(days=1), D(50), D(51), D(49), D("50.5"), 1),
        ]

    await runner.run(engine, fetch, FAR, TODAY)
    with engine.connect() as c:
        row = c.execute(
            select(j.c.status, j.c.night).where(
                j.c.security_id == sid, j.c.period == "all", j.c.interval == "ONE_DAY"
            )
        ).one()
        stored = c.execute(
            text("SELECT close_p FROM hist.candles_1d WHERE security_id = :s AND ts = :t"),
            {"s": sid, "t": now_real - timedelta(days=3)},
        ).scalar()
    # Full history was re-queued into the incremental night and downloaded again in the same run.
    assert (row.status, row.night) == ("done", 16)
    assert stored == 5050


def test_import_lake_and_inbox(engine: Engine, tmp_path: Path) -> None:
    store.sync_securities(engine, TODAY)
    root = tmp_path / "lake"
    sink = bulk.ParquetSink(root, "ONE_DAY")
    ts = datetime(2025, 1, 6, 18, 30, tzinfo=UTC)
    sink("2885", "NSE", [Candle(ts, D("1250.5"), D("1260"), D("1240"), D("1255.25"), 99)])
    r1 = store.import_lake(engine, root, TODAY)
    r2 = store.import_lake(engine, root, TODAY)
    assert (r1["files"], r1["rows"], r2["files"]) == (1, 1, 0)
    with engine.connect() as c:
        close = c.execute(
            text("SELECT close FROM hist.v_candles_1d WHERE symbol = 'RELIANCE' AND ts = :t"),
            {"t": ts},
        ).scalar()
    assert close == D("1255.25")

    inbox = tmp_path / "inbox"
    (inbox / "index" / "NIFTY500").mkdir(parents=True)
    (inbox / "index" / "NIFTY500" / "ind_nifty500list_2026-02-09.csv").write_text(
        "Company Name,Industry,Symbol,Series,ISIN Code\n"
        "Alpha Industries Ltd.,Energy,ALPHA,EQ,INE000A01011\n"
    )
    (inbox / "corp_actions").mkdir()
    (inbox / "corp_actions" / "ca_2024.csv").write_text(
        "SYMBOL,COMPANY NAME,SERIES,PURPOSE,FACE VALUE,EX-DATE,RECORD DATE\n"
        "ALPHA,Alpha Industries Ltd.,EQ,Bonus 1:1,10,28-Oct-2024,28-Oct-2024\n"
        "ALPHA,Alpha Industries Ltd.,EQ,Final Dividend - Rs 8 Per Share"
        " / Special Dividend - Rs 3 Per Share,10,05-Aug-2024,-\n"
    )
    from openpyxl import Workbook  # type: ignore[import-untyped]

    from tests.hist.test_hist_pure import screener_rows

    (inbox / "screener" / "consolidated").mkdir(parents=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Data Sheet"
    rows = screener_rows()
    rows[0] = ["COMPANY NAME", "Alpha Industries"]
    for row in rows:
        ws.append(row)
    wb.save(inbox / "screener" / "consolidated" / "Alpha Industries.xlsx")
    (inbox / "screener" / "consolidated" / "bad.xlsx").write_bytes(b"not a workbook")

    res = {f: (o, n) for f, o, n in importers.scan_inbox(engine, inbox, TODAY)}
    assert res["index/NIFTY500/ind_nifty500list_2026-02-09.csv"] == ("imported", 1)
    assert res["corp_actions/ca_2024.csv"] == ("imported", 3)
    assert res["screener/consolidated/Alpha Industries.xlsx"][0] == "imported"
    assert res["screener/consolidated/bad.xlsx"][0].startswith("error")
    assert importers.scan_inbox(engine, inbox, TODAY) == [
        ("screener/consolidated/bad.xlsx", res["screener/consolidated/bad.xlsx"][0], 0)
    ]  # imported files are not re-imported; the broken one keeps reporting
    with engine.connect() as c:
        isin = c.execute(text("SELECT isin FROM hist.securities WHERE symbol = 'ALPHA'")).scalar()
        bonus = c.execute(
            text("SELECT price_factor FROM hist.corp_actions WHERE kind = 'bonus'")
        ).scalar()
        f = c.execute(
            text(
                "SELECT symbol, value, available_rule FROM hist.fundamentals"
                " WHERE item = 'Sales' AND period_type = 'Y' ORDER BY period_end DESC LIMIT 1"
            )
        ).one()
        n500 = store.universe(engine, "n500", set())
    assert isin == "INE000A01011" and bonus == D("0.5")
    assert (
        f.symbol == "ALPHA"
        and f.value == D("899041") * importers.CRORE
        and f.available_rule == "lag_rule"
    )
    with engine.connect() as c:
        alpha = c.execute(
            text("SELECT security_id FROM hist.securities WHERE symbol = 'ALPHA'")
        ).scalar()
    assert n500 == [alpha]  # imported list wins over the traded-value fallback


def test_sync_marks_missing_inactive_and_renames(engine: Engine) -> None:
    m = mddb.Instrument.__table__  # type: ignore[attr-defined]
    with engine.begin() as c:
        c.execute(update(m).where(m.c.token == "2").values(active=False))
        c.execute(update(m).where(m.c.token == "1").values(symbol="ALPHANEW-EQ"))
    r = store.sync_securities(engine, TODAY + timedelta(days=1))
    assert r["inactive"] == 1 and r["renamed"] == 1
    assert store.universe(engine, "delisted", set())
    with engine.begin() as c:
        c.execute(update(m).where(m.c.token == "2").values(active=True))
        c.execute(update(m).where(m.c.token == "1").values(symbol="ALPHA-EQ"))
