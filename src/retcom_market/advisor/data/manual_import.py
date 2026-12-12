"""Manual import of files the user downloads in a browser (NSE ToU forbids automated collection).

Drop files into ``data/raw/inbox/`` and run ``advisor import --kind <kind> <file>``.
Kinds and expected columns (NSE layouts as of Dec 2026; [verify on the first real file]):
- ``fii_dii``: Category, Date, Buy Value, Sell Value, Net Value (Rs crore, provisional)
- ``participant_oi``: Client Type, Future Index Long, Future Index Short, ...
  (NSE fao_participant_oi CSV)
- ``bulk_block``: Date, Symbol, Security Name, Client Name, Buy/Sell, Quantity Traded, Trade Price
- ``fundamentals``: Retcom template (see FUNDAMENTAL_COLUMNS)
Rows are validated strictly; unknown columns are reported; bad rows are rejected with
the line number.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

MAX_BYTES = 5 * 1024 * 1024
Kind = Literal["fii_dii", "participant_oi", "bulk_block", "fundamentals"]


class ImportError_(ValueError):
    """Raised for files that can't be imported at all (wrong type, too big, no header)."""


def _norm(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_")


def _dec(v: str) -> Decimal:
    s = v.strip().replace(",", "")
    if s in ("", "-"):
        raise ValueError("empty number")
    try:
        d = Decimal(s)
    except InvalidOperation as exc:
        raise ValueError(f"not a number: {v!r}") from exc
    if not d.is_finite():
        raise ValueError("non-finite number")
    return d


def _date(v: str) -> date:
    s = v.strip()
    for fmt in ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%d %b %Y", "%d-%B-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognised date: {v!r}")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Crore = Annotated[Decimal, Field(ge=Decimal("-10000000"), le=Decimal("10000000"))]


class FiiDiiRow(_Strict):
    category: Literal["FII/FPI", "DII"]
    day: date
    buy_cr: Annotated[Decimal, Field(ge=0, le=Decimal("10000000"))]
    sell_cr: Annotated[Decimal, Field(ge=0, le=Decimal("10000000"))]
    net_cr: Crore


class ParticipantOiRow(_Strict):
    client_type: Literal["Client", "DII", "FII", "Pro", "TOTAL"]
    day: date
    fut_index_long: Annotated[int, Field(ge=0)]
    fut_index_short: Annotated[int, Field(ge=0)]
    fut_stock_long: Annotated[int, Field(ge=0)]
    fut_stock_short: Annotated[int, Field(ge=0)]
    opt_index_call_long: Annotated[int, Field(ge=0)]
    opt_index_put_long: Annotated[int, Field(ge=0)]
    opt_index_call_short: Annotated[int, Field(ge=0)]
    opt_index_put_short: Annotated[int, Field(ge=0)]


class DealRow(_Strict):
    day: date
    symbol: Annotated[str, Field(pattern=r"^[A-Z0-9&\-]{1,20}$")]
    client: Annotated[str, Field(min_length=1, max_length=200)]
    side: Literal["BUY", "SELL"]
    quantity: Annotated[int, Field(gt=0)]
    price: Annotated[Decimal, Field(gt=0, le=Decimal("10000000"))]
    deal_type: Literal["bulk", "block"]


FUNDAMENTAL_COLUMNS = (
    "symbol",
    "sector",
    "period_end",
    "filed_on",
    "revenue_cr",
    "ebit_cr",
    "pat_cr",
    "cfo_cr",
    "total_debt_cr",
    "equity_cr",
    "interest_cr",
    "shares_cr",
    "promoter_pct",
    "pledge_pct",
    "auditor_qualified",
    "price",
    "revenue_3y_ago_cr",
    "eps_3y_ago",
)


class FundamentalRow(_Strict):
    symbol: Annotated[str, Field(pattern=r"^[A-Z0-9&\-]{1,20}$")]
    sector: Annotated[str, Field(min_length=1, max_length=60)]
    period_end: date
    filed_on: date
    revenue_cr: Annotated[Decimal, Field(ge=0)]
    ebit_cr: Decimal
    pat_cr: Decimal
    cfo_cr: Decimal
    # None = not reported by the source (Yahoo); never 0. A manual CSV row must state every
    # value (an empty cell is refused), so a manual 0 is a real zero (Milestone C, FD-3).
    total_debt_cr: Annotated[Decimal, Field(ge=0)] | None
    equity_cr: Decimal
    interest_cr: Annotated[Decimal, Field(ge=0)] | None
    shares_cr: Annotated[Decimal, Field(gt=0)]
    promoter_pct: Annotated[Decimal, Field(ge=0, le=100)]
    pledge_pct: Annotated[Decimal, Field(ge=0, le=100)]
    auditor_qualified: bool
    price: Annotated[Decimal, Field(gt=0)]
    revenue_3y_ago_cr: Annotated[Decimal, Field(ge=0)] | None
    eps_3y_ago: Decimal | None


@dataclass
class ImportResult:
    kind: Kind
    rows: list[BaseModel] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)  # "line N: reason" (no row content)
    unknown_columns: list[str] = field(default_factory=list)

    def payload(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "rows": [r.model_dump(mode="json") for r in self.rows],
            "rejected": self.rejected,
            "unknown_columns": self.unknown_columns,
        }


