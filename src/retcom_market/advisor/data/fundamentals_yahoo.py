"""Annual fundamentals from Yahoo Finance (free, unofficial, research use) -> ``FundamentalRow``.

Knowledge: 03-fundamental-analysis/key-ratios.md (inputs), strategies/DATA-AUDIT.md §6 (lag rule).
Point-in-time: a row is usable from ``filed_on`` = the first results date after the period end
(Yahoo earnings dates), else period end + 60 days (the statutory Q4 deadline lag). Values are INR,
converted to crore (1 cr = 1e7). Yahoo has no pledge or auditor-opinion data: those fields are
filled with neutral values **and listed in ``missing``**, so the scorecard can say "unknown"
instead of "no issue". Any failure is reported per symbol; nothing is invented.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import ValidationError

from retcom_market.advisor.data.manual_import import FundamentalRow

CRORE = Decimal(10_000_000)
LAG_DAYS = 60
NOT_IN_YAHOO = ("pledge_pct", "auditor_qualified")


@dataclass
class FetchResult:
    rows: list[dict[str, Any]] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)


def _num(v: Any) -> Decimal | None:
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    try:
        return Decimal(str(v))
    except InvalidOperation:
        return None


def _get(frame: Any, names: Iterable[str], col: int) -> Decimal | None:
    """First present, non-NaN value among ``names`` in column ``col`` of a Yahoo statement."""
    for n in names:
        if n in frame.index and frame.shape[1] > col:
            v = _num(frame.loc[n].iloc[col])
            if v is not None:
                return v
    return None


def _cr(v: Decimal | None) -> Decimal | None:
    return None if v is None else (v / CRORE).quantize(Decimal("0.01"))


def filed_on(period_end: date, result_dates: Iterable[date]) -> date:
    """First results date after the period end (within a year), else the lag rule."""
    after = sorted(d for d in result_dates if period_end < d <= period_end + timedelta(days=366))
    return (after[0] if after else period_end + timedelta(days=LAG_DAYS)) + timedelta(days=1)


def row_from_statements(
    symbol: str,
    inc: Any,
    bs: Any,
    cf: Any,
    info: dict[str, Any],
    result_dates: Iterable[date],
) -> dict[str, Any]:
    """One validated FundamentalRow as a JSON-ready dict plus ``missing``. Raises ValueError."""
    if inc is None or inc.shape[1] < 1:
        raise ValueError("no annual statements")
    period_end = inc.columns[0].date()
    revenue = _get(inc, ("Total Revenue", "Operating Revenue"), 0)
    pat = _get(inc, ("Net Income", "Net Income Common Stockholders"), 0)
    ebit = _get(inc, ("EBIT", "Operating Income", "Pretax Income"), 0)
    cfo = _get(cf, ("Operating Cash Flow",), 0)
    equity = _get(bs, ("Stockholders Equity", "Common Stock Equity"), 0)
    shares = _get(bs, ("Ordinary Shares Number", "Share Issued"), 0) or _num(
        info.get("sharesOutstanding")
    )
    price = _num(info.get("currentPrice") or info.get("regularMarketPrice"))
    need = {
        "revenue": revenue,
        "pat": pat,
        "ebit": ebit,
        "cfo": cfo,
        "equity": equity,
        "shares": shares,
        "price": price,
    }
    missing_core = [k for k, v in need.items() if v is None]
    if missing_core:
        raise ValueError("missing " + ",".join(missing_core))
    debt = _get(bs, ("Total Debt",), 0) or Decimal(0)
    interest = abs(
        _get(inc, ("Interest Expense", "Interest Expense Non Operating"), 0) or Decimal(0)
    )
    rev3 = _get(inc, ("Total Revenue", "Operating Revenue"), 3)
    eps3 = _get(inc, ("Diluted EPS", "Basic EPS"), 3)
    missing = list(NOT_IN_YAHOO)
    if rev3 is None:
        missing.append("revenue_3y_ago_cr")
    if eps3 is None:
        missing.append("eps_3y_ago")
    insiders = _num(info.get("heldPercentInsiders"))
    if insiders is None:
        missing.append("promoter_pct")
    raw = {
        "symbol": symbol,
        "sector": str(info.get("sector") or "unknown")[:60] or "unknown",
        "period_end": period_end,
        "filed_on": filed_on(period_end, result_dates),
        "revenue_cr": max(_cr(revenue) or Decimal(0), Decimal(0)),
        "ebit_cr": _cr(ebit),
        "pat_cr": _cr(pat),
        "cfo_cr": _cr(cfo),
        "total_debt_cr": _cr(debt),
        "equity_cr": _cr(equity),
        "interest_cr": _cr(interest),
        "shares_cr": _cr(shares),
        # [Uncertain] Yahoo "insiders" is used as the promoter-holding proxy for Indian companies.
        "promoter_pct": min(Decimal(100), (insiders or Decimal(0)) * 100).quantize(Decimal("0.01")),
        "pledge_pct": Decimal(0),
        "auditor_qualified": False,
        "price": price,
        "revenue_3y_ago_cr": max(_cr(rev3) or Decimal(0), Decimal(0)),
        "eps_3y_ago": eps3 if eps3 is not None else Decimal(0),
    }
    try:
        row = FundamentalRow.model_validate(raw)
    except ValidationError as e:
        raise ValueError(f"invalid: {e.errors()[0]['loc']}") from e
    return {**row.model_dump(mode="json"), "source": "yahoo", "missing": missing}


Loader = Callable[[str], tuple[Any, Any, Any, dict[str, Any], list[date]]]


def yahoo_loader(symbol: str) -> tuple[Any, Any, Any, dict[str, Any], list[date]]:
    import yfinance as yf

    t = yf.Ticker(f"{symbol}.NS")
    try:
        ed = t.get_earnings_dates(limit=12)
        dates = [] if ed is None else [i.date() for i in ed.index]
    except Exception:
        dates = []
    return t.income_stmt, t.balance_sheet, t.cashflow, dict(t.info or {}), dates


def fetch(
    symbols: Iterable[str], loader: Loader = yahoo_loader, pause_s: float = 1.0
) -> FetchResult:
    """One symbol at a time with a pause (politeness); failures are kept per symbol."""
    out = FetchResult()
    for i, sym in enumerate(symbols):
        if i and pause_s:
            time.sleep(pause_s)
        try:
            inc, bs, cf, info, dates = loader(sym)
            out.rows.append(row_from_statements(sym, inc, bs, cf, info, dates))
        except ValueError as e:
            out.failed[sym] = str(e)[:120]
        except Exception as e:
            out.failed[sym] = f"download_failed:{type(e).__name__}"
    return out


def history_rows(
    symbol: str, inc: Any, bs: Any, cf: Any, result_dates: Iterable[date]
) -> list[dict[str, Any]]:
    """Point-in-time annual rows (one per statement column, newest first) for backtests.

    No price here: valuation uses the price on the backtest day. Each row is usable from its
    ``filed_on`` (results date + 1, else the lag rule). Columns missing a core field are skipped.
    """
    if inc is None or inc.shape[1] < 1:
        return []
    out: list[dict[str, Any]] = []
    for col in range(inc.shape[1]):
        period_end = inc.columns[col].date()
        vals = {
            "revenue_cr": _get(inc, ("Total Revenue", "Operating Revenue"), col),
            "pat_cr": _get(inc, ("Net Income", "Net Income Common Stockholders"), col),
            "ebit_cr": _get(inc, ("EBIT", "Operating Income", "Pretax Income"), col),
            "cfo_cr": _get(cf, ("Operating Cash Flow",), col) if cf is not None else None,
            "equity_cr": _get(bs, ("Stockholders Equity", "Common Stock Equity"), col)
            if bs is not None
            else None,
            "shares_cr": _get(bs, ("Ordinary Shares Number", "Share Issued"), col)
            if bs is not None
            else None,
        }
        if any(v is None for v in vals.values()):
            continue
        debt = (_get(bs, ("Total Debt",), col) if bs is not None else None) or Decimal(0)
        interest = abs(
            _get(inc, ("Interest Expense", "Interest Expense Non Operating"), col) or Decimal(0)
        )
        prev = _get(inc, ("Total Revenue", "Operating Revenue"), col + 1)
        row: dict[str, Any] = {k: _cr(v) for k, v in vals.items()}
        row.update(
            symbol=symbol,
            period_end=period_end.isoformat(),
            filed_on=filed_on(period_end, result_dates).isoformat(),
            total_debt_cr=_cr(debt),
            interest_cr=_cr(interest),
            revenue_prev_cr=_cr(prev),
        )
        out.append({k: (str(v) if isinstance(v, Decimal) else v) for k, v in row.items()})
    return out
