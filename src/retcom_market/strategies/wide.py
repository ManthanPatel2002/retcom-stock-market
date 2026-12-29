"""Wide backtest universe from the history database (``hist.candles_1d``, about 3,600 NSE shares).

The normal backtest uses today's F&O list (about 230 shares) for every past year, so it only sees
companies that later became large. Here the list is rebuilt for every month from what was known
then: the ``TOP_N`` most traded shares of the previous months. A strategy that only works on the
winners of today fails this test.

Limits, shown in every result: the share list starts from the NSE master of December 2026, so
companies that were delisted earlier are missing (the bias is smaller, not gone), and there are no
fundamentals for these shares, so only price-based daily strategies can use it.

Knowledge: 17-quant/survivorship-bias.md, 17-quant/robustness-testing.md,
23-financial-data/data-engineering.md §4.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.engine import Engine

from retcom_market.advisor.indicators import Bar
from retcom_market.hist import db as hdb
from retcom_market.md import bulk
from retcom_market.strategies import data as sdata
from retcom_market.strategies.base import Strategy
from retcom_market.strategies.engine import IST, Dataset
from retcom_market.strategies.universe import Membership, UniverseHistory, validate

# [Strategy] values, chosen before any wide test was run.
TOP_N = 300
RANK_MONTHS = 6  # turnover is averaged over this many earlier months
MIN_MONTHS = 5  # a new listing waits until it has this many
MIN_MONTH_BARS = 12
MIN_PRICE = 20  # rupees: below this one tick is a large part of the price
PAD_DAYS = 500  # bars kept before a share joins (12-month indicators) and after it leaves
JUMP_DOWN, JUMP_UP = Decimal("0.6"), Decimal("1.7")
SOURCE = "wide_liquidity"
# Exchange-traded funds share the EQ series and the master gives no type: matched by symbol.
FUND = re.compile(r"(BEES|ETF|CASE|IETF)$|^(LIQ|SETF|MON100|MAFANG|MOM\d|NV20|CPSEETF)|ETF")

MonthRow = tuple[int, date, float, float, int]  # security, month, mean turnover, mean close, bars


def supports(strat: Strategy) -> bool:
    return strat.timeframe == "1d" and not strat.needs


def month_add(m: date, n: int) -> date:
    k = m.year * 12 + m.month - 1 + n
    return date(k // 12, k % 12 + 1, 1)


def monthly_turnover(engine: Engine, start: date, end: date) -> list[MonthRow]:
    c = hdb.Candle1d
    s = hdb.Security
    month = func.date_trunc("month", func.timezone("Asia/Kolkata", c.ts)).label("month")
    q = (
        select(c.security_id, month, func.avg(c.close_p * c.volume), func.avg(c.close_p),
               func.count())
        .join(s, s.security_id == c.security_id)
        .where(s.kind == "EQ", s.exchange == "NSE", s.series.in_(("EQ", "BE", "BZ")),
               c.ts >= _midnight(start), c.ts < _midnight(end))
        .group_by(c.security_id, month)
    )  # fmt: skip
    with engine.connect() as con:
        return [
            (int(sid), m.date() if isinstance(m, datetime) else m, float(t), float(p), int(n))
            for sid, m, t, p, n in con.execute(q)
        ]


def members_by_month(
    rows: Iterable[MonthRow], funds: set[int], start: date, end: date, top_n: int = TOP_N
) -> dict[date, set[int]]:
    """For each month start in [start, end]: the most traded shares of the months before it.
    Nothing from the month itself or later is used."""
    by: dict[date, dict[int, tuple[float, float]]] = defaultdict(dict)
    for sid, m, turnover, price, bars in rows:
        if sid not in funds and bars >= MIN_MONTH_BARS:
            by[m][sid] = (turnover, price)
    out: dict[date, set[int]] = {}
    m = start.replace(day=1)
    while m <= end:
        back = [by.get(month_add(m, -k), {}) for k in range(1, RANK_MONTHS + 1)]
        seen: dict[int, list[float]] = defaultdict(list)
        for months in back:
            for sid, (t, _) in months.items():
                seen[sid].append(t)
        rank = sorted(
            (
                (-sum(ts) / len(ts), sid)
                for sid, ts in seen.items()
                if len(ts) >= MIN_MONTHS and sid in back[0] and back[0][sid][1] >= MIN_PRICE * 100
            )
        )
        out[m] = {sid for _, sid in rank[:top_n]}
        m = month_add(m, 1)
    return out


def intervals(months: Mapping[date, set[int]]) -> dict[int, list[tuple[date, date | None]]]:
    """Month sets -> [from, to) intervals per security (``None`` = member in the last month)."""
    out: dict[int, list[tuple[date, date | None]]] = defaultdict(list)
    opened: dict[int, date] = {}
    for m in sorted(months):
        for sid in sorted(set(opened) - months[m]):
            out[sid].append((opened.pop(sid), m))
        for sid in months[m]:
            opened.setdefault(sid, m)
    for sid, since in opened.items():
        out[sid].append((since, None))
    return dict(out)


def _midnight(d: date) -> datetime:
    return datetime.combine(d, time(0), IST)


def has_break(bars: Sequence[Bar]) -> bool:
    """A price scale change that was never adjusted: returns across it are not real."""
    return any(
        all(x < JUMP_DOWN * a.close or x > JUMP_UP * a.close for x in (b.open, b.close))
        for a, b in pairwise(bars)
    )


def _rs(paise: int) -> Decimal:
    return Decimal(paise) / 100


def load_bars(
    engine: Engine, spans: Mapping[int, tuple[date, date]], batch: int = 40
) -> dict[int, list[Bar]]:
    """Daily bars per security inside its own [from, to] span. Rows with impossible prices are
    skipped, as in ``strategies.data.to_bars``."""
    c = hdb.Candle1d
    ids = sorted(spans)
    out: dict[int, list[Bar]] = {}
    for i in range(0, len(ids), batch):
        part = ids[i : i + batch]
        lo, hi = min(spans[x][0] for x in part), max(spans[x][1] for x in part)
        q = (
            select(c.security_id, c.ts, c.open_p, c.high_p, c.low_p, c.close_p, c.volume)
            .where(c.security_id.in_(part), c.ts >= _midnight(lo),
                   c.ts < _midnight(hi + timedelta(days=1)))
            .order_by(c.security_id, c.ts)
        )  # fmt: skip
        with engine.connect() as con:
            for sid, ts, o, h, low, cl, v in con.execute(q):
                if low <= 0 or h < max(o, cl, low) or low > min(o, cl):
                    continue
                if not spans[sid][0] <= ts.astimezone(IST).date() <= spans[sid][1]:
                    continue
                bar = Bar(ts, _rs(o), _rs(h), _rs(low), _rs(cl), int(v or 0))
                out.setdefault(sid, []).append(bar)
    return out


def names(engine: Engine) -> dict[int, tuple[str, str]]:
    """security_id -> (unique name, token). Two rows may share a symbol (EQ and BE lines)."""
    s = hdb.Security
    with engine.connect() as con:
        rows = con.execute(
            select(s.security_id, s.symbol, s.series, s.token)
            .where(s.kind == "EQ", s.exchange == "NSE")
            .order_by(s.active.desc(), s.security_id)
        ).all()
    out: dict[int, tuple[str, str]] = {}
    used: set[str] = set()
    for sid, sym, series, token in rows:
        name = str(sym) if sym not in used else f"{sym}.{series or 'X'}{token}"
        used.add(name)
        out[int(sid)] = (name, str(token))
    return out


def build(engine: Engine, data_dir: Path, start: date, end: date, top_n: int = TOP_N) -> Dataset:
    """A ``Dataset`` whose stocks are the point-in-time liquid universe. Indices come from the
    same Parquet store as the normal backtest."""
    ids = names(engine)
    funds = {sid for sid, (n, _) in ids.items() if FUND.search(n)}
    first = month_add(start.replace(day=1), -RANK_MONTHS)
    months = members_by_month(
        monthly_turnover(engine, first, end + timedelta(days=1)), funds, start, end, top_n
    )
    iv = intervals(months)
    if not iv:
        raise ValueError("no wide universe: hist.candles_1d has no data for this window")
    pad = timedelta(days=PAD_DAYS)
    spans = {
        sid: (xs[0][0] - pad, end if xs[-1][1] is None else min(end, xs[-1][1] + pad))
        for sid, xs in iv.items()
    }
    bars = load_bars(engine, spans)
    issues: dict[str, dict[str, int]] = {}
    daily: dict[str, Sequence[Bar]] = {}
    for sid, bs in bars.items():
        if has_break(bs):
            issues[ids[sid][0]] = {"price_scale_break": 1}  # left out, and counted
        else:
            daily[ids[sid][0]] = bs
    members = [
        Membership(ids[sid][0], "NSE", ids[sid][1], False, a, b, "hist.candles_1d turnover")
        for sid, xs in iv.items()
        for a, b in xs
        if ids[sid][0] in daily
    ]
    history: UniverseHistory = validate(
        f"wide-top{top_n}", start.replace(day=1), end, "hist.candles_1d monthly turnover", members
    )
    idx = bulk.universe_indices()
    warm = sdata.warm_start(start)
    return Dataset(
        daily=daily,
        index=sdata.load_daily(data_dir / "hist", idx, warm, end),
        universe=[(j.name, j.exchange, j.token, j.is_index)
                  for j in sorted([*history.instruments(), *idx])],
        universe_source=SOURCE,
        load_issues=issues,
        membership=history,
    )  # fmt: skip
