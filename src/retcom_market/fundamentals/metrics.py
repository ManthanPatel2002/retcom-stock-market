"""One definition of every fundamental metric (knowledge/03-fundamental-analysis/key-ratios.md).

Inputs are one annual row: money in ₹ crore (``*_cr``), ``shares_cr`` in crore shares, so EPS is
₹ per share. Prices are ₹. Every metric is a ``Decimal`` or ``None``; a ``None`` always comes with
a reason in ``Metrics.missing`` (input absent, or the ratio is undefined, e.g. PAT <= 0). Nothing
is guessed or filled in.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

D = Decimal
ZERO = D(0)


@dataclass(frozen=True)
class Metric:
    name: str
    unit: str
    formula: str


METRICS: dict[str, Metric] = {
    m.name: m
    for m in (
        Metric("roce_pct", "%", "ebit_cr / (equity_cr + total_debt_cr) * 100; capital > 0"),
        Metric("ebit_margin_pct", "%", "ebit_cr / revenue_cr * 100; revenue > 0"),
        Metric("debt_equity", "x", "total_debt_cr / equity_cr; equity > 0"),
        Metric("interest_cover", "x", "ebit_cr / interest_cr; interest > 0"),
        Metric("cfo_pat", "x", "cfo_cr / pat_cr; PAT > 0"),
        Metric("eps", "INR/share", "pat_cr / shares_cr; shares > 0"),
        Metric("pe", "x", "price / eps; EPS > 0"),
        Metric("earnings_yield_pct", "%", "eps / price * 100; price > 0"),
        Metric("revenue_growth_1y_pct", "%", "(revenue_cr / revenue_prev_cr - 1) * 100"),
        Metric("sales_cagr_3y_pct", "%", "3-year CAGR of revenue_cr vs revenue_3y_ago_cr"),
        Metric("eps_cagr_3y_pct", "%", "3-year CAGR of eps vs eps_3y_ago"),
    )
}


@dataclass(frozen=True)
class Metrics:
    values: dict[str, Decimal | None]
    missing: dict[str, str]


def num(row: Mapping[str, Any], k: str) -> Decimal | None:
    """A row value as Decimal (rows hold Decimal, int or decimal strings), None if absent."""
    v = row.get(k)
    return None if v is None else D(str(v))


def cagr(now: Decimal, then: Decimal, years: int = 3) -> Decimal | None:
    if then <= 0 or now <= 0:
        return None
    growth: Decimal = (now / then) ** (D(1) / years)
    return (growth - 1) * 100


def compute(
    row: Mapping[str, Any], price: Decimal | None, only: frozenset[str] | None = None
) -> Metrics:
    """All metrics, or just ``only`` (plus EPS when a metric is built on it)."""
    g: dict[str, Decimal | None] = {k: num(row, k) for k in _INPUTS}
    g["price"] = price
    values: dict[str, Decimal | None] = {}
    missing: dict[str, str] = {}
    want = None if only is None else only | ({"eps"} if only & _ON_EPS else set())

    def put(name: str, needs: tuple[str, ...], why: str, fn: Callable[..., Decimal | None]) -> None:
        if want is not None and name not in want:
            return
        args = [g.get(k) for k in needs]
        absent = [k for k, a in zip(needs, args, strict=True) if a is None]
        v = None if absent else fn(*args)
        values[name] = g[name] = v
        if absent:
            missing[name] = "missing input: " + ",".join(absent)
        elif v is None:
            missing[name] = why

    put(
        "roce_pct",
        ("ebit_cr", "equity_cr", "total_debt_cr"),
        "capital employed <= 0",
        lambda e, q, d: e / (q + d) * 100 if q + d > 0 else None,
    )
    put("ebit_margin_pct", ("ebit_cr", "revenue_cr"), "revenue <= 0", _pct)
    put("debt_equity", ("total_debt_cr", "equity_cr"), "equity <= 0", _ratio)
    put("interest_cover", ("ebit_cr", "interest_cr"), "no interest expense", _ratio)
    put("cfo_pat", ("cfo_cr", "pat_cr"), "loss-making (PAT <= 0)", _ratio)
    put("eps", ("pat_cr", "shares_cr"), "shares <= 0", _ratio)
    put("pe", ("price", "eps"), "EPS <= 0", _ratio)
    put("earnings_yield_pct", ("eps", "price"), "price <= 0", _pct)
    put(
        "revenue_growth_1y_pct",
        ("revenue_cr", "revenue_prev_cr"),
        "prior revenue <= 0",
        lambda r, p: (r / p - 1) * 100 if p > 0 else None,
    )
    why = "start or end value <= 0"
    put("sales_cagr_3y_pct", ("revenue_cr", "revenue_3y_ago_cr"), why, cagr)
    put("eps_cagr_3y_pct", ("eps", "eps_3y_ago"), why, cagr)
    return Metrics(values, missing)


def _ratio(a: Decimal, b: Decimal) -> Decimal | None:
    return a / b if b > 0 else None


def _pct(a: Decimal, b: Decimal) -> Decimal | None:
    return a / b * 100 if b > 0 else None


_ON_EPS = frozenset({"pe", "earnings_yield_pct", "eps_cagr_3y_pct"})
_INPUTS = (
    "revenue_cr",
    "revenue_prev_cr",
    "revenue_3y_ago_cr",
    "ebit_cr",
    "pat_cr",
    "cfo_cr",
    "total_debt_cr",
    "equity_cr",
    "interest_cr",
    "shares_cr",
    "eps_3y_ago",
)
