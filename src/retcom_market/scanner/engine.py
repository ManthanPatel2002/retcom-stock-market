"""Market-wide EOD scan: every trading strategy version (lifecycle ``approved``/``paper``, the
B-01 rule) over the included universe, from local bars only (no provider call per candle, no LLM).

Per strategy version:
1. skip if no new bar day since its last successful EOD scan (incremental cursor in
   ``advisor.scan_runs``), or if it needs data the scanner does not load (intraday 1m bars,
   options chains, live news): those run in their own services;
2. ``signals()`` → confirmed, ``setup()`` (when the template has one) → forming;
3. move every active opportunity through ``states.on_scan`` and record each change;
4. follow linked recommendations (``states.on_rec``).

The scanner never submits: a confirmed setup becomes ``paper_eligible`` only when the existing
pipeline (specialists → consensus → risk → ``store.submit``) publishes a rec for it.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.advisor.indicators import Bar
from retcom_market.hist import db as hdb
from retcom_market.scanner import bars as sbars
from retcom_market.scanner import events, states, universe
from retcom_market.strategies.base import Context, Forming, Signal, Strategy

IST = ZoneInfo("Asia/Kolkata")
SUPPORTED_NEEDS = frozenset({"fundamentals"})
ACTIVE = tuple(s for s in states.ORDER if s not in states.TERMINAL)


@dataclass
class Summary:
    strategy_id: str
    version: int | None
    status: str
    symbols: int = 0
    forming: int = 0
    confirmed: int = 0
    moves: dict[str, int] = field(default_factory=dict)
    note: str = ""


def _version(source: str) -> int | None:
    parts = source.split(":")  # "version:<n>:<status>"
    return int(parts[1]) if len(parts) == 3 and parts[1].isdigit() else None


def bar_days_between(engine: Engine, a: date, b: date) -> int:
    """Sessions in (a, b] from ``hist.calendar``; weekdays when the calendar has none."""
    t = hdb.TradingDay
    with Session(engine) as s:
        n = s.scalar(select(func.count()).where(t.segment == "NSE_EQ", t.day > a, t.day <= b))
    if n:
        return int(n)
    return sum(1 for i in range(1, (b - a).days + 1) if (a + timedelta(days=i)).weekday() < 5)


def add_bar_days(d: date, n: int) -> date:
    """``n`` weekdays after ``d`` (exchange holidays not removed: conservative for expiry)."""
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def _fundamentals(data_dir: Path | None, day: date) -> dict[str, Mapping[str, Any]]:
    if data_dir is None:
        return {}
    from retcom_market.fundamentals import pit
    from retcom_market.strategies.data import FUND_FILE, LIVE_LEGACY_ZERO, load_fundamentals

    out: dict[str, Mapping[str, Any]] = {}
    for sym, rows in load_fundamentals(data_dir / FUND_FILE, LIVE_LEGACY_ZERO).items():
        row = pit.as_of(rows, day)
        if row is not None:
            out[sym] = row
    return out


def _cursor(s: Session, sid: str, version: int | None) -> date | None:
    r = adb.ScanRun
    return s.scalar(
        select(func.max(r.bar_day)).where(
            r.strategy_id == sid,
            r.strategy_version == version,
            r.mode == "eod",
            r.status == "ok",
        )
    )


def _event(
    s: Session,
    o: adb.Opportunity,
    to: str,
    reason: str,
    run_id: int,
    at: datetime,
    sink: list[dict[str, Any]] | None = None,
) -> None:
    if sink is not None:
        body = events.safe_build(
            {
                "opportunity_id": o.id,
                "strategy_id": o.strategy_id,
                "strategy_version": o.strategy_version,
                "symbol": o.symbol,
                "side": o.side,
                "from_state": o.state or None,
                "to_state": to,
                "reason": reason[:200],
                "entry": None if o.entry is None else format(o.entry, "f"),
                "stop": None if o.stop is None else format(o.stop, "f"),
            },
            at,
        )
        if body is not None:
            sink.append(body)
    s.add(
        adb.OpportunityEvent(
            opportunity_id=o.id,
            at=at,
            from_state=o.state,
            to_state=to,
            reason=reason[:200],
            scan_run_id=run_id,
        )
    )
    o.state = to
    o.updated_at = at
    if to in states.TERMINAL:
        o.closed_at = at


def apply_scan(
    s: Session,
    strat: Strategy,
    version: int,
    bar_day: date,
    confirmed: Sequence[Signal],
    forming: Sequence[Forming],
    closes: Mapping[str, Decimal],
    run_id: int,
    now: datetime,
    days_between: Callable[[date, date], int],
    sink: list[dict[str, Any]] | None = None,
) -> dict[str, int]:
    o = adb.Opportunity
    active = {
        (r.symbol, r.side): r
        for r in s.scalars(
            select(o).where(
                o.strategy_id == strat.id,
                o.strategy_version == version,
                o.state.in_(ACTIVE),
            )
        )
    }
    moves: dict[str, int] = {}

    def move(row: adb.Opportunity, m: states.Move | None) -> None:
        if m is not None and states.allowed(row.state, m.to):  # type: ignore[arg-type]
            _event(s, row, m.to, m.reason, run_id, now, sink)
            moves[m.to] = moves.get(m.to, 0) + 1

    def observe(row: adb.Opportunity, kind: str, absent: int = 0) -> None:
        seen_ = states.Seen(kind, bar_day, closes.get(row.symbol))  # type: ignore[arg-type]
        move(
            row,
            states.on_scan(
                row.state,  # type: ignore[arg-type]
                seen_,
                last_seen_day=row.last_seen_day,
                stop=row.stop,
                side=row.side,
                valid_until=row.valid_until,
                bar_days_absent=absent,
            ),
        )

    def new(sym: str, side: str, state: str, reason: str) -> adb.Opportunity:
        row = adb.Opportunity(
            id=str(uuid.uuid4()),
            strategy_id=strat.id,
            strategy_version=version,
            agent=getattr(strat, "agent", ""),
            style=str(getattr(strat, "style", "")),
            symbol=sym,
            side=side,
            state="",
            setup_day=bar_day,
            last_seen_day=bar_day,
            trigger="",
            targets=[],
            reasons=[],
            data_quality={},
            created_at=now,
            updated_at=now,
        )
        s.add(row)
        s.flush()
        _event(s, row, state, reason, run_id, now, sink)
        moves[state] = moves.get(state, 0) + 1
        active[(sym, side)] = row
        return row

    seen: set[tuple[str, str]] = set()
    for sig in confirmed:
        key: tuple[str, str] = (sig.symbol, sig.side)
        seen.add(key)
        row = active.get(key)
        fresh = row is None or row.state == "forming"
        if row is None:
            row = new(sig.symbol, sig.side, "confirmed", "trigger fired")
        if fresh:
            row.entry, row.stop = sig.entry, sig.stop
            row.targets = [[str(p), q] for p, q in sig.targets]
            row.valid_until = add_bar_days(bar_day, sig.valid_days)
            row.reasons = list(sig.reasons)[:10]
        observe(row, "confirmed")
        row.last_seen_day = bar_day
    for f in forming:
        key = (f.symbol, f.side)
        if key in seen:
            continue
        seen.add(key)
        row = active.get(key) or new(f.symbol, f.side, "forming", "filters pass; trigger pending")
        row.trigger, row.trigger_level = f.waiting_for[:120], f.level
        if row.state == "forming":
            row.reasons = list(f.reasons)[:10]
        observe(row, "forming")
        row.last_seen_day = bar_day
    for k, row in list(active.items()):
        if k not in seen:
            observe(row, "absent", days_between(row.last_seen_day, bar_day))
    return moves


def link_recs(
    s: Session, now: datetime, sink: list[dict[str, Any]] | None = None
) -> dict[str, int]:
    """Follow published recs for active opportunities (same strategy version, symbol, side,
    created on or after the setup day)."""
    o, r = adb.Opportunity, adb.Recommendation
    moves: dict[str, int] = {}
    for row in s.scalars(
        select(o).where(o.state.in_(("confirmed", "paper_eligible", "paper_entered")))
    ):
        rec = None
        if row.rec_id:
            rec = s.get(r, row.rec_id)
        else:
            since = datetime.combine(row.setup_day, time(0), IST).astimezone(UTC)
            rec = s.scalars(
                select(r)
                .where(
                    r.strategy_id == row.strategy_id,
                    r.strategy_version == row.strategy_version,
                    r.symbol == row.symbol,
                    r.side == row.side,
                    r.published,
                    r.created_at >= since,
                )
                .order_by(r.created_at)
                .limit(1)
            ).first()
            if rec is not None:
                row.rec_id = rec.id
        m = states.on_rec(row.state, rec.status if rec else None)  # type: ignore[arg-type]
        if m is not None and states.allowed(row.state, m.to):  # type: ignore[arg-type]
            _event(s, row, m.to, m.reason, 0, now, sink)
            moves[m.to] = moves.get(m.to, 0) + 1
    return moves


def run_eod(
    engine: Engine,
    day: date,
    strategies: Sequence[Strategy],
    *,
    data_dir: Path | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    force: bool = False,
    publish: Callable[[list[dict[str, Any]]], int] = events.publish,
) -> list[Summary]:
    from retcom_market.strategies import live

    members = universe.build(engine, day)
    universe.save(engine, day, members)
    symbols = [m.symbol for m in members if m.included]
    with Session(engine) as s:
        plans = live.scan_plan(s, strategies)
    out: list[Summary] = []
    loaded: dict[str, list[Bar]] | None = None
    index: dict[str, list[Bar]] = {}
    fund: dict[str, Mapping[str, Any]] | None = None

    for plan in plans:
        strat, version = plan.strategy, _version(plan.source)
        sm = Summary(strat.id, version, "skipped")
        out.append(sm)
        if plan.params is None:
            sm.note = plan.why
        elif strat.timeframe != "1d":
            sm.note = "intraday template: runs on live 1m bars in the strategy service"
        elif set(strat.needs) - SUPPORTED_NEEDS:
            sm.note = (
                f"needs {sorted(set(strat.needs) - SUPPORTED_NEEDS)}: not loaded by the scanner"
            )
        elif not symbols:
            sm.note = "no symbol passes the universe filter"
        if sm.note:
            _record(engine, strat.id, version, None, sm, now())
            continue
        assert plan.params is not None and version is not None  # noqa: S101  # checked above
        if loaded is None:
            loaded = sbars.load_daily(engine, symbols, day)
            index = sbars.load_index(engine, day)
        bar_day = max((b[-1].ts.astimezone(IST).date() for b in loaded.values() if b), default=None)
        if bar_day is None:
            sm.note = "no bars loaded"
            _record(engine, strat.id, version, None, sm, now())
            continue
        with Session(engine) as s:
            cur = _cursor(s, strat.id, version)
        if cur is not None and cur >= bar_day and not force:
            sm.note = f"no new bars since {cur}"
            _record(engine, strat.id, version, bar_day, sm, now())
            continue
        if "fundamentals" in strat.needs and fund is None:
            fund = _fundamentals(data_dir, bar_day)
        ctx = Context(
            now(),
            bar_day,
            loaded,
            index,
            (fund or {}) if "fundamentals" in strat.needs else {},
            fundamentals_mode="require" if "fundamentals" in strat.needs else "ignore",
        )
        sigs = strat.signals(ctx, plan.params)
        setup = getattr(strat, "setup", None)
        forms: list[Forming] = setup(ctx, plan.params) if callable(setup) else []
        closes = {k: v[-1].close for k, v in loaded.items() if v}
        t = now()
        sink: list[dict[str, Any]] = []
        with Session(engine) as s, s.begin():
            run = adb.ScanRun(
                mode="eod", strategy_id=strat.id, strategy_version=version, bar_day=bar_day,
                started_at=t, status="ok", symbols=len(loaded), forming=len(forms),
                confirmed=len(sigs), note="" if callable(setup) else "no forming stage",
            )  # fmt: skip
            s.add(run)
            s.flush()
            sm.moves = apply_scan(
                s, strat, version, bar_day, sigs, forms, closes, run.id, t,
                lambda a, b: bar_days_between(engine, a, b), sink,
            )  # fmt: skip
            run.finished_at = now()
            sm.note = run.note
        publish(sink)  # after the commit: the DB is the source of truth
        sm.status, sm.symbols, sm.forming, sm.confirmed = "ok", len(loaded), len(forms), len(sigs)
    sink2: list[dict[str, Any]] = []
    with Session(engine) as s, s.begin():
        linked = link_recs(s, now(), sink2)
    publish(sink2)
    if linked:
        out.append(Summary("(recommendations)", None, "ok", moves=linked))
    return out


def _record(
    engine: Engine, sid: str, version: int | None, bar_day: date | None, sm: Summary, t: datetime
) -> None:
    with Session(engine) as s, s.begin():
        s.add(
            adb.ScanRun(
                mode="eod", strategy_id=sid, strategy_version=version, bar_day=bar_day,
                started_at=t, finished_at=t, status="skipped", symbols=0, forming=0,
                confirmed=0, note=sm.note[:200],
            )
        )  # fmt: skip
