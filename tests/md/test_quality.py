"""Bar data-quality checks (md/quality.py): each rule on hand-made test series (not market data),
the ok/warn/fail grading, and that an audit only reads (files unchanged, report tied to hashes)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal as D
from pathlib import Path

import polars as pl

from retcom_market.md import bulk, quality

NOW = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)
# IST midnight of a session = 18:30 UTC the day before (how SmartAPI daily bars are stamped).
SESSIONS = [date(2024, 1, d) for d in (1, 2, 3, 4, 5, 8, 9, 10, 11, 12)]


def _daily_ts(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=UTC) - timedelta(hours=5, minutes=30)


def frame(rows: list[tuple[datetime, str, str, str, str, int]]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "ts": [r[0] for r in rows],
            "open": [D(r[1]) for r in rows],
            "high": [D(r[2]) for r in rows],
            "low": [D(r[3]) for r in rows],
            "close": [D(r[4]) for r in rows],
            "volume": [r[5] for r in rows],
        },
        schema=bulk.SCHEMA,
    )


def daily(closes: list[str] | None = None, days: list[date] | None = None) -> pl.DataFrame:
    days = days or SESSIONS
    closes = closes or [str(100 + i) for i in range(len(days))]
    return frame(
        [
            (_daily_ts(d), c, str(D(c) + 2), str(D(c) - 2), c, 1000 + i)
            for i, (d, c) in enumerate(zip(days, closes, strict=True))
        ]
    )


def check(df: pl.DataFrame, interval: str = "ONE_DAY", **kw: object) -> quality.SeriesReport:
    return quality.check_series(
        df,
        exchange="NSE",
        token="1",
        interval=interval,
        calendar=SESSIONS,
        now=NOW,
        **kw,  # type: ignore[arg-type]
    )


def test_clean_series_is_ok_with_full_coverage() -> None:
    r = check(daily())
    assert r.status == "ok" and r.reasons == []
    assert (r.rows, r.expected_sessions, r.missing_sessions, r.coverage_pct) == (10, 10, 0, 100.0)
    assert r.observed_interval_s == 86400


def test_duplicate_and_out_of_order_rows_fail() -> None:
    df = daily()
    r = check(pl.concat([df, df.head(1)]))
    assert r.duplicates == 2 and r.out_of_order == 1 and r.status == "fail"


def test_ohlc_relation_price_and_volume_rules_fail() -> None:
    t = [_daily_ts(d) for d in SESSIONS[:4]]
    df = frame(
        [
            (t[0], "100", "99", "98", "100", 10),  # high below the body
            (t[1], "100", "101", "100.5", "100", 10),  # low above the body
            (t[2], "0", "1", "0", "1", 10),  # non-positive price
            (t[3], "100", "101", "99", "100", -5),  # negative volume
        ]
    )
    r = check(df)
    assert (r.invalid_ohlc, r.non_positive_price, r.negative_volume) == (2, 1, 1)
    assert r.status == "fail"


def test_future_timestamp_fails() -> None:
    days = [*SESSIONS[:-1], date(2027, 1, 4)]
    r = check(daily(days=days))
    assert r.future_ts == 1 and r.status == "fail"


def test_missing_and_extra_sessions_warn_never_fill() -> None:
    days = [d for d in SESSIONS if d != date(2024, 1, 4)] + [date(2024, 1, 7)]  # Sunday bar
    r = check(daily(days=sorted(days)))
    assert r.missing_sessions == 1 and r.extra_sessions == 1 and r.weekend_sessions == 1
    assert r.rows == 10 and r.status == "warn"  # nothing added or removed
    assert r.coverage_pct == 90.0


def test_split_like_jump_is_a_suspected_corporate_action_and_a_crash_is_a_large_move() -> None:
    closes = ["100", "101", "50.5", "51", "35.7", "36", "36", "36.5", "37", "37.5"]
    r = check(daily(closes))
    assert [x["session"] for x in r.suspected_corporate_actions] == ["2024-01-03"]
    assert r.suspected_corporate_actions[0]["nearest_ca_ratio"] == 0.5
    assert [x["session"] for x in r.large_moves] == ["2024-01-05"]
    assert r.status == "warn"  # flagged for review, not invalid


def test_zero_volume_and_stale_repeats_warn_for_stocks_not_indices() -> None:
    t = [_daily_ts(d) for d in SESSIONS[:3]]
    df = frame([(x, "100", "101", "99", "100", 0) for x in t])
    stock, index = check(df), check(df, is_index=True)
    assert stock.zero_volume == 3 and stock.stale_repeats == 2 and stock.status == "warn"
    assert index.zero_volume == 0 and index.stale_repeats == 0


def test_daily_bar_not_at_ist_midnight_is_off_session() -> None:
    df = daily()
    df = df.with_columns(pl.col("ts") + pl.duration(hours=1))
    assert check(df).off_session == 10


def test_minute_rules_off_session_gaps_and_short_sessions() -> None:
    open_utc = datetime(2024, 1, 2, 3, 45, tzinfo=UTC)  # 09:15 IST
    full = [open_utc + timedelta(minutes=i) for i in range(quality.FULL_SESSION_BARS)]
    holed = [t for i, t in enumerate(full) if i not in (10, 11, 12)]
    late = datetime(2024, 1, 2, 10, 30, tzinfo=UTC)  # 16:00 IST
    rows = [(t, "10", "11", "9", "10", 5) for t in [*holed, late]]
    r = check(frame(rows), interval="ONE_MINUTE")
    assert r.off_session == 1 and r.intraday_gaps == 1 and r.short_sessions == 1
    assert r.observed_interval_s == 60
    assert r.status == "warn" and "intraday_gaps=1" in r.reasons


def test_audit_reads_only_and_is_tied_to_file_hashes(tmp_path: Path) -> None:
    for tok, df in (("99926000", daily()), ("2885", daily())):
        p = bulk.path_for(tmp_path, "NSE", "ONE_DAY", tok, 2024)
        p.parent.mkdir(parents=True, exist_ok=True)
        df.filter(pl.col("ts").dt.year() == 2024).write_parquet(p)
        q = bulk.path_for(tmp_path, "NSE", "ONE_DAY", tok, 2023)
        df.filter(pl.col("ts").dt.year() == 2023).write_parquet(q)
    files = sorted(tmp_path.rglob("*.parquet"))
    before = {p: (p.stat().st_mtime_ns, quality.file_digest(p)) for p in files}
    a = quality.audit(tmp_path, NOW)
    b = quality.audit(tmp_path, NOW)
    after = {p: (p.stat().st_mtime_ns, quality.file_digest(p)) for p in files}
    assert before == after
    assert a == b and a["files"] == 4 and len(a["files_sha256"]) == 64
    assert a["summary"]["series"] == 2 and a["summary"]["ok"] == 2
    nifty = next(s for s in a["series"] if s["token"] == "99926000")
    assert nifty["name"] == "NIFTY" and nifty["is_index"]
    assert a["calendar"]["sessions"] == 10 and a["limitations"]


def test_rows_in_the_wrong_year_file_are_counted(tmp_path: Path) -> None:
    p = bulk.path_for(tmp_path, "NSE", "ONE_DAY", "7", 2025)
    p.parent.mkdir(parents=True)
    daily().write_parquet(p)  # 2023/2024 rows stored in a 2025 file
    r = quality.audit(tmp_path, NOW)["series"][0]
    assert r["misfiled_rows"] == 10 and r["status"] == "fail"
