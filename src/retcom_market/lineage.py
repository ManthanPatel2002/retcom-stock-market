"""Canonical hashing and dataset identity for reproducible research (Milestone D).

A hash here proves *identity* (these exact inputs), never *accuracy*: a wrong price hashes as
stably as a right one. Canonicalisation (``canonical-json.v1``, docs/DATA_LINEAGE.md §5):

- objects: keys sorted (str only), no whitespace, UTF-8, ``ensure_ascii=False``;
- Decimal: plain digits, trailing zeros removed (``1.50`` and ``1.5`` hash the same), ``-0`` is
  ``0``; NaN and infinity are rejected;
- float: Python's shortest round-trip ``repr`` (IEEE-754, platform independent); NaN/inf rejected;
- datetime: must carry a timezone; written in UTC as ``YYYY-MM-DDTHH:MM:SS.ffffffZ``;
- date: ISO ``YYYY-MM-DD``; tuples are lists; sets are sorted lists;
- anything else (bytes, naive datetimes, objects) is rejected, so nothing is hashed by accident.

Bars hash as text lines ``ts|open|high|low|close|volume`` in time order (prices canonical), so a
Parquet re-encode with the same values keeps the content hash; the file's byte hash changes.
"""

from __future__ import annotations

import hashlib
import json
import math
import platform
import subprocess
import sys
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from importlib import metadata
from pathlib import Path
from typing import Any, Protocol

CANON_VERSION = "canonical-json.v1"
BARS_HASH_VERSION = "bars-lines.v1"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
KEY_PACKAGES = ("polars", "pydantic", "sqlalchemy")


class BarLike(Protocol):
    @property
    def ts(self) -> datetime: ...
    @property
    def open(self) -> Decimal: ...
    @property
    def high(self) -> Decimal: ...
    @property
    def low(self) -> Decimal: ...
    @property
    def close(self) -> Decimal: ...
    @property
    def volume(self) -> int: ...


def dec(d: Decimal) -> str:
    if not d.is_finite():
        raise ValueError("canonical: NaN/infinite Decimal")
    if d == 0:
        return "0"
    return format(d.normalize(), "f")


def ts(t: datetime) -> str:
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError("canonical: naive datetime")
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _plain(x: Any) -> Any:
    if x is None or isinstance(x, bool | int | str):
        return x
    if isinstance(x, float):
        if not math.isfinite(x):
            raise ValueError("canonical: NaN/infinite float")
        return x
    if isinstance(x, Decimal):
        return dec(x)
    if isinstance(x, datetime):
        return ts(x)
    if isinstance(x, date):
        return x.isoformat()
    if isinstance(x, Mapping):
        if not all(isinstance(k, str) for k in x):
            raise TypeError("canonical: object keys must be str")
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [_plain(v) for v in x]
    if isinstance(x, set | frozenset):
        return sorted((_plain(v) for v in x), key=lambda v: json.dumps(v, sort_keys=True))
    raise TypeError(f"canonical: cannot hash {type(x).__name__}")


def canonical(obj: Any) -> bytes:
    return json.dumps(
        _plain(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def digest(obj: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical(obj)).hexdigest()


def bars_digest(bars: Iterable[BarLike]) -> tuple[str, int]:
    """(content hash, bar count). Raises if bars are not in strictly increasing time order."""
    h = hashlib.sha256()
    n, last = 0, None
    for b in bars:
        if last is not None and b.ts <= last:
            raise ValueError("bars_digest: bars must be in strictly increasing time order")
        last = b.ts
        line = "|".join((ts(b.ts), dec(b.open), dec(b.high), dec(b.low), dec(b.close)))
        h.update(f"{line}|{int(b.volume)}\n".encode())
        n += 1
    return "sha256:" + h.hexdigest(), n


def file_sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return "sha256:" + h.hexdigest()


def series_manifest(series: Mapping[str, Sequence[BarLike]]) -> dict[str, Any]:
    """Per-series content hashes (sorted by name) and one hash over all of them."""
    rows = []
    for name in sorted(series):
        bars = series[name]
        h, n = bars_digest(bars)
        rows.append(
            {
                "name": name,
                "bars": n,
                "first": ts(bars[0].ts) if n else None,
                "last": ts(bars[-1].ts) if n else None,
                "sha256": h,
            }
        )
    return {
        "hash_version": BARS_HASH_VERSION,
        "series": len(rows),
        "bars": sum(r["bars"] for r in rows),
        "sha256": digest(rows),
        "per_series": rows,
    }


def code_revision(root: Path = PROJECT_ROOT) -> dict[str, Any]:
    """Git commit of ``root`` and whether the working tree has changes (no shell, 5 s cap)."""

    def git(*args: str) -> str | None:
        try:
            out = subprocess.run(  # noqa: S603 - fixed argv, no shell, no user input
                ["git", "-C", str(root), *args],  # noqa: S607 - git from PATH by design
                capture_output=True,
                text=True,
                timeout=5,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return out.stdout

    commit = git("rev-parse", "HEAD")
    status = git("status", "--porcelain", "--untracked-files=no")
    return {
        "commit": commit.strip() if commit else None,
        "dirty": None if status is None else bool(status.strip()),
        "changed_files": None if status is None else len(status.splitlines()),
    }


def environment(root: Path = PROJECT_ROOT) -> dict[str, Any]:
    """Interpreter, platform and dependency fingerprint. No hostnames, paths or env values."""
    lock = root / "requirements.lock"
    versions: dict[str, str | None] = {}
    for pkg in KEY_PACKAGES:
        try:
            versions[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            versions[pkg] = None
    return {
        "python": platform.python_version(),
        "implementation": sys.implementation.name,
        "platform": f"{platform.system()}-{platform.machine()}",
        "lockfile": "requirements.lock" if lock.exists() else None,
        "lockfile_sha256": file_sha256(lock) if lock.exists() else None,
        "packages": versions,
    }
