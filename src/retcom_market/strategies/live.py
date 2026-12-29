"""Live scanner for the 5 templates → advisor recommendations (strategies/PLAN-5-STYLES.md P5).

The same ``signals()`` that is backtested runs on today's data:
- daily templates (swing_ft, longterm_ft, options_weekly) after the nightly daily top-up;
- intraday templates (intraday_news, options_intraday) at 09:45 IST with Angel One quotes and
  today's 1-minute bars.
Every signal becomes a ``Candidate`` and goes through the advisor's normal ``store.submit``
(knowledge check, regime fit, NEWS-CHECK, risk engine with veto, auto-pause). Accepted ideas
are "proposed" recommendations: the user can check them manually, and the auto paper trader
places them in paper accounts. Nothing here can reach a real broker endpoint.
"""

from __future__ import annotations

import asyncio
import contextlib
import io
import logging
from argparse import Namespace
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from functools import partial
from typing import Any

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor import cli as acli
from retcom_market.advisor import db as adb
from retcom_market.advisor import store
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.models import Candidate, RecommendationIn
from retcom_market.advisor.risk import load_risk_config
from retcom_market.advisor.rules import load_rules
from retcom_market.md import bulk
from retcom_market.md import db as mdb
from retcom_market.md.smartapi import SmartApiError
from retcom_market.strategies import factors as fx
from retcom_market.strategies import synth
from retcom_market.strategies.base import Context, Signal, Strategy, check_params
from retcom_market.strategies.engine import IST, Dataset

log = logging.getLogger(__name__)
D = Decimal

KNOWLEDGE = {
    "swing_ft": (
        "knowledge/20-recommendation-playbooks/swing-positional-playbook.md",
        "knowledge/03-fundamental-analysis/key-ratios.md",
        "knowledge/03-fundamental-analysis/earnings-quality-red-flags.md",
    ),
    "longterm_ft": (
        "knowledge/20-recommendation-playbooks/long-term-investing-playbook.md",
        "knowledge/03-fundamental-analysis/key-ratios.md",
        "knowledge/03-fundamental-analysis/valuation-methods.md",
    ),
    "intraday_news": (
        "knowledge/20-recommendation-playbooks/intraday-playbook.md",
        "knowledge/03-fundamental-analysis/earnings-quality-red-flags.md",
    ),
    "options_intraday": (
        "knowledge/20-recommendation-playbooks/options-playbook.md",
        "knowledge/14-derivatives/option-strategy-selection-and-risk.md",
    ),
    "options_weekly": (
        "knowledge/20-recommendation-playbooks/options-playbook.md",
        "knowledge/14-derivatives/option-strategy-selection-and-risk.md",
        "knowledge/14-derivatives/implied-volatility.md",
    ),
    "tech_orb": (
        "knowledge/05-technical-analysis/trading-setups.md",
        "knowledge/20-recommendation-playbooks/intraday-playbook.md",
    ),
    "tech_pullback": (
        "knowledge/20-recommendation-playbooks/swing-positional-playbook.md",
        "knowledge/05-technical-analysis/breadth-and-relative-strength.md",
    ),
    "tech_52wk_breakout": (
        "knowledge/20-recommendation-playbooks/swing-positional-playbook.md",
        "knowledge/05-technical-analysis/support-resistance-trend-volume.md",
    ),
    "tech_trend_hold": (
        "knowledge/20-recommendation-playbooks/long-term-investing-playbook.md",
        "knowledge/05-technical-analysis/breadth-and-relative-strength.md",
    ),
    "fund_results_day": (
        "knowledge/19-events/results-season-playbook.md",
        "knowledge/05-technical-analysis/trading-setups.md",
        "knowledge/03-fundamental-analysis/earnings-quality-red-flags.md",
    ),
    "fund_earnings_accel": (
        "knowledge/03-fundamental-analysis/quarterly-results.md",
        "knowledge/03-fundamental-analysis/key-ratios.md",
    ),
    "fund_quality_value": (
        "knowledge/20-recommendation-playbooks/long-term-investing-playbook.md",
        "knowledge/03-fundamental-analysis/valuation-methods.md",
        "knowledge/03-fundamental-analysis/earnings-quality-red-flags.md",
    ),
    "news_results_drift": ("knowledge/19-events/results-season-playbook.md",),
    "news_rerating_hold": (
        "knowledge/19-events/results-season-playbook.md",
        "knowledge/20-recommendation-playbooks/long-term-investing-playbook.md",
    ),
    "ft_quality_orb": (
        "knowledge/05-technical-analysis/trading-setups.md",
        "knowledge/03-fundamental-analysis/key-ratios.md",
    ),
}
TIMEFRAME = {
    "swing": "swing",
    "long_term": "long_term",
    "intraday": "intraday",
    "options_intraday": "intraday",
    "options_weekly": "weekly_expiry",
}
NEWS_SCOPE = TIMEFRAME
QUOTE_BATCH = 50


