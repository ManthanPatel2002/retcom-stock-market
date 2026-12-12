"""Point-in-time universe history (Milestone E, docs/BACKTEST_BIAS_AUDIT.md §2).

Knowledge: 23-financial-data/data-engineering.md §4 (survivorship: a point-in-time universe
that includes delisted and suspended names).

A universe history says which instruments belonged to a universe on each date. Each membership
interval runs ``valid_from`` (inclusive) to ``valid_to`` (exclusive; ``null`` = still a member),
and the file declares the period it ``covers``. A backtest with a history only offers a stock to
the strategy on days it was a member. Days outside the covered period fall back to the full
static list and are counted, so the backtest manifest can say how much of the window is
survivorship-biased.

Sources (never scraped, never invented):

- a file you prepare from official exchange lists (``import_csv``: strict columns and dates);
- the ``hist.index_membership`` snapshots (``from_snapshots``), where a change is dated at the
  first snapshot that shows it, so it can be late by up to one snapshot interval.

``universe-history.v1`` JSON is canonical: members sorted, dates ISO, the digest covers the
whole document except ``created_at``.
"""

from __future__ import annotations

import csv
import io
import itertools
import json
import os
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from retcom_market import lineage as lin
from retcom_market.md import bulk

UNIVERSE_VERSION = "universe-history.v1"
EXCHANGES = frozenset({"NSE", "BSE"})
CSV_COLUMNS = ("name", "exchange", "token", "is_index", "valid_from", "valid_to", "source_ref")
MAX_FILE = 20 * 1024 * 1024


class UniverseError(ValueError):
    pass


@dataclass(frozen=True, order=True)
class Membership:
    name: str
    exchange: str
    token: str
    is_index: bool
    valid_from: date
    valid_to: date | None  # exclusive; None = still a member
    source_ref: str

    def on(self, d: date) -> bool:
        return self.valid_from <= d and (self.valid_to is None or d < self.valid_to)


@dataclass(frozen=True)
class UniverseHistory:
    name: str
    covers_from: date
    covers_to: date  # inclusive: the last date the source vouches for
    source: str
    members: tuple[Membership, ...]

    def covered(self, d: date) -> bool:
        return self.covers_from <= d <= self.covers_to

    def on(self, d: date) -> frozenset[str]:
        return frozenset(m.name for m in self.members if m.on(d))

    def instruments(self) -> list[bulk.Job]:
        """Every instrument that was ever a member (one job per name)."""
        seen: dict[str, bulk.Job] = {}
        for m in sorted(self.members):
            seen.setdefault(m.name, bulk.Job(m.name, m.exchange, m.token, is_index=m.is_index))
        return list(seen.values())

    def document(self) -> dict[str, Any]:
        return {
            "schema_version": UNIVERSE_VERSION,
            "name": self.name,
            "covers": {"from": self.covers_from.isoformat(), "to": self.covers_to.isoformat()},
            "source": self.source,
            "members": [
                {
                    "name": m.name,
                    "exchange": m.exchange,
                    "token": m.token,
                    "is_index": m.is_index,
                    "valid_from": m.valid_from.isoformat(),
                    "valid_to": None if m.valid_to is None else m.valid_to.isoformat(),
                    "source_ref": m.source_ref,
                }
                for m in sorted(self.members)
            ],
        }

    def digest(self) -> str:
        return lin.digest(self.document())

    def coverage_of(self, days: Sequence[date]) -> dict[str, Any]:
        inside = [d for d in days if self.covered(d)]
        return {
            "days": len(days),
            "days_point_in_time": len(inside),
            "days_static_fallback": len(days) - len(inside),
        }


def _date(v: Any, field: str, where: str) -> date:
    try:
        return date.fromisoformat(str(v))
    except ValueError as e:
        raise UniverseError(f"{where}: {field} {v!r} is not a YYYY-MM-DD date") from e


def validate(
    name: str, covers_from: date, covers_to: date, source: str, members: Iterable[Membership]
) -> UniverseHistory:
    """Strict checks: names, exchanges, numeric tokens, ordered dates, no overlapping intervals
    per instrument, every interval starting inside the covered period, one token per name."""
    if not name.strip() or not source.strip():
        raise UniverseError("universe name and source are required")
    if covers_from > covers_to:
        raise UniverseError("covers.from is after covers.to")
    ms = sorted(members)
    if not ms:
        raise UniverseError("no members")
    by_inst: dict[tuple[str, str], list[Membership]] = {}
    token_of: dict[str, tuple[str, str]] = {}
    for m in ms:
        where = f"member {m.name!r}"
        if not m.name.strip() or m.exchange not in EXCHANGES or not m.token.isdigit():
            raise UniverseError(f"{where}: bad name, exchange or token")
        if m.valid_to is not None and m.valid_to <= m.valid_from:
            raise UniverseError(f"{where}: valid_to must be after valid_from")
        if not covers_from <= m.valid_from <= covers_to:
            raise UniverseError(f"{where}: valid_from {m.valid_from} outside the covered period")
        if token_of.setdefault(m.name, (m.exchange, m.token)) != (m.exchange, m.token):
            raise UniverseError(f"{where}: one name maps to two instruments")
        by_inst.setdefault((m.exchange, m.token), []).append(m)
    for key, xs in by_inst.items():
        for a, b in itertools.pairwise(xs):
            if a.valid_to is None or b.valid_from < a.valid_to:
                raise UniverseError(f"instrument {key}: overlapping membership intervals")
    return UniverseHistory(name, covers_from, covers_to, source, tuple(ms))


