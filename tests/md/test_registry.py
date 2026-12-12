"""Dataset registry (md/registry.py): deterministic snapshots, appends vs revisions, preserved
versions, recovery by checkout, loss detection, derived datasets. Synthetic bars only."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D
from pathlib import Path

import polars as pl
import pytest

from retcom_market import lineage as lin
from retcom_market.md import bulk
from retcom_market.md.registry import Registry, RegistryError, drop_bad_bars, rows_digest

NOW = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)
T0 = datetime(2024, 1, 1, 18, 30, tzinfo=UTC)  # IST midnight of 2024-01-02


@dataclass(frozen=True)
class Candle:
    ts: datetime
    open: D
    high: D
    low: D
    close: D
    volume: int


def candles(n: int, start: int = 0, px: int = 100) -> list[Candle]:
    return [
        Candle(T0 + timedelta(days=i), D(px), D(px + 2), D(px - 2), D(px + 1), 1000 + i)
        for i in range(start, start + n)
    ]


def store_with(tmp: Path, n: int = 5) -> tuple[Path, Registry, bulk.ParquetSink]:
    store = tmp / "hist"
    reg = Registry(store)
    sink = bulk.ParquetSink(store, "ONE_DAY", registry=reg)
    sink("11", "NSE", candles(n))
    return store, reg, sink


def year_file(store: Path) -> Path:
    return bulk.path_for(store, "NSE", "ONE_DAY", "11", 2024)


def test_snapshot_id_is_deterministic_and_content_based(tmp_path: Path) -> None:
    _, reg, sink = store_with(tmp_path)
    a = reg.snapshot(now=NOW, note="first")
    b = reg.snapshot(now=NOW + timedelta(hours=1), note="second")
    assert a["id"] == b["id"] and b["note"] == "first"  # same data, the first manifest is kept
    assert a["summary"] == {"files": 1, "rows": 5, "series": 1}
    assert len(list((reg.root / "snapshots").glob("*.json"))) == 1
    sink("11", "NSE", [Candle(T0, D(100), D(103), D(98), D(101), 1000)])  # one bar revised
    assert reg.snapshot(now=NOW)["id"] != a["id"]


def test_registry_lives_next_to_the_store_not_inside_it(tmp_path: Path) -> None:
    store, reg, _ = store_with(tmp_path)
    reg.snapshot(now=NOW)
    assert reg.root == tmp_path / "hist_registry"
    assert [p.relative_to(store).as_posix() for p in store.rglob("*") if p.is_file()] == [
        "NSE/ONE_DAY/11/2024.parquet"
    ]


def test_append_is_logged_without_a_copy_and_the_old_snapshot_stays_recoverable(
    tmp_path: Path,
) -> None:
    _, reg, sink = store_with(tmp_path)
    snap = reg.snapshot(now=NOW)
    sink("11", "NSE", candles(3, start=5))  # three new days
    (log,) = reg.changes()
    assert log["kind"] == "append" and log["rows_added"] == 3 and log["preserved"] is False
    assert not (reg.root / "versions").exists()
    v = reg.verify(snap["id"])
    assert v["recoverable"] and v["counts"] == {"extended": 1}
    out = tmp_path / "view"
    placed = reg.checkout(snap["id"], out)
    assert placed["placed"] == {"extended": 1}
    assert (
        rows_digest(pl.read_parquet(out / snap["files"][0]["path"]))
        == (snap["files"][0]["rows_sha256"])
    )


def test_a_revised_bar_preserves_the_old_file_and_checkout_restores_it(tmp_path: Path) -> None:
    store, reg, sink = store_with(tmp_path)
    snap = reg.snapshot(now=NOW)
    old_sha = lin.file_sha256(year_file(store))
    sink(
        "11", "NSE", [Candle(T0 + timedelta(days=2), D(50), D(52), D(48), D(51), 9)]
    )  # re-adjusted
    (log,) = reg.changes()
    assert log["kind"] == "revision" and log["rows_changed"] == 1 and log["preserved"] is True
    assert log["old_sha256"] == old_sha and reg.version_path(old_sha).exists()
    assert reg.verify(snap["id"])["counts"] == {"revised_preserved": 1}
    out = tmp_path / "view"
    assert reg.checkout(snap["id"], out)["placed"] == {"preserved": 1}
    assert lin.file_sha256(out / "NSE/ONE_DAY/11/2024.parquet") == old_sha
    # the store itself still has the new bars: nothing was rolled back
    assert pl.read_parquet(year_file(store))["close"][2] == D(51)


def test_identical_download_is_not_rewritten_or_logged(tmp_path: Path) -> None:
    store, reg, sink = store_with(tmp_path)
    before = year_file(store).stat().st_mtime_ns, lin.file_sha256(year_file(store))
    sink("11", "NSE", candles(5))
    assert (year_file(store).stat().st_mtime_ns, lin.file_sha256(year_file(store))) == before
    assert reg.changes() == []


def test_a_rewrite_outside_the_registry_is_reported_as_lost(tmp_path: Path) -> None:
    store, reg, _ = store_with(tmp_path)
    snap = reg.snapshot(now=NOW)
    bare = bulk.ParquetSink(store, "ONE_DAY")  # no registry: the old bytes are not kept
    bare("11", "NSE", [Candle(T0, D(1), D(2), D(1), D(2), 1)])
    v = reg.verify(snap["id"])
    assert not v["recoverable"] and v["problems"] == [
        {"path": "NSE/ONE_DAY/11/2024.parquet", "status": "revised_lost"}
    ]
    with pytest.raises(RegistryError, match="no longer available"):
        reg.checkout(snap["id"], tmp_path / "view")


def test_manifest_tampering_and_ambiguous_ids_are_refused(tmp_path: Path) -> None:
    _, reg, _ = store_with(tmp_path)
    snap = reg.snapshot(now=NOW)
    with pytest.raises(RegistryError, match="12 lowercase hex"):
        reg.load(snap["id"][7:15])
    p = next((reg.root / "snapshots").glob("*.json"))
    man = json.loads(p.read_text())
    man["files"][0]["rows"] = 4
    p.write_text(json.dumps(man))
    with pytest.raises(RegistryError, match="does not match its id"):
        reg.load(snap["id"])


def test_view_is_removed_afterwards_and_leaves_the_store_alone(tmp_path: Path) -> None:
    store, reg, _ = store_with(tmp_path)
    snap = reg.snapshot(now=NOW)
    sha = lin.file_sha256(year_file(store))
    with reg.view(snap["id"]) as root:
        assert (root / "NSE/ONE_DAY/11/2024.parquet").exists()
        bars = bulk.load(root, "NSE", "ONE_DAY", "11", T0.date(), T0.date() + timedelta(days=9))
        assert bars.height == 5
    assert not root.exists() and lin.file_sha256(year_file(store)) == sha


def test_rows_digest_ignores_parquet_encoding_but_not_values(tmp_path: Path) -> None:
    store, _, _ = store_with(tmp_path)
    df = pl.read_parquet(year_file(store))
    df.write_parquet(tmp_path / "other.parquet", compression="uncompressed")
    again = pl.read_parquet(tmp_path / "other.parquet")
    assert lin.file_sha256(tmp_path / "other.parquet") != lin.file_sha256(year_file(store))
    assert rows_digest(again) == rows_digest(df) == rows_digest(df.reverse())
    bumped = df.with_columns(
        pl.when(pl.int_range(pl.len()) == 0).then(7).otherwise("volume").alias("volume")
    )
    assert rows_digest(bumped.cast(bulk.SCHEMA)) != rows_digest(df)


def test_validated_derivative_names_its_parent_and_counts_dropped_bars(tmp_path: Path) -> None:
    store = tmp_path / "hist"
    reg = Registry(store)
    p = year_file(store)
    p.parent.mkdir(parents=True)
    good = [(T0 + timedelta(days=i), D(100), D(102), D(98), D(101), 10) for i in range(4)]
    bad = (T0 + timedelta(days=4), D(100), D(99), D(98), D(101), 10)  # high below close
    pl.DataFrame([*good, bad], schema=list(bulk.SCHEMA.items()), orient="row").write_parquet(p)
    snap = reg.snapshot(now=NOW)
    parent_sha = lin.file_sha256(p)
    d = reg.derive(snap["id"], "validated-bars", "v1", drop_bad_bars, now=NOW)
    assert d["parents"] == [snap["id"]] and d["transform"]["name"] == "validated-bars"
    (note,) = d["notes"].values()
    assert note["dropped_bad"] == 1 and note["dropped_duplicates"] == 0
    out = reg.root / "derived" / d["id"].removeprefix("sha256:") / "NSE/ONE_DAY/11/2024.parquet"
    assert pl.read_parquet(out).height == 4
    assert lin.file_sha256(p) == parent_sha  # the parent is never touched
    assert reg.derive(snap["id"], "validated-bars", "v1", drop_bad_bars, now=NOW)["id"] == d["id"]


def test_a_manifest_with_a_path_outside_the_store_is_refused(tmp_path: Path) -> None:
    """Paths and hashes from a manifest are joined to directories: even a manifest whose id
    was recomputed after the edit must not reach outside the store."""
    _, reg, _ = store_with(tmp_path)
    man = reg.snapshot(now=NOW)
    evil = dict(man)
    evil["files"] = [{**man["files"][0], "path": "../../etc/passwd"}]
    body = {k: evil[k] for k in ("schema_version", "dataset", "rows_hash_version", "files")}
    evil["id"] = lin.digest(body)
    (reg.root / "snapshots" / (evil["id"].removeprefix("sha256:") + ".json")).write_text(
        json.dumps(evil)
    )
    with pytest.raises(RegistryError, match="bad path"):
        reg.load(evil["id"])