@dataclass
class ScanResult:
    strategy_id: str
    run_id: str
    signals: int = 0
    accepted: list[str] = field(default_factory=list)
    vetoed: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    note: str = ""


# ── parameters in use ──────────────────────────────────────────────────────────────────────────
MIN_OOS_TRADES = 30


def adoptable(report: Mapping[str, Any]) -> bool:
    """A walk-forward result may set live params only with ≥ 30 out-of-sample trades and a
    positive out-of-sample expectancy (synthetic option results included: they are labelled, and
    forward paper still decides promotion)."""
    e = report.get("expectancy_r")
    return int(report.get("trades") or 0) >= MIN_OOS_TRADES and e is not None and float(e) > 0


@dataclass(frozen=True)
class ScanPlan:
    """One template in the legacy ``strategies scan``: run it with ``params``, or skip it
    (``why``)."""

    strategy: Strategy
    params: dict[str, Decimal] | None
    source: str
    why: str = ""


def scan_plan(s: Session, strats: Sequence[Strategy]) -> list[ScanPlan]:
    """B-01: the legacy scan runs a template only through a lifecycle version that trades
    (``approved`` first, then ``paper``), with that version's params. This is the same rule as
    ``agents.service.scan``. It never creates version rows and never adopts walk-forward params
    on its own, so retired, suspended, candidate and backtested strategies cannot reach a book."""
    from retcom_market.agents import lifecycle

    out: list[ScanPlan] = []
    for strat in strats:
        tv = lifecycle.trading_versions(s, strat)
        if not tv:
            rows = lifecycle.versions(s, strat.id)
            status = rows[0].status if rows else "no_version"
            out.append(ScanPlan(strat, None, "", f"lifecycle:{status}"))
            continue
        v = tv[0]
        out.append(ScanPlan(strat, dict(v.params), f"version:{v.version}:{v.status}"))
    return out


def active_params(s: Session, strat: Strategy) -> tuple[dict[str, Decimal], str]:
    """Params of the newest adoptable walk-forward report (self-improvement), else defaults."""
    rows = s.scalars(
        select(adb.StrategyBacktest)
        .where(
            adb.StrategyBacktest.strategy_id == strat.id,
            adb.StrategyBacktest.kind == "walk_forward",
        )
        .order_by(adb.StrategyBacktest.created_at.desc())
        .limit(20)
    ).all()
    for row in rows:
        if not row.params or not adoptable(row.report or {}):
            continue
        try:
            return check_params(strat, {k: D(v) for k, v in row.params.items()}), row.id
        except (ValueError, ArithmeticError):
            log.warning("ignoring invalid stored params for %s", strat.id)
    return check_params(strat, {}), "defaults"


