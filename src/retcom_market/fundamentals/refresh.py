"""Versioned fundamentals refresh (Milestone E, docs/FUNDAMENTALS.md §7).

Knowledge: 23-financial-data/data-engineering.md §5 (corrections append a vintage, never update
in place; every row keeps source, fetched_at and available_at).

A refresh never replaces the live history file directly:

1. ``stage``: the new download is validated and written next to the live file as
   ``fundamentals_hist.staged.<sha12>.json`` (the live file is untouched);
2. ``compare``: a report of what would change: rows added / removed / revised per metric,
   filing dates that move (earlier = possible look-ahead, later = fewer usable rows), and the
   strategies that read fundamentals;
3. ``promote``: only with the staged file's sha256 typed back, only if it still validates: the
   live file is archived (``<stem>.<sha12>.json``, never deleted), replaced atomically, and the
   step is logged in ``fundamentals_refresh.jsonl``.

Nothing here downloads. The fetch stays in ``strategies fundamentals-history`` (``--stage``).
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Iterable, Mapping
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

REFRESH_VERSION = "fundamentals-refresh.v1"
SCHEMAS = frozenset({"fundamentals_hist.v1", "fundamentals_hist.v2"})
TOP_KEYS = frozenset({"schema_version", "source", "rows", "failed", "fetched_at"})
KEY_FIELDS = ("symbol", "period_end", "filed_on")
LOG = "fundamentals_refresh.jsonl"
MAX_FILE = 64 * 1024 * 1024


class RefreshError(ValueError):
    pass


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _iso(v: Any) -> date | None:
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        return None


def validate(doc: Any, *, today: date | None = None) -> list[str]:
    """Problems that block staging or promotion (an empty list = valid). ``today`` is kept
    for callers; future filing dates are warnings (``future_filings``)."""
    if not isinstance(doc, dict):
        return ["not a JSON object"]
    probs: list[str] = []
    extra = set(doc) - TOP_KEYS
    if extra:
        probs.append(f"unknown top-level fields {sorted(extra)}")
    if doc.get("schema_version", "fundamentals_hist.v1") not in SCHEMAS:
        probs.append(f"unknown schema_version {doc.get('schema_version')!r}")
    rows = doc.get("rows")
    if not isinstance(rows, dict) or not rows:
        return [*probs, "no rows"]
    for sym, rs in rows.items():
        if not isinstance(rs, list) or not rs:
            probs.append(f"{sym}: rows must be a non-empty list")
            continue
        seen: set[str] = set()
        for r in rs:
            if not isinstance(r, dict) or r.get("symbol") != sym:
                probs.append(f"{sym}: row without the matching symbol")
                continue
            pe, fo = _iso(r.get("period_end")), _iso(r.get("filed_on"))
            if pe is None or fo is None:
                probs.append(f"{sym}: bad period_end or filed_on")
                continue
            if fo <= pe:
                probs.append(f"{sym} {pe}: filed_on is not after the period end")
            if r["period_end"] in seen:
                probs.append(f"{sym} {pe}: duplicate period")
            seen.add(r["period_end"])
            for k, v in r.items():
                if k in KEY_FIELDS or v is None or not k.endswith("_cr"):
                    continue
                try:
                    Decimal(str(v))
                except InvalidOperation:
                    probs.append(f"{sym} {pe}: {k}={v!r} is not a number")
    return probs


def future_filings(doc: Mapping[str, Any], today: date) -> list[list[str]]:
    """Rows whose filing date is after ``today``: probably a *scheduled* results date the
    vendor lists (the real filing date is unknown). Not look-ahead (the row is used later than
    it could be), so a warning, not a block."""
    out = []
    for sym, rs in (doc.get("rows") or {}).items():
        for r in rs if isinstance(rs, list) else []:
            fo = _iso(r.get("filed_on")) if isinstance(r, dict) else None
            if fo is not None and fo > today:
                out.append([sym, str(r.get("period_end")), fo.isoformat()])
    return sorted(out)


def _read(p: Path) -> dict[str, Any]:
    if p.stat().st_size > MAX_FILE:
        raise RefreshError(f"{p.name}: larger than {MAX_FILE} bytes")
    doc = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise RefreshError(f"{p.name}: not a JSON object")
    return doc


def _write_new(p: Path, blob: bytes) -> None:
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".stage-")
    with os.fdopen(fd, "wb") as f:
        f.write(blob)
    os.replace(tmp, p)


def stage(live: Path, doc: Mapping[str, Any], *, today: date) -> Path:
    """Validate a fresh download and write it next to ``live`` (``live`` is not touched)."""
    probs = validate(doc, today=today)
    if probs:
        raise RefreshError(f"{len(probs)} problems, e.g. {probs[:3]}")
    blob = json.dumps(doc, separators=(",", ":"), sort_keys=True).encode()
    p = live.with_name(f"{live.stem}.staged.{hashlib.sha256(blob).hexdigest()[:12]}.json")
    if not p.exists():
        _write_new(p, blob)
    return p


def _index(doc: Mapping[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (sym, str(r["period_end"])): r
        for sym, rs in (doc.get("rows") or {}).items()
        for r in rs
        if isinstance(r, dict)
    }


def _num(v: Any) -> Decimal | None:
    try:
        return None if v is None else Decimal(str(v))
    except InvalidOperation:
        return None


def compare(
    live: Path, staged: Path, *, strategies: Iterable[str] = (), today: date | None = None
) -> dict[str, Any]:
    """What promoting ``staged`` would change. Read-only."""
    a, b = (_read(live) if live.exists() else {"rows": {}}), _read(staged)
    ia, ib = _index(a), _index(b)
    added = sorted(set(ib) - set(ia))
    removed = sorted(set(ia) - set(ib))
    revised: list[dict[str, Any]] = []
    moved_earlier: list[list[str]] = []
    moved_later: list[list[str]] = []
    per_metric: dict[str, int] = {}
    for k in sorted(set(ia) & set(ib)):
        ra, rb = ia[k], ib[k]
        changes = {}
        for m in sorted((set(ra) | set(rb)) - {"symbol", "period_end"}):
            va, vb = ra.get(m), rb.get(m)
            same = _num(va) == _num(vb) if m.endswith("_cr") else va == vb
            if not same or (va is None) != (vb is None):
                changes[m] = [va, vb]
                per_metric[m] = per_metric.get(m, 0) + 1
        if not changes:
            continue
        revised.append({"symbol": k[0], "period_end": k[1], "changes": changes})
        if "filed_on" in changes:
            fa, fb = _iso(ra.get("filed_on")), _iso(rb.get("filed_on"))
            if fa and fb:
                (moved_earlier if fb < fa else moved_later).append([*k, str(fa), str(fb)])
    probs = validate(b, today=today)
    syms_a, syms_b = set(a.get("rows") or {}), set(b.get("rows") or {})
    return {
        "schema_version": REFRESH_VERSION,
        "live": {"path": live.name, "sha256": sha256(live) if live.exists() else None},
        "staged": {"path": staged.name, "sha256": sha256(staged)},
        "valid": not probs,
        "problems": probs[:50],
        "symbols": {
            "live": len(syms_a),
            "staged": len(syms_b),
            "dropped": sorted(syms_a - syms_b),
            "new": sorted(syms_b - syms_a),
        },
        "rows": {
            "added": len(added),
            "removed": len(removed),
            "revised": len(revised),
            "removed_sample": [list(x) for x in removed[:20]],
        },
        "revised_by_field": dict(sorted(per_metric.items())),
        "revised_sample": revised[:50],
        "filed_on_moved_earlier": moved_earlier[:50],  # check for look-ahead before promoting
        "filed_on_moved_later": moved_later[:50],
        "warnings": {"filed_on_in_future": [] if today is None else future_filings(b, today)[:50]},
        "strategies_reading_fundamentals": sorted(strategies),
        "note": "values are compared as numbers; scores and backtests change only after promote",
    }


def promote(live: Path, staged: Path, *, confirm_sha256: str, now: datetime) -> dict[str, Any]:
    """Make ``staged`` the live file. ``confirm_sha256`` must be the staged file's sha256 (from
    the compare report), so a file that changed after review is refused."""
    got = sha256(staged)
    if confirm_sha256.removeprefix("sha256:") != got:
        raise RefreshError("the staged file is not the one that was reviewed (sha256 differs)")
    probs = validate(_read(staged), today=now.date())
    if probs:
        raise RefreshError(f"staged file no longer validates: {probs[:3]}")
    archived = None
    old_sha = None
    if live.exists():
        old_sha = sha256(live)
        archived = live.with_name(f"{live.stem}.{old_sha[:12]}.json")
        if not archived.exists():
            _write_new(archived, live.read_bytes())
        if sha256(archived) != old_sha:
            raise RefreshError(f"archive {archived.name} does not match the live file")
    _write_new(live, staged.read_bytes())
    entry = {
        "schema_version": REFRESH_VERSION,
        "at": now.isoformat(),
        "from_sha256": old_sha,
        "to_sha256": got,
        "archived_as": None if archived is None else archived.name,
        "staged": staged.name,
    }
    with (live.parent / LOG).open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry
