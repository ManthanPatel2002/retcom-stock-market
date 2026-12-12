"""canonical-json.v1 and dataset identity (lineage.py): the same values always hash the same, and
anything that could make a hash ambiguous or environment-dependent is rejected."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import polars as pl
import pytest

from retcom_market import lineage
from retcom_market.advisor.indicators import Bar
from retcom_market.md import bulk

T0 = datetime(2024, 1, 1, 3, 45, tzinfo=UTC)


def bar(i: int, close: str = "100.50") -> Bar:
    c = Decimal(close)
    return Bar(T0 + timedelta(minutes=i), c, c + 1, c - 1, c, 10 + i)


def test_key_order_whitespace_and_container_type_do_not_matter() -> None:
    assert lineage.digest({"b": 1, "a": [1, 2]}) == lineage.digest({"a": (1, 2), "b": 1})
    assert lineage.canonical({"b": 1, "a": 2}) == b'{"a":2,"b":1}'
    assert lineage.digest({3, 1, 2}) == lineage.digest([1, 2, 3])


def test_decimal_values_are_canonical() -> None:
    assert lineage.digest(Decimal("1.50")) == lineage.digest(Decimal("1.5"))
    assert lineage.dec(Decimal("-0.00")) == "0" and lineage.dec(Decimal("1E+2")) == "100"
    assert lineage.digest(Decimal("1.5")) != lineage.digest(Decimal("1.05"))
    for bad in (Decimal("NaN"), Decimal("Infinity")):
        with pytest.raises(ValueError):
            lineage.digest(bad)


def test_floats_use_round_trip_repr_and_reject_nan() -> None:
    assert lineage.canonical(0.1) == b"0.1" and lineage.canonical(1e-7) == b"1e-07"
    with pytest.raises(ValueError):
        lineage.digest(float("nan"))


def test_the_same_instant_hashes_the_same_in_any_timezone() -> None:
    ist = T0.astimezone(ZoneInfo("Asia/Kolkata"))
    other = T0.astimezone(timezone(timedelta(hours=-5)))
    assert lineage.digest(ist) == lineage.digest(T0) == lineage.digest(other)
    assert lineage.ts(ist) == "2024-01-01T03:45:00.000000Z"
    with pytest.raises(ValueError):
        lineage.digest(datetime(2024, 1, 1))  # naive: ambiguous
    assert lineage.digest(date(2024, 1, 1)) == lineage.digest("2024-01-01")


def test_unknown_types_and_non_string_keys_are_rejected() -> None:
    for bad in (b"x", object(), {1: "a"}):
        with pytest.raises(TypeError):
            lineage.digest(bad)


def test_unicode_is_hashed_as_utf8_not_escaped() -> None:
    assert lineage.canonical("₹") == '"₹"'.encode()


def test_bars_digest_depends_on_values_and_order_only() -> None:
    a, n = lineage.bars_digest([bar(0), bar(1)])
    b, _ = lineage.bars_digest([bar(0, "100.5"), bar(1, "100.500000")])
    assert n == 2 and a == b
    assert lineage.bars_digest([bar(0), bar(1, "100.51")])[0] != a
    with pytest.raises(ValueError):
        lineage.bars_digest([bar(1), bar(0)])
    with pytest.raises(ValueError):
        lineage.bars_digest([bar(0), bar(0)])


def test_series_manifest_is_independent_of_mapping_order() -> None:
    x = {"B": [bar(0)], "A": [bar(0), bar(1)]}
    y = {"A": [bar(0), bar(1)], "B": [bar(0)]}
    mx, my = lineage.series_manifest(x), lineage.series_manifest(y)
    assert mx == my and [r["name"] for r in mx["per_series"]] == ["A", "B"]
    assert mx["bars"] == 3 and mx["hash_version"] == "bars-lines.v1"


def test_a_parquet_re_encode_keeps_the_content_hash_but_not_the_byte_hash(tmp_path: Path) -> None:
    bars = [bar(i) for i in range(50)]
    df = pl.DataFrame(
        {
            "ts": [b.ts for b in bars],
            "open": [b.open for b in bars],
            "high": [b.high for b in bars],
            "low": [b.low for b in bars],
            "close": [b.close for b in bars],
            "volume": [b.volume for b in bars],
        },
        schema=bulk.SCHEMA,
    )
    a, b = tmp_path / "a.parquet", tmp_path / "b.parquet"
    df.write_parquet(a, compression="zstd")
    df.write_parquet(b, compression="snappy")
    assert lineage.file_sha256(a) != lineage.file_sha256(b)  # artifact identity differs
    from retcom_market.strategies.data import to_bars

    ca = lineage.bars_digest(to_bars(pl.read_parquet(a)))
    cb = lineage.bars_digest(to_bars(pl.read_parquet(b)))
    assert ca == cb  # the data is the same


def test_code_revision_and_environment_carry_no_paths_or_secrets(tmp_path: Path) -> None:
    rev = lineage.code_revision(tmp_path)  # not a git repo: unknown, never a guess
    assert rev == {"commit": None, "dirty": None, "changed_files": None}
    env = lineage.environment()
    assert set(env) == {
        "python",
        "implementation",
        "platform",
        "lockfile",
        "lockfile_sha256",
        "packages",
    }
    text = json.dumps(env)
    assert "/home/" not in text and "DATABASE_URL" not in text