# ── candidates ─────────────────────────────────────────────────────────────────────────────────
def equity_candidate(
    strat: Strategy, sig: Signal, bars: Sequence[Bar], snap: str, as_of: datetime, sector: str
) -> dict[str, Any]:
    atr = fx.atr_last(bars) or abs(sig.entry - sig.stop)
    valid = _valid_until(strat, sig, as_of)
    return {
        "strategy_id": strat.id,
        "timeframe": TIMEFRAME[strat.style],
        "instrument": {
            "exchange": "NSE",
            "symbol": sig.symbol,
            "segment": sig.segment.value,
            "sector": sector[:60] or "unknown",
        },
        "side": sig.side,
        "entry_type": sig.entry_type,
        "entry": str(sig.entry),
        "stop_loss": str(sig.stop),
        "targets": [{"price": str(p), "pct_qty": q} for p, q in sig.targets],
        "valid_until": valid.isoformat(),
        "atr": str(atr.quantize(D("0.01"))),
        "holding_days_max": sig.holding_days_max,
        "snapshot_ids": [snap],
        "as_of": as_of.isoformat(),
    }


def _valid_until(strat: Strategy, sig: Signal, as_of: datetime) -> datetime:
    d = as_of.astimezone(IST).date()
    if strat.timeframe == "1m":
        return datetime.combine(d, time(15, 0), IST).astimezone(UTC)
    days, cur = max(sig.valid_days, 1), d
    while days:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            days -= 1
    return datetime.combine(cur, time(15, 30), IST).astimezone(UTC)


@dataclass(frozen=True)
class OptionRow:
    token: str
    symbol: str
    strike: Decimal
    kind: str
    expiry: date
    lot: int


def option_rows(engine: Engine, und: str, expiry: date) -> dict[tuple[int, str], OptionRow]:
    i = mdb.Instrument
    with engine.connect() as c:
        rows = c.execute(
            select(i.token, i.symbol, i.strike, i.kind, i.expiry, i.lot_size).where(
                i.active,
                i.exchange == "NFO",
                i.underlying == und,
                i.kind.in_(("CE", "PE")),
                i.expiry == expiry,
            )
        ).all()
    out = {}
    for tok, sym, k, kind, exp, lot in rows:
        if k is None or exp is None:
            continue
        out[(int(k), str(kind))] = OptionRow(str(tok), str(sym), D(k), str(kind), exp, int(lot))
    return out


def listed_expiry(engine: Engine, und: str, on_or_after: date) -> date | None:
    i = mdb.Instrument
    with engine.connect() as c:
        return c.execute(
            select(i.expiry)
            .where(
                i.active,
                i.exchange == "NFO",
                i.underlying == und,
                i.kind == "CE",
                i.expiry >= on_or_after,
            )
            .order_by(i.expiry)
            .limit(1)
        ).scalar()