def _read_rows(text: str, header_hint: str) -> tuple[list[str], list[tuple[int, list[str]]]]:
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if header_hint in _norm(ln)), None)
    if start is None:
        raise ImportError_(f"header with '{header_hint}' not found")
    reader = csv.reader(io.StringIO("\n".join(lines[start:])))
    header = [_norm(h) for h in next(reader)]
    body = [(start + 2 + i, r) for i, r in enumerate(reader) if any(c.strip() for c in r)]
    return header, body


def _parse_fii(header: list[str], row: list[str], _d: date | None) -> BaseModel:
    m = dict(zip(header, row, strict=False))
    cat = m.get("category", "").strip().upper()
    cat = "FII/FPI" if cat.startswith(("FII", "FPI")) else "DII" if cat.startswith("DII") else cat
    return FiiDiiRow(
        category=cat,  # type: ignore[arg-type]  # validated by Literal
        day=_date(m["date"]),
        buy_cr=_dec(m["buy_value"]),
        sell_cr=_dec(m["sell_value"]),
        net_cr=_dec(m["net_value"]),
    )


def _parse_poi(header: list[str], row: list[str], day: date | None) -> BaseModel:
    if day is None:
        raise ValueError("participant OI needs --date (the file has no date column)")
    m = dict(zip(header, row, strict=False))

    def n(k: str) -> int:
        v = _dec(m[k])
        if v != v.to_integral_value():
            raise ValueError(f"{k} must be a whole number")
        return int(v)

    return ParticipantOiRow(
        client_type=m["client_type"].strip(),  # type: ignore[arg-type]
        day=day,
        fut_index_long=n("future_index_long"),
        fut_index_short=n("future_index_short"),
        fut_stock_long=n("future_stock_long"),
        fut_stock_short=n("future_stock_short"),
        opt_index_call_long=n("option_index_call_long"),
        opt_index_put_long=n("option_index_put_long"),
        opt_index_call_short=n("option_index_call_short"),
        opt_index_put_short=n("option_index_put_short"),
    )


def _deal_parser(deal_type: Literal["bulk", "block"]) -> Callable[..., BaseModel]:
    def parse(header: list[str], row: list[str], _d: date | None) -> BaseModel:
        m = dict(zip(header, row, strict=False))
        price_key = next(k for k in header if k.startswith("trade_price"))
        qty = _dec(m["quantity_traded"])
        return DealRow(
            day=_date(m["date"]),
            symbol=m["symbol"].strip().upper(),
            client=m["client_name"].strip(),
            side=m["buy_sell"].strip().upper(),  # type: ignore[arg-type]
            quantity=int(qty),
            price=_dec(m[price_key]),
            deal_type=deal_type,
        )

    return parse


def _parse_fund(header: list[str], row: list[str], _d: date | None) -> BaseModel:
    m = dict(zip(header, row, strict=False))
    vals: dict[str, Any] = {}
    for col in FUNDAMENTAL_COLUMNS:
        raw = m[col].strip()
        if col in ("symbol",):
            vals[col] = raw.upper()
        elif col == "sector":
            vals[col] = raw
        elif col in ("period_end", "filed_on"):
            vals[col] = _date(raw)
        elif col == "auditor_qualified":
            if raw.lower() not in ("yes", "no", "true", "false", "y", "n"):
                raise ValueError("auditor_qualified must be yes/no")
            vals[col] = raw.lower() in ("yes", "true", "y")
        else:
            vals[col] = _dec(raw)
    return FundamentalRow(**vals)


_SPEC: dict[Kind, tuple[str, set[str], Callable[..., BaseModel]]] = {
    "fii_dii": (
        "category",
        {"category", "date", "buy_value", "sell_value", "net_value"},
        _parse_fii,
    ),
    "participant_oi": (
        "client_type",
        {
            "client_type",
            "future_index_long",
            "future_index_short",
            "future_stock_long",
            "future_stock_short",
            "option_index_call_long",
            "option_index_put_long",
            "option_index_call_short",
            "option_index_put_short",
        },
        _parse_poi,
    ),
    "bulk_block": (
        "client_name",
        {"date", "symbol", "client_name", "buy_sell", "quantity_traded"},
        _deal_parser("bulk"),
    ),
    "fundamentals": ("period_end", set(FUNDAMENTAL_COLUMNS), _parse_fund),
}


def import_file(
    path: Path, kind: Kind, *, day: date | None = None, deal_type: Literal["bulk", "block"] = "bulk"
) -> ImportResult:
    if path.suffix.lower() != ".csv":
        raise ImportError_("only .csv files are accepted")
    if path.stat().st_size > MAX_BYTES:
        raise ImportError_("file larger than 5 MB")
    text = path.read_bytes().decode("utf-8-sig", errors="strict")
    hint, required, parser = _SPEC[kind]
    if kind == "bulk_block":
        parser = _deal_parser(deal_type)
    header, body = _read_rows(text, hint)
    missing = required - set(header)
    if missing:
        raise ImportError_(f"missing columns: {sorted(missing)}")
    known = required | {"security_name", "remarks", "total_long_contracts", "total_short_contracts"}
    res = ImportResult(kind=kind, unknown_columns=sorted(set(header) - known - {""}))
    if kind == "bulk_block":
        res.unknown_columns = [c for c in res.unknown_columns if not c.startswith("trade_price")]
    for line_no, row in body:
        try:
            res.rows.append(parser(header, row, day))
        except (ValueError, KeyError, ValidationError, StopIteration) as exc:
            reason = type(exc).__name__ if isinstance(exc, ValidationError) else str(exc)[:120]
            res.rejected.append(f"line {line_no}: {reason}")
    return res
