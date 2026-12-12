"""Immutable versions of the Parquet bar store (Milestone E, docs/DATA_VERSIONING.md).

The store (``<root>/<EX>/<INTERVAL>/<token>/<year>.parquet``) is rewritten in place by the bulk
download. This registry makes every rewrite auditable and every snapshot recoverable, without
copying the whole store on each run:

- Every rewrite is logged in ``changes.jsonl`` (append-only): old and new file hash, rows added,
  rows changed, rows removed.
- A rewrite that changes or removes an existing bar first keeps the old file, stored by its
  content hash (``versions/<sha256>.parquet``). A pure append copies nothing: the old bars are
  still in the file, and a snapshot can prove it with the row hash of its bars.
- A snapshot (``snapshots/<id>.json``, ``dataset-snapshot.v1``) lists every file with its byte
  hash, row count, first and last bar, and row hash. Its id is the digest of that list, so the
  same data always gets the same id.
- ``verify`` reports, per file, whether the snapshot's bars are still available: unchanged,
  extended (new bars appended, old ones intact), revised but preserved, or lost.
- ``checkout`` builds a directory holding exactly the snapshot's bars, so a backtest can run on a
  past snapshot with the normal loaders.
- ``derive`` writes a new dataset from a snapshot through a named, versioned transform. It names
  its parent and never touches the parent's files.

Nothing in this module deletes or edits a bar in the store.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import polars as pl

from retcom_market import lineage as lin
from retcom_market.md import bulk

SNAPSHOT_VERSION = "dataset-snapshot.v1"
DERIVED_VERSION = "derived-dataset.v1"
ROWS_HASH_VERSION = "parquet-rows-csv.v1"
CHANGE_VERSION = "dataset-change.v1"
DATASET = "md-bars-parquet"
COLUMNS = ("ts", "open", "high", "low", "close", "volume")

FileStatus = Literal[
    "unchanged",
    "extended",
    "revised_preserved",
    "revised_lost",
    "missing_preserved",
    "missing_lost",
]
RECOVERABLE: frozenset[str] = frozenset(
    {"unchanged", "extended", "revised_preserved", "missing_preserved"}
)


# Store layout ``<EXCHANGE>/<INTERVAL>/<token>/<year>.parquet`` (md/bulk.path_for)
STORE_PATH_RE = re.compile(r"^[A-Z]{2,6}/[A-Z_]{3,20}/[0-9]{1,12}/[0-9]{4}\.parquet$")
SHA_RE = re.compile(r"^(sha256:)?[0-9a-f]{64}$")


class RegistryError(ValueError):
    pass


def default_root(store: Path) -> Path:
    """``data/md/hist`` -> ``data/md/hist_registry`` (next to the store, never inside it, so the
    store's own globbing never sees registry files)."""
    return store.with_name(store.name + "_registry")


def rows_digest(df: pl.DataFrame) -> str:
    """Hash of the bars themselves (not the Parquet bytes): one CSV line per bar with the time as
    integer microseconds since the epoch (UTC), prices as Decimal(18,6) text, volume as an
    integer, in time order. Defined for the store schema only (``bulk.SCHEMA``)."""
    if dict(df.schema) != bulk.SCHEMA:
        raise RegistryError(f"unexpected schema {dict(df.schema)}")
    rows = df.sort("ts").select(
        pl.col("ts").dt.epoch("us"),
        *(pl.col(c).cast(pl.String) for c in ("open", "high", "low", "close")),
        pl.col("volume").cast(pl.String),
    )
    return "sha256:" + hashlib.sha256(rows.write_csv(include_header=False).encode()).hexdigest()


def _ts(t: datetime | None) -> str | None:
    return None if t is None else lin.ts(t)


def file_entry(store: Path, p: Path) -> dict[str, Any]:
    df = pl.read_parquet(p)
    rel = p.relative_to(store).as_posix()
    ex, interval, token, year = rel.removesuffix(".parquet").split("/")
    return {
        "path": rel,
        "exchange": ex,
        "interval": interval,
        "token": token,
        "year": int(year),
        "sha256": lin.file_sha256(p),
        "rows": df.height,
        "first_ts": _ts(df["ts"].min()) if df.height else None,  # type: ignore[arg-type]
        "last_ts": _ts(df["ts"].max()) if df.height else None,  # type: ignore[arg-type]
        "rows_sha256": rows_digest(df),
    }


def store_files(
    store: Path, intervals: Sequence[str] | None = None, tokens: set[str] | None = None
) -> list[Path]:
    out = []
    for p in sorted(store.glob("*/*/*/*.parquet")):
        _, interval, token, _ = p.relative_to(store).parts
        if (intervals and interval not in intervals) or (tokens and token not in tokens):
            continue
        out.append(p)
    return out


def _write_once(p: Path, data: bytes) -> None:
    """Write an immutable file: never overwrite (same name = same content by construction)."""
    if p.exists():
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        f.write(data)
        tmp = Path(f.name)
    tmp.replace(p)


@dataclass(frozen=True)
class Verdict:
    path: str
    status: FileStatus
    detail: str = ""


class Registry:
    def __init__(self, store: Path, root: Path | None = None) -> None:
        self.store = store
        self.root = root or default_root(store)

    # -- preserved versions and the change log ------------------------------------------------

    def version_path(self, sha: str) -> Path:
        if not SHA_RE.match(sha):
            raise RegistryError("bad file hash")
        return self.root / "versions" / (sha.removeprefix("sha256:") + ".parquet")

    def preserve(self, p: Path) -> str:
        """Keep the current bytes of ``p`` (content-addressed). Returns the file hash."""
        data = p.read_bytes()
        sha = "sha256:" + hashlib.sha256(data).hexdigest()
        _write_once(self.version_path(sha), data)
        return sha

    def log_change(self, entry: Mapping[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"schema_version": CHANGE_VERSION, **entry}, sort_keys=True)
        with open(self.root / "changes.jsonl", "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def record_rewrite(
        self, p: Path, old: pl.DataFrame, new: pl.DataFrame, *, writer: str, now: datetime
    ) -> dict[str, Any]:
        """Call before ``p`` is replaced by ``new``. Preserves the old file when an existing bar
        changes or disappears, and logs the rewrite either way."""
        joined = old.join(new, on="ts", how="left", suffix="_new")
        removed = int(joined["close_new"].is_null().sum())
        diff = pl.any_horizontal(*(pl.col(c).ne_missing(pl.col(c + "_new")) for c in COLUMNS[1:]))
        changed = int(joined.filter(pl.col("close_new").is_not_null()).select(diff.sum()).item())
        added = new.height - (old.height - removed)
        old_sha = lin.file_sha256(p)
        revision = bool(changed or removed)
        if revision:
            self.preserve(p)
        entry = {
            "at": lin.ts(now),
            "path": p.relative_to(self.store).as_posix(),
            "kind": "revision" if revision else "append",
            "old_sha256": old_sha,
            "old_rows_sha256": rows_digest(old),
            "rows_added": added,
            "rows_changed": changed,
            "rows_removed": removed,
            "preserved": revision,
            "writer": writer,
        }
        self.log_change(entry)
        return entry

    def changes(self) -> list[dict[str, Any]]:
        p = self.root / "changes.jsonl"
        if not p.exists():
            return []
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]

    # -- snapshots ----------------------------------------------------------------------------

    def snapshot(
        self,
        *,
        now: datetime,
        note: str = "",
        intervals: Sequence[str] | None = None,
        tokens: set[str] | None = None,
    ) -> dict[str, Any]:
        files = [file_entry(self.store, p) for p in store_files(self.store, intervals, tokens)]
        if not files:
            raise RegistryError("no bar files to snapshot")
        body = {
            "schema_version": SNAPSHOT_VERSION,
            "dataset": DATASET,
            "rows_hash_version": ROWS_HASH_VERSION,
            "files": files,
        }
        sid = lin.digest(body)
        man = {
            **body,
            "id": sid,
            "created_at": lin.ts(now),
            "note": note,
            "scope": {"intervals": sorted(intervals or []), "tokens": sorted(tokens or [])},
            "summary": {
                "files": len(files),
                "rows": sum(f["rows"] for f in files),
                "series": len({(f["exchange"], f["interval"], f["token"]) for f in files}),
            },
            "environment": {"polars": pl.__version__},
        }
        path = self.root / "snapshots" / (sid.removeprefix("sha256:") + ".json")
        if not path.exists():  # same content = same id: the first manifest is kept as it is
            _write_once(path, json.dumps(man, indent=1, sort_keys=True).encode())
        out: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return out

    def snapshots(self) -> list[dict[str, Any]]:
        d = self.root / "snapshots"
        if not d.exists():
            return []
        out = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json"))]
        return sorted(out, key=lambda m: m["created_at"])

    def load(self, ref: str) -> dict[str, Any]:
        """A snapshot by id or unique id prefix (at least 12 hex characters)."""
        hexpart = ref.removeprefix("sha256:")
        if len(hexpart) < 12 or not all(c in "0123456789abcdef" for c in hexpart):
            raise RegistryError("snapshot id: give at least 12 lowercase hex characters")
        hits = sorted((self.root / "snapshots").glob(hexpart + "*.json"))
        if len(hits) != 1:
            raise RegistryError(f"snapshot {ref!r}: {len(hits)} matches")
        man: dict[str, Any] = json.loads(hits[0].read_text(encoding="utf-8"))
        body = {k: man[k] for k in ("schema_version", "dataset", "rows_hash_version", "files")}
        if lin.digest(body) != man["id"] or hits[0].stem != man["id"].removeprefix("sha256:"):
            raise RegistryError(f"snapshot {man['id']} manifest does not match its id (edited?)")
        bad = [f.get("path") for f in man["files"] if not STORE_PATH_RE.match(str(f.get("path")))]
        bad += [f.get("path") for f in man["files"] if not SHA_RE.match(str(f.get("sha256")))]
        if bad:  # paths and hashes are joined to directories: never trust them blindly
            raise RegistryError(f"snapshot {man['id']}: {len(bad)} entries with a bad path/hash")
        return man

    def _status(self, f: Mapping[str, Any]) -> Verdict:
        cur = self.store / f["path"]
        kept = self.version_path(f["sha256"]).exists()
        if not cur.exists():
            return Verdict(f["path"], "missing_preserved" if kept else "missing_lost")
        if lin.file_sha256(cur) == f["sha256"]:
            return Verdict(f["path"], "unchanged")
        df = pl.read_parquet(cur)
        if f["rows"] and f["last_ts"] is not None:
            last = datetime.fromisoformat(f["last_ts"].replace("Z", "+00:00"))
            head = df.filter(pl.col("ts") <= last)
            if head.height == f["rows"] and rows_digest(head) == f["rows_sha256"]:
                return Verdict(f["path"], "extended", f"{df.height - head.height} bars appended")
        return Verdict(f["path"], "revised_preserved" if kept else "revised_lost")

    def verify(self, ref: str) -> dict[str, Any]:
        man = self.load(ref)
        verdicts = [self._status(f) for f in man["files"]]
        counts: dict[str, int] = {}
        for v in verdicts:
            counts[v.status] = counts.get(v.status, 0) + 1
        return {
            "id": man["id"],
            "files": len(verdicts),
            "counts": dict(sorted(counts.items())),
            "recoverable": all(v.status in RECOVERABLE for v in verdicts),
            "problems": [
                {"path": v.path, "status": v.status}
                for v in verdicts
                if v.status not in ("unchanged", "extended")
            ],
        }

    def checkout(self, ref: str, dest: Path) -> dict[str, Any]:
        """Fill the empty directory ``dest`` with exactly the snapshot's bars. Unchanged files
        are hard-linked (a later rewrite of the store replaces the inode, so the link keeps the
        old bytes) or copied across file systems; extended files are written back to the
        snapshot's bars; revised files come from the preserved version. Every file is checked
        after it is placed. Raises if any file is lost."""
        man = self.load(ref)
        if dest.exists() and any(dest.iterdir()):
            raise RegistryError(f"{dest} is not empty")
        counts: dict[str, int] = {}
        for f in man["files"]:
            out = dest / f["path"]
            out.parent.mkdir(parents=True, exist_ok=True)
            how = self._place(f, out)
            counts[how] = counts.get(how, 0) + 1
        return {"id": man["id"], "root": str(dest), "files": len(man["files"]), "placed": counts}

    def _place(self, f: Mapping[str, Any], out: Path) -> str:
        cur = self.store / f["path"]
        if cur.exists() and _link_or_copy(cur, out) and lin.file_sha256(out) == f["sha256"]:
            return "unchanged"
        out.unlink(missing_ok=True)
        if cur.exists() and f["last_ts"] is not None:
            last = datetime.fromisoformat(f["last_ts"].replace("Z", "+00:00"))
            head = pl.read_parquet(cur).filter(pl.col("ts") <= last).sort("ts")
            if head.height == f["rows"] and rows_digest(head) == f["rows_sha256"]:
                head.write_parquet(out)
                return "extended"
        kept = self.version_path(f["sha256"])
        if kept.exists() and _link_or_copy(kept, out) and lin.file_sha256(out) == f["sha256"]:
            return "preserved"
        out.unlink(missing_ok=True)
        raise RegistryError(f"{f['path']}: the snapshot's bars are no longer available")

    @contextmanager
    def view(self, ref: str) -> Iterator[Path]:
        """A temporary checkout, removed afterwards (only the view's own links and copies)."""
        base = self.root / "views"
        base.mkdir(parents=True, exist_ok=True)
        d = Path(tempfile.mkdtemp(prefix=ref.removeprefix("sha256:")[:12] + "-", dir=base))
        try:
            self.checkout(ref, d)
            yield d
        finally:
            shutil.rmtree(d, ignore_errors=True)

    # -- derived datasets ---------------------------------------------------------------------

    def derive(
        self,
        parent: str,
        transform: str,
        version: str,
        fn: Callable[[pl.DataFrame], tuple[pl.DataFrame, Mapping[str, Any]]],
        *,
        now: datetime,
        params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """New dataset = ``fn`` applied to every file of snapshot ``parent``. Written under
        ``derived/<id>/``; the manifest names the parent and the transform (name, version,
        params) and keeps ``fn``'s per-file notes (for example the bars it dropped)."""
        pman = self.load(parent)
        stage = Path(tempfile.mkdtemp(prefix="derive-", dir=self.root))
        try:
            with self.view(parent) as src:
                files, notes = [], {}
                for f in pman["files"]:
                    df, note = fn(pl.read_parquet(src / f["path"]))
                    out = stage / f["path"]
                    out.parent.mkdir(parents=True, exist_ok=True)
                    df.sort("ts").write_parquet(out)
                    files.append(file_entry(stage, out))
                    if note:
                        notes[f["path"]] = dict(note)
            body = {
                "schema_version": DERIVED_VERSION,
                "dataset": DATASET,
                "rows_hash_version": ROWS_HASH_VERSION,
                "parents": [pman["id"]],
                "transform": {"name": transform, "version": version, "params": dict(params or {})},
                "files": files,
            }
            did = lin.digest(body)
            target = self.root / "derived" / did.removeprefix("sha256:")
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(stage, target)
                man = {**body, "id": did, "created_at": lin.ts(now), "notes": notes}
                _write_once(target / "manifest.json", json.dumps(man, indent=1).encode())
            result: dict[str, Any] = json.loads((target / "manifest.json").read_text("utf-8"))
            return result
        finally:
            shutil.rmtree(stage, ignore_errors=True)


def _link_or_copy(src: Path, dst: Path) -> bool:
    """Hard link (same file system) or copy. Always True: it reads as a step in a condition."""
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)
    return True


def drop_bad_bars(df: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    """Transform ``validated-bars`` v1: keep only bars that pass the audit's hard bar rules
    (``quality.BAD_BAR``) and remove duplicate times (the last stored bar wins, as the loaders
    do). The dropped bars are counted, never fixed."""
    from retcom_market.md.quality import BAD_BAR

    dedup = df.unique(subset="ts", keep="last", maintain_order=True)
    bad = dedup.filter(BAD_BAR)
    kept = dedup.filter(~BAD_BAR)
    note = {}
    if bad.height or dedup.height != df.height:
        note = {
            "dropped_bad": bad.height,
            "dropped_duplicates": df.height - dedup.height,
            "first_dropped": [lin.ts(t) for t in bad["ts"].head(5).to_list()],
        }
    return kept, note


def now_utc() -> datetime:
    return datetime.now(UTC)