def option_candidate(
    strat: Strategy,
    sig: Signal,
    spot: Decimal,
    vix: Decimal,
    chain: Mapping[tuple[int, str], OptionRow],
    ltp: Mapping[str, Decimal],
    snap: str,
    as_of: datetime,
) -> dict[str, Any]:
    """Map an underlying-level signal to a tradable defined-risk option candidate.

    Single long leg: premium levels from the live LTP, with stop/target premiums scaled from the
    model value at the underlying stop/target (calibrated to the market price). Spreads/flies:
    net premium levels, max loss from the structure's width. Raises ValueError if any leg is not
    listed or has no price.
    """
    step = synth.STRIKE_STEP[sig.symbol]
    k0 = synth.atm(spot, step)
    legs = []
    for side, kind, off, ratio in sig.legs:
        row = chain.get((k0 + off * step, kind))
        if row is None or row.token not in ltp or ltp[row.token] <= 0:
            raise ValueError(f"option leg {k0 + off * step}{kind} not listed or no price")
        legs.append((side, row, ratio, ltp[row.token]))
    synth.check_defined_risk(sig.legs)
    first_buy = next(x for x in legs if x[0] == "buy")
    row0 = first_buy[1]
    years = synth.years_between(as_of, row0.expiry)
    iv = float(vix) / 100
    net = sum(((px * r if s == "buy" else -px * r) for s, _, r, px in legs), D(0))
    lmap = [(s, int(row.strike), row.kind, r) for s, row, r, _ in legs]
    if len(legs) == 1:
        model_now = synth.structure_value(lmap, spot, years, iv, k0, step)
        scale = net / model_now if model_now > 0 else D(1)
        at_stop = synth.structure_value(lmap, sig.stop, years, iv, k0, step) * scale
        at_tgt = synth.structure_value(lmap, sig.targets[-1][0], years, iv, k0, step) * scale
        entry = fx.tick(net)
        stop = fx.tick(max(min(at_stop, entry * D("0.7")), D("0.05")))
        tgt = fx.tick(max(at_tgt, entry * D("1.3")))
        side, max_loss = "buy", entry
    elif net > 0:  # debit spread
        width = max(abs(a[1].strike - b[1].strike) for a in legs for b in legs)
        entry, side, max_loss = fx.tick(net), "buy", fx.tick(net)
        stop, tgt = fx.tick(net * D("0.5")), fx.tick(min(net + (width - net) * D("0.7"), width))
    else:  # credit structure (iron fly): max loss = widest wing - credit
        credit = -net
        width = max(
            abs(a[1].strike - b[1].strike) for a in legs for b in legs if a[1].kind == b[1].kind
        )
        entry, side, max_loss = fx.tick(credit), "sell", fx.tick(width - credit)
        stop, tgt = fx.tick(credit * D("1.5")), fx.tick(credit * D("0.4"))
    if max_loss <= 0 or stop <= 0 or tgt <= 0 or entry <= 0:
        raise ValueError("structure has no defined positive risk")
    return {
        "strategy_id": strat.id,
        "timeframe": TIMEFRAME[strat.style],
        "instrument": {
            "exchange": "NSE",
            "symbol": sig.symbol,
            "segment": "options",
            "expiry": row0.expiry.isoformat(),
            "strike": str(row0.strike),
            "option_type": row0.kind,
            "lot_size": row0.lot,
            "sector": "index",
        },
        "side": side,
        "entry_type": "limit",
        "entry": str(entry),
        "stop_loss": str(stop),
        "targets": [{"price": str(tgt), "pct_qty": 100}],
        "valid_until": _valid_until(strat, sig, as_of).isoformat(),
        "atr": str((abs(sig.entry - sig.stop)).quantize(D("0.01"))),
        "max_loss_per_unit": str(max_loss),
        "holding_days_max": sig.holding_days_max,
        "legs": [
            {
                "side": s,
                "option_type": row.kind,
                "strike": str(row.strike),
                "ratio": r,
                "premium": str(px),
            }
            for s, row, r, px in legs
        ]
        if len(legs) > 1
        else [],
        "snapshot_ids": [snap],
        "as_of": as_of.isoformat(),
    }


def recommendation(
    strat: Strategy, sig: Signal, cand: dict[str, Any], run_id: str, regime: Mapping[str, Any]
) -> RecommendationIn:
    tech = tuple(r for r in sig.reasons if "fundamental" not in r and "news" not in r)
    fund = tuple(r for r in sig.reasons if "fundamental" in r)
    news = tuple(r for r in sig.reasons if "news" in r)
    long = cand["side"] == "buy"
    stop = cand["stop_loss"]
    return RecommendationIn.model_validate(
        {
            "run_id": run_id,
            "candidate": cand,
            "reasons": {
                "technical": [x[:200] for x in tech] or [f"{strat.id} rules met"],
                "fundamental": [x[:200] for x in fund],
                "news": [x[:200] for x in news],
            },
            "knowledge_used": list(KNOWLEDGE[strat.id]),
            "invalidation": {
                "text": f"exit if price closes {'below' if long else 'above'} the stop {stop}",
                "rule": f"{'CLOSE_BELOW' if long else 'CLOSE_ABOVE'}({stop})",
            },
            "votes": [
                {
                    "agent": "strategy-engine",
                    "bias": "bull" if _bullish(sig) else "bear",
                    "strength": "0.6",
                }
            ],
            "regime": {k: str(v)[:60] for k, v in regime.items() if not isinstance(v, dict)},
            "news_check": f"NEWS-CHECK ran for run {run_id} ({NEWS_SCOPE[strat.style]} scope)",
        }
    )