def load(path: Path) -> UniverseHistory:
    if path.stat().st_size > MAX_FILE:
        raise UniverseError(f"{path.name}: larger than {MAX_FILE} bytes")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("schema_version") != UNIVERSE_VERSION:
        raise UniverseError(f"{path.name}: not a {UNIVERSE_VERSION} document")
    allowed = {"schema_version", "name", "covers", "source", "members", "created_at"}
    if set(raw) - allowed:
        raise UniverseError(f"{path.name}: unknown fields {sorted(set(raw) - allowed)}")
    keys = {"name", "exchange", "token", "is_index", "valid_from", "valid_to", "source_ref"}
    out = []
    for i, m in enumerate(raw.get("members") or []):
        where = f"{path.name} member {i}"
        if not isinstance(m, dict) or set(m) != keys:
            raise UniverseError(f"{where}: fields must be exactly {sorted(keys)}")
        if not isinstance(m["is_index"], bool):
            raise UniverseError(f"{where}: is_index must be true or false")
        out.append(
            Membership(
                str(m["name"]),
                str(m["exchange"]),
                str(m["token"]),
                m["is_index"],
                _date(m["valid_from"], "valid_from", where),
                None if m["valid_to"] is None else _date(m["valid_to"], "valid_to", where),
                str(m["source_ref"]),
            )
        )
    cov = raw.get("covers") or {}
    return validate(
        str(raw.get("name", "")),
        _date(cov.get("from"), "covers.from", path.name),
        _date(cov.get("to"), "covers.to", path.name),
        str(raw.get("source", "")),
        out,
    )


def save(h: UniverseHistory, path: Path, created_at: str) -> str:
    """Write the canonical document; returns its digest (``created_at`` is not part of it)."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".universe-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({**h.document(), "created_at": created_at}, f, indent=1)
    os.replace(tmp, path)  # atomic: a reader never sees half a file
    return h.digest()


def import_csv(
    text: str, *, name: str, covers_from: date, covers_to: date, source: str
) -> UniverseHistory:
    """CSV with exactly ``CSV_COLUMNS`` (header required; ``valid_to`` may be empty)."""
    rows = list(csv.DictReader(io.StringIO(text.lstrip("﻿"))))
    if not rows:
        raise UniverseError("CSV has no rows")
    if tuple(rows[0].keys()) != CSV_COLUMNS:
        raise UniverseError(f"CSV columns must be exactly {','.join(CSV_COLUMNS)}")
    out = []
    for i, r in enumerate(rows, start=2):
        where = f"CSV line {i}"
        flag = (r["is_index"] or "").strip().lower()
        if flag not in ("true", "false", "1", "0"):
            raise UniverseError(f"{where}: is_index must be true/false")
        vt = (r["valid_to"] or "").strip()
        out.append(
            Membership(
                r["name"].strip(),
                r["exchange"].strip().upper(),
                r["token"].strip(),
                flag in ("true", "1"),
                _date(r["valid_from"].strip(), "valid_from", where),
                _date(vt, "valid_to", where) if vt else None,
                r["source_ref"].strip(),
            )
        )
    return validate(name, covers_from, covers_to, source, out)


def from_snapshots(
    name: str,
    snapshots: Mapping[date, set[str]],
    instruments: Mapping[str, tuple[str, str, bool]],
    source: str,
) -> UniverseHistory:
    """Membership intervals from dated constituent lists (``hist.index_membership``): a symbol
    is a member from the first snapshot that lists it until the first later snapshot that does
    not. Symbols without an instrument (exchange, token) are refused, not guessed."""
    days = sorted(snapshots)
    if not days:
        raise UniverseError("no snapshots")
    unknown = sorted({s for d in days for s in snapshots[d]} - set(instruments))
    if unknown:
        raise UniverseError(f"no instrument for {len(unknown)} symbols, e.g. {unknown[:5]}")
    out: list[Membership] = []
    open_since: dict[str, date] = {}
    for d in days:
        now = snapshots[d]
        for s in sorted(now - set(open_since)):
            open_since[s] = d
        for s in sorted(set(open_since) - now):
            ex, tok, idx = instruments[s]
            out.append(Membership(s, ex, tok, idx, open_since.pop(s), d, f"snapshot {d}"))
    for s, since in sorted(open_since.items()):
        ex, tok, idx = instruments[s]
        out.append(Membership(s, ex, tok, idx, since, None, f"snapshot {days[-1]}"))
    return validate(name, days[0], days[-1], source, out)


def from_hist_db(engine: Any, index_code: str) -> UniverseHistory:
    """Read ``hist.index_membership`` + ``hist.securities`` (a database you point it at; tests
    use a throwaway one). Read-only."""
    from sqlalchemy import select

    from retcom_market.hist import db as hdb

    im, sec = hdb.IndexMembership.__table__, hdb.Security.__table__
    snaps: dict[date, set[str]] = {}
    with engine.connect() as c:
        for as_of, sym in c.execute(
            select(im.c.as_of, im.c.symbol).where(im.c.index_code == index_code)
        ):
            snaps.setdefault(as_of, set()).add(sym)
        inst = {
            sym: (ex, tok, kind == "IDX")
            for sym, ex, tok, kind in c.execute(
                select(sec.c.symbol, sec.c.exchange, sec.c.token, sec.c.kind).where(
                    sec.c.exchange == "NSE"
                )
            )
        }
    return from_snapshots(index_code, snaps, inst, f"hist.index_membership:{index_code}")
