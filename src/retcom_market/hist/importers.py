"""Manual-file importers (files YOU download by hand into ``data/raw/inbox/``; we never scrape).

    inbox/corp_actions/*.csv          NSE "Corporate Actions" export (Equity, date range)
    inbox/index/<CODE>/*.csv          niftyindices constituent list, e.g. index/NIFTY500/
                                      ind_nifty500list_2026-12-08.csv (date in name = as-of)
    inbox/screener/<basis>/*.xlsx     Screener.in "Export to Excel", basis = consolidated|standalone

Every file is validated strictly (required columns present, unknown columns rejected), parsed to
typed rows, and logged in hist.import_log with its sha256 (re-importing the same file is a no-op).
Column layouts are [Unverified] until the first real file arrives; a mismatch fails loudly with the
header it saw, never silently.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz, process
from sqlalchemy import Table, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine

from retcom_market.hist import db
from retcom_market.hist.prices import IST

MAX_FILE = 20 * 1024 * 1024
CRORE = Decimal(10_000_000)


class ImportError_(ValueError):
    """Log-safe import failure (message names the file problem, never file content)."""


def _t(model: type[db.Base]) -> Table:
    t = model.__table__
    assert isinstance(t, Table)  # noqa: S101
    return t


def _read_text(p: Path) -> str:
    if p.stat().st_size > MAX_FILE:
        raise ImportError_("file too large")
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ImportError_("unknown text encoding")


def _norm(h: str) -> str:
    return re.sub(r"\s+", " ", h.strip().strip('"').upper())


def _csv(p: Path, required: set[str], optional: set[str]) -> list[dict[str, str]]:
    rd = csv.reader(io.StringIO(_read_text(p)))
    rows = list(rd)
    if not rows:
        raise ImportError_("empty file")
    hdr = [_norm(h) for h in rows[0]]
    missing = required - set(hdr)
    unknown = set(hdr) - required - optional - {""}
    if missing or unknown:
        raise ImportError_(
            f"unexpected columns: missing={sorted(missing)} unknown={sorted(unknown)} header={hdr}"
        )
    return [
        {h: v.strip() for h, v in zip(hdr, r, strict=False) if h}
        for r in rows[1:]
        if any(x.strip() for x in r)
    ]


def _date(s: str) -> date | None:
    s = s.strip()
    if not s or s == "-":
        return None
    for fmt in ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ImportError_("bad date value")


# ------------------------------------------------------------------ corporate actions
@dataclass(frozen=True)
class Action:
    kind: str
    ratio_num: int | None = None
    ratio_den: int | None = None
    fv_from: Decimal | None = None
    fv_to: Decimal | None = None
    cash: Decimal | None = None
    price_factor: Decimal | None = None


_RATIO = re.compile(r"(\d+)\s*:\s*(\d+)")
_RS = r"(?:Rs\.?|Re\.?|₹)\s*([0-9]+(?:\.[0-9]+)?)"
_SPLIT = re.compile(r"From\s+" + _RS + r".*?To\s+" + _RS, re.I)
_CASH = re.compile(_RS, re.I)
# Separator between joined actions: " / " with spaces (a bare "/" occurs in "Rs 10/-") or " And ".
_SEP = re.compile(r"\s+/\s+|\s+And\s+(?=[A-Z])")


def parse_purpose(text_: str) -> list[Action]:
    """NSE PURPOSE text -> actions. Several actions may be joined with '/' or 'And'.

    Bonus a:b = a new shares for every b held -> price factor b / (a + b).
    Split from FV x to FV y -> price factor y / x. Dividends carry cash per share (INR)."""
    out: list[Action] = []
    for part in _SEP.split(text_.strip()):
        p = part.strip()
        low = p.lower()
        if not p:
            continue
        if "bonus" in low and (m := _RATIO.search(p)):
            a, b = int(m.group(1)), int(m.group(2))
            if a <= 0 or b <= 0:
                raise ImportError_("bad bonus ratio")
            out.append(Action("bonus", a, b, price_factor=Decimal(b) / Decimal(a + b)))
        elif ("split" in low or "sub-division" in low) and (m := _SPLIT.search(p)):
            x, y = Decimal(m.group(1)), Decimal(m.group(2))
            if x <= 0 or y <= 0:
                raise ImportError_("bad split face values")
            out.append(Action("split", fv_from=x, fv_to=y, price_factor=y / x))
        elif "dividend" in low and (m := _CASH.search(p)):
            out.append(Action("dividend", cash=Decimal(m.group(1))))
        elif "rights" in low and (m := _RATIO.search(p)):
            out.append(Action("rights", int(m.group(1)), int(m.group(2))))
        elif "buy back" in low or "buyback" in low:
            out.append(Action("buyback"))
        else:
            out.append(Action("other"))
    return out


CA_REQUIRED = {"SYMBOL", "SERIES", "PURPOSE", "EX-DATE"}
CA_OPTIONAL = {
    "COMPANY NAME",
    "COMPANY",
    "FACE VALUE",
    "RECORD DATE",
    "BOOK CLOSURE START DATE",
    "BOOK CLOSURE END DATE",
    "BC START DATE",
    "BC END DATE",
    "ND START DATE",
    "ND END DATE",
    "ACTUAL PAYMENT DATE",
    "ISIN",
}


def corp_action_rows(p: Path) -> list[dict[str, Any]]:
    """Parse an NSE "Corporate Actions" export into typed rows (no database). Used by
    ``import_corp_actions`` and by the bar-store reconciliation (md/adjustment.py)."""
    rows = _csv(p, CA_REQUIRED, CA_OPTIONAL)
    data: list[dict[str, Any]] = []
    for r in rows:
        ex = _date(r["EX-DATE"])
        if ex is None:
            continue
        sym, series = r["SYMBOL"].upper(), r["SERIES"].upper()
        purpose = r["PURPOSE"]
        parts = [x for x in _SEP.split(purpose) if x.strip()] or [purpose]
        acts = parse_purpose(purpose)
        for i, a in enumerate(acts):
            data.append(
                {
                    "symbol": sym,
                    "series": series,
                    "ex_date": ex,
                    "record_date": _date(r.get("RECORD DATE", "")),
                    "kind": a.kind,
                    "ratio_num": a.ratio_num,
                    "ratio_den": a.ratio_den,
                    "fv_from": a.fv_from,
                    "fv_to": a.fv_to,
                    "cash_amount": a.cash,
                    "currency": "INR",
                    "price_factor": a.price_factor,
                    "purpose": (parts[i] if i < len(parts) else purpose)[:300],
                    "source": "nse_corp_actions_csv",
                    "source_ref": p.name[:200],
                }
            )
    return data


def import_corp_actions(engine: Engine, p: Path) -> int:
    data = corp_action_rows(p)
    t = _t(db.CorpAction)
    s = _t(db.Security)
    with engine.connect() as c:
        ids = {
            (r[1], r[2]): int(r[0])
            for r in c.execute(
                select(s.c.security_id, s.c.symbol, s.c.series).where(s.c.exchange == "NSE")
            )
        }
    for row in data:
        row["security_id"] = ids.get((row["symbol"], row["series"]))
    with engine.begin() as c:
        for i in range(0, len(data), 2000):
            c.execute(insert(t).values(data[i : i + 2000]).on_conflict_do_nothing())
    return len(data)


# ------------------------------------------------------------------ index constituents
IDX_REQUIRED = {"COMPANY NAME", "SYMBOL", "SERIES", "ISIN CODE"}
IDX_OPTIONAL = {"INDUSTRY"}
_ISIN = re.compile(r"^IN[A-Z0-9]{9}[0-9]$")
_DATE_IN_NAME = re.compile(r"(\d{4}-\d{2}-\d{2})")


def import_index_list(engine: Engine, p: Path, index_code: str, as_of: date) -> int:
    rows = _csv(p, IDX_REQUIRED, IDX_OPTIONAL)
    m, s = _t(db.IndexMembership), _t(db.Security)
    data = []
    for r in rows:
        isin = r["ISIN CODE"].upper()
        if not _ISIN.match(isin):
            raise ImportError_("bad ISIN in constituent list")
        data.append(
            {
                "index_code": index_code,
                "as_of": as_of,
                "symbol": r["SYMBOL"].upper(),
                "isin": isin,
                "industry": r.get("INDUSTRY", "")[:100],
                "company": r["COMPANY NAME"][:200],
                "source_ref": p.name[:200],
            }
        )
    if not data:
        raise ImportError_("no constituents")
    with engine.begin() as c:
        c.execute(insert(m).values(data).on_conflict_do_nothing())
        for d in data:
            c.execute(
                update(s)
                .where(s.c.exchange == "NSE", s.c.symbol == d["symbol"], s.c.isin.is_(None))
                .values(isin=d["isin"])
            )
    return len(data)


# ------------------------------------------------------------------ Screener export
# Section header (column A, upper-cased) -> (statement, period type).
SECTIONS = {
    "PROFIT & LOSS": ("pl", "Y"),
    "QUARTERS": ("quarters", "Q"),
    "BALANCE SHEET": ("bs", "Y"),
    "CASH FLOW:": ("cf", "Y"),
    "CASH FLOW": ("cf", "Y"),
}
# Blocks that reuse the previous block's annual dates (no own "Report Date" row).
SAME_DATES = {"PRICE:": ("price", "Y"), "DERIVED:": ("derived", "Y")}
# Items that are not crore amounts: (unit, multiplier)
UNITS = {
    "no. of equity shares": ("count", Decimal(1)),
    "new bonus shares": ("count", Decimal(1)),
    "face value": ("INR", Decimal(1)),
    "adjusted equity shares in cr": ("count", CRORE),
    "price:": ("INR", Decimal(1)),
}
META = {
    "number of shares": ("count", Decimal(1)),
    "face value": ("INR", Decimal(1)),
    "current price": ("INR", Decimal(1)),
    "market capitalization": ("INR", CRORE),
}


@dataclass(frozen=True)
class FundRow:
    statement: str
    period_type: str
    period_end: date
    item: str
    value: Decimal | None
    unit: str


def _dec(v: Any) -> Decimal | None:
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        raise ImportError_("bad number")
    if isinstance(v, int | Decimal):
        return Decimal(v)
    if isinstance(v, float):
        return Decimal(repr(v))  # exact text of the cell value, not binary float maths
    try:
        return Decimal(str(v).replace(",", "").strip())
    except InvalidOperation as e:
        raise ImportError_("bad number") from e


def _cell_date(v: Any) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return None


def parse_screener(rows: Sequence[Sequence[Any]]) -> tuple[str, list[FundRow]]:
    """'Data Sheet' rows -> (company name, values). Amounts in INR crore become INR."""
    company = ""
    out: list[FundRow] = []
    section: tuple[str, str] | None = None
    dates: list[date | None] = []
    for r in rows:
        if not r or r[0] is None:
            continue
        label = str(r[0]).strip()
        key = label.upper()
        if key == "COMPANY NAME" and len(r) > 1:
            company = str(r[1] or "").strip()
            continue
        if key in SECTIONS:
            section, dates = SECTIONS[key], []
            continue
        if key in SAME_DATES:
            section = SAME_DATES[key]
            if key == "DERIVED:":
                continue  # header only; the PRICE: row carries values on its own line
        if key == "REPORT DATE":
            dates = [_cell_date(v) for v in r[1:]]
            continue
        if section is None:
            m = META.get(label.lower())
            if m and len(r) > 1 and (val := _dec(r[1])) is not None:
                out.append(FundRow("meta", "Y", date.min, label, val * m[1], m[0]))
            continue
        if not dates:
            continue
        unit, mult = UNITS.get(label.lower(), ("INR", CRORE))
        for d, v in zip(dates, r[1:], strict=False):
            if d is None:
                continue
            val = _dec(v)
            out.append(
                FundRow(
                    section[0], section[1], d, label[:80], None if val is None else val * mult, unit
                )
            )
    if not company:
        raise ImportError_("no COMPANY NAME row (not a Screener Data Sheet?)")
    if not any(f.statement != "meta" for f in out):
        raise ImportError_("no statement rows found")
    return company, out


def available_at(period_type: str, period_end: date) -> datetime:
    """LODR Reg. 33 deadline (45 days after a quarter, 60 after the March quarter / year) -> the
    first instant after it (00:00 IST next day), in UTC. Conservative when the filing date is
    unknown."""
    days = 60 if (period_type == "Y" or period_end.month == 3) else 45
    d = period_end + timedelta(days=days + 1)
    return datetime.combine(d, time(0, 0), IST).astimezone(UTC)


_SUFFIX = {"ltd", "limited", "the", "co", "corp", "corporation", "inc", "plc"}


def _company_key(name: str) -> str:
    """'Reliance Industries Ltd.' -> 'reliance industries' (case, punctuation, legal suffixes)."""
    words = re.sub(r"[^a-z0-9& ]+", " ", name.lower()).split()
    return " ".join(w for w in words if w not in _SUFFIX)


def resolve_symbol(engine: Engine, stem: str, company: str) -> str:
    """File named SYMBOL.xlsx -> that symbol; else fuzzy match the company name against imported
    index constituent names (score >= 92); else fail and ask for a rename."""
    s, m = _t(db.Security), _t(db.IndexMembership)
    with engine.connect() as c:
        if c.execute(
            select(s.c.symbol).where(s.c.exchange == "NSE", s.c.symbol == stem.upper()).limit(1)
        ).first():
            return stem.upper()
        names = {
            _company_key(str(r[1])): str(r[0]) for r in c.execute(select(m.c.symbol, m.c.company))
        }
    key = _company_key(company)
    if key in names:
        return names[key]
    hit = process.extractOne(key, list(names), scorer=fuzz.token_sort_ratio) if names else None
    if hit and hit[1] >= 92:
        return names[hit[0]]
    raise ImportError_("cannot map company to an NSE symbol; rename the file to SYMBOL.xlsx")


def import_screener(engine: Engine, p: Path, basis: str, vintage: date) -> int:
    # Local import: only this importer needs it. No type stubs are published with openpyxl.
    from openpyxl import load_workbook  # type: ignore[import-untyped]

    if basis not in ("consolidated", "standalone"):
        raise ImportError_("basis must be consolidated or standalone")
    if p.stat().st_size > MAX_FILE:
        raise ImportError_("file too large")
    from openpyxl.utils.exceptions import InvalidFileException  # type: ignore[import-untyped]

    try:
        wb = load_workbook(p, read_only=True, data_only=True)
    except (zipfile.BadZipFile, InvalidFileException, OSError, KeyError) as e:
        raise ImportError_("not a valid .xlsx workbook") from e
    try:
        if "Data Sheet" not in wb.sheetnames:
            raise ImportError_("no 'Data Sheet' sheet")
        rows = [list(r) for r in wb["Data Sheet"].iter_rows(values_only=True)]
    finally:
        wb.close()
    company, vals = parse_screener(rows)
    symbol = resolve_symbol(engine, p.stem, company)
    t = _t(db.Fundamental)
    data = [
        {
            "symbol": symbol,
            "period_end": v.period_end if v.statement != "meta" else vintage,
            "period_type": v.period_type,
            "statement": v.statement,
            "item": v.item,
            "basis": basis,
            "source": "screener_xlsx",
            "vintage": vintage,
            "value": v.value,
            "unit": v.unit,
            "currency": "INR" if v.unit == "INR" else None,
            "available_at": (
                available_at(v.period_type, v.period_end)
                if v.statement != "meta"
                else datetime.combine(vintage, time(0, 0), IST).astimezone(UTC)
            ),
            "available_rule": "lag_rule" if v.statement != "meta" else "snapshot",
            "source_ref": p.name[:200],
        }
        for v in vals
    ]
    with engine.begin() as c:
        for i in range(0, len(data), 2000):
            c.execute(insert(t).values(data[i : i + 2000]).on_conflict_do_nothing())
    return len(data)


# ------------------------------------------------------------------ inbox scan
def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def scan_inbox(engine: Engine, inbox: Path, today: date) -> list[tuple[str, str, int]]:
    """Import every new file under ``inbox``. Returns (file, outcome, rows) per file seen."""
    log_t = _t(db.ImportLog)
    with engine.connect() as c:
        seen = {str(r[0]) for r in c.execute(select(log_t.c.sha256))}
    results: list[tuple[str, str, int]] = []
    jobs: list[tuple[Path, str]] = []
    jobs += [(p, "corp_actions") for p in sorted((inbox / "corp_actions").glob("*.csv"))]
    jobs += [(p, "index") for p in sorted((inbox / "index").glob("*/*.csv"))]
    jobs += [(p, "screener") for p in sorted((inbox / "screener").glob("*/*.xlsx"))]
    # Constituent lists first: the Screener importer maps company names through them.
    jobs.sort(key=lambda x: {"index": 0, "corp_actions": 1, "screener": 2}[x[1]])
    for p, kind in jobs:
        rel = str(p.relative_to(inbox))
        digest = sha256(p)
        if digest in seen:
            continue
        try:
            if kind == "corp_actions":
                n = import_corp_actions(engine, p)
            elif kind == "index":
                m = _DATE_IN_NAME.search(p.name)
                as_of = date.fromisoformat(m.group(1)) if m else today
                n = import_index_list(engine, p, p.parent.name.upper(), as_of)
            else:
                n = import_screener(engine, p, p.parent.name.lower(), today)
        except (ImportError_, ValueError, KeyError) as e:
            results.append((rel, f"error: {str(e)[:200]}", 0))
            continue
        st = p.stat()
        with engine.begin() as c:
            stmt = insert(log_t).values(
                path=f"inbox/{rel}"[:300],
                kind=kind,
                size=st.st_size,
                mtime=round(st.st_mtime, 6),
                sha256=digest,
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
        seen.add(digest)
        results.append((rel, "imported", n))
    return results