def _bullish(sig: Signal) -> bool:
    if not sig.legs:
        return sig.side == "buy"
    return sig.side == "buy" and not all(k == "PE" for _, k, _, _ in sig.legs)


# ── the run ────────────────────────────────────────────────────────────────────────────────────
def _quiet(fn: Any, *args: Any) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        fn(*args)


def prepare_run(s: Session, strat: Strategy, symbols: Sequence[str]) -> tuple[str, dict[str, Any]]:
    """New advisor run + regime snapshot + NEWS-CHECK snapshot (both required by submit)."""
    rid = store.new_run(s, f"strat-{strat.style}"[:20])
    _quiet(acli.cmd_regime, s, Namespace(run=rid))
    scope = NEWS_SCOPE[strat.style]
    _quiet(
        acli.cmd_news_check,
        s,
        Namespace(scope=scope, symbols=",".join(symbols[:40]), window_days=None, run=rid),
    )
    reg = store.latest_snapshot(s, "regime", rid)
    return rid, (reg.payload if reg else {})


def submit_signals(
    s: Session,
    strat: Strategy,
    sigs: Sequence[Signal],
    ctx: Context,
    run_id: str,
    regime: Mapping[str, Any],
    to_candidate: Any,
) -> ScanResult:
    res = ScanResult(strat.id, run_id, signals=len(sigs))
    snap = store.save_snapshot(
        s,
        kind="strategy_scan",
        source="strategies.live",
        as_of=ctx.asof,
        payload={"strategy": strat.id, "signals": [x.symbol for x in sigs][:50]},
        run_id=run_id,
    )
    cfg, rules = load_risk_config(), load_rules()
    for sig in sigs:
        try:
            cand = to_candidate(sig, snap)
            Candidate.model_validate(cand)
            rec = recommendation(strat, sig, cand, run_id, regime)
            out = store.submit(s, rec, cfg, rules, datetime.now(UTC), source="strategies.scan")
        except (ValueError, LookupError) as e:  # includes pydantic ValidationError, SubmitError
            res.errors.append(f"{sig.symbol}: {str(e)[:160]}")
            continue
        if out.get("accepted"):
            res.accepted.append(str(out.get("id") or out.get("recommendation_id") or sig.symbol))
        else:
            res.vetoed.append({"symbol": sig.symbol, "reasons": out.get("reasons", [])})
    return res


def daily_context(data: Dataset, strat: Strategy, today: date) -> Context:
    bars = {k: data.upto(k, today) for k in data.daily}
    index = {k: data.upto(k, today) for k in data.index}
    asof = datetime.now(UTC)
    return Context(
        asof,
        today,
        bars,
        index,
        data.fundamentals_on(today) if "fundamentals" in strat.needs else {},
        (),
        lambda _s: (),
        data.sectors,
    )


RETRY_WAITS_S = (10, 20, 40, 60)  # the broker throttles price requests in market hours
MAX_WAIT_S = 480  # for one whole scan: after that a missing symbol is left out, and counted
BUSY = frozenset({"rate_limited", "timeout", "http_403", "http_429", "http_502", "http_503"})


async def patient[T](
    call: Callable[[], Awaitable[T]],
    cache: dict[str, Any],
    sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
    max_wait: float = MAX_WAIT_S,
) -> T | None:
    """Run one broker request; when the broker is busy, wait and ask again. None = gave up."""
    for wait in (*RETRY_WAITS_S, None):
        try:
            return await call()
        except SmartApiError as e:
            if e.kind not in BUSY:
                raise
            if wait is None or cache.get("waited", 0) + wait > max_wait:
                return None
            cache["waited"] = cache.get("waited", 0) + wait
            await sleep(wait)
    return None


async def intraday_inputs(
    client: Any,
    engine: Engine,
    names: Sequence[str],
    today: date,
    decide: datetime,
    want_minutes: Any,
    cache: dict[str, Any] | None = None,
) -> tuple[dict[str, Decimal], dict[str, list[Bar]]]:
    """Opening prices for ``names`` (FULL quotes, 50 per call) and today's 1m bars (up to
    ``decide``) for the names ``want_minutes(opens)`` picks. ``cache``: prices already fetched in
    this scan; the broker throttles in market hours, so no symbol is asked for twice."""
    cache = {} if cache is None else cache
    opens: dict[str, Decimal] = cache.setdefault("opens", {})
    raw: dict[str, list[Bar]] = cache.setdefault("minutes", {})
    upto: datetime = max(decide, datetime.now(UTC).replace(second=0, microsecond=0))
    names = [n for n in names if n not in opens]
    jobs = {j.name: j for j in bulk.universe(engine)}
    by_ex: dict[str, list[tuple[str, str]]] = {}
    for n in names:
        if n in jobs:
            by_ex.setdefault(jobs[n].exchange, []).append((n, jobs[n].token))
    for ex, pairs in by_ex.items():
        for i in range(0, len(pairs), QUOTE_BATCH):
            chunk = pairs[i : i + QUOTE_BATCH]
            want = {ex: [t for _, t in chunk]}
            qs = await patient(partial(client.quotes, "FULL", want), cache)
            if qs is None:
                raise SmartApiError("rate_limited")  # without opening prices there is no scan
            tok2name = {t: n for n, t in chunk}
            for q in qs:
                if q.open and q.open > 0 and q.symbolToken in tok2name:
                    opens[tok2name[q.symbolToken]] = q.open
    minutes: dict[str, list[Bar]] = {}
    start = datetime.combine(today, time(9, 15), IST).astimezone(UTC)
    for n in want_minutes(opens):
        j = jobs.get(n)
        if j is None:
            continue
        if n not in raw:
            ask = partial(client.candles, j.exchange, j.token, "ONE_MINUTE", start, upto)
            cs = await patient(ask, cache)
            if cs is None:
                cache.setdefault("missing", set()).add(n)
                continue
            raw[n] = [Bar(c.ts, c.open, c.high, c.low, c.close, int(c.volume)) for c in cs]
        minutes[n] = [b for b in raw[n] if b.ts < decide]
    return opens, minutes


def intraday_context(
    data: Dataset,
    strat: Strategy,
    today: date,
    decide: datetime,
    opens: Mapping[str, Decimal],
    minutes: Mapping[str, Sequence[Bar]],
    news: Sequence[Mapping[str, Any]],
) -> Context:
    yday = today - timedelta(days=1)
    return Context(
        decide,
        today,
        {k: data.upto(k, yday) for k in data.daily},
        {k: data.upto(k, yday) for k in data.index},
        data.fundamentals_on(today) if "fundamentals" in strat.needs else {},
        news,
        lambda sym: minutes.get(sym, ()),
        data.sectors,
        lambda sym: opens.get(sym),
        "require",
        "live" if news else "proxy",
    )


def run_async(coro: Any) -> Any:
    return asyncio.run(coro)


IMPACT_LEVEL = {"high": 3, "medium": 2, "low": 1}


def recent_company_news(engine: Engine, since: datetime) -> list[dict[str, Any]]:
    """Company-tagged news items since ``since`` (from our news service), impact as 1-3."""
    from retcom_market.news import db as ndb

    i = ndb.Item
    with engine.connect() as c:
        rows = c.execute(
            select(i.published_at, i.symbols, i.impact, i.title).where(
                i.published_at >= since, i.duplicate_of.is_(None)
            )
        ).all()
    return [
        {
            "published_at": at,
            "symbols": [str(x).upper() for x in (syms or [])],
            "impact": IMPACT_LEVEL.get(str(imp), 0),
            "title": str(title)[:120],
        }
        for at, syms, imp, title in rows
        if syms
    ]
