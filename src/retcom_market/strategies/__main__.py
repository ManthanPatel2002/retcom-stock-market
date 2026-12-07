"""Strategy library CLI (research only; never places anything anywhere).

  python -m retcom_market.strategies list
  python -m retcom_market.strategies fundamentals-history   # Yahoo -> data/fundamentals_hist.json
  python -m retcom_market.strategies backtest --id swing_ft [--start 2010-01-01 --end 2024-11-29]
        [--walk-forward] [--technical-only] [--no-save]

Reports are saved to ``advisor.strategy_backtests`` for the Paper Trading UI. Research stops
before the locked holdout (2024-12-01); ``end`` is clamped to the day before it.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.advisor.rules import load_rules
from retcom_market.md import bulk
from retcom_market.md.settings import MdSettings
from retcom_market.strategies import data as sdata
from retcom_market.strategies import engine, evaluate
from retcom_market.strategies.base import check_params
from retcom_market.strategies.templates import REGISTRY

log = logging.getLogger(__name__)
LAST_RESEARCH_DAY = engine.HOLDOUT_START - timedelta(days=1)
# Walk-forward shapes per style: (train days, test days, purge days ≥ max holding period)
WF = {
    "swing": (3 * 365, 365, 30),
    "long_term": (5 * 365, 2 * 365, 370),
    "intraday": (2 * 365, 180, 1),
    "options_intraday": (2 * 365, 180, 1),
    "options_weekly": (3 * 365, 365, 10),
}
DEFAULT_START = {
    "swing": date(2008, 1, 1),
    "long_term": date(2006, 1, 1),
    "intraday": date(2017, 6, 1),
    "options_intraday": date(2015, 6, 1),
    "options_weekly": date(2012, 1, 1),
}


def _db_url() -> str:
    url = MdSettings().database_url
    if url is None:
        raise SystemExit("DATABASE_URL is not set (stock-market/.env)")
    return url.get_secret_value()


def _engine() -> Any:
    return create_engine(_db_url(), pool_pre_ping=True)


def cmd_list() -> int:
    for s in REGISTRY.values():
        ps = ", ".join(f"{p.name}={p.default} [{p.lo}..{p.hi}]" for p in s.params)
        print(f"{s.id:18} {s.style:17} {s.timeframe}  {ps}")
    return 0


def cmd_fundamentals_history(symbols: Sequence[str] | None, pause: float) -> int:
    from retcom_market.advisor.data import fundamentals_yahoo as fy

    eng = _engine()
    syms = list(symbols or [j.name for j in bulk.fo_stock_jobs(eng)])
    out: dict[str, Any] = {"source": "yahoo", "rows": {}, "failed": {}}
    for i, sym in enumerate(syms):
        if i and pause:
            time.sleep(pause)
        try:
            inc, bs, cf, _info, dates = fy.yahoo_loader(sym)
            rows = fy.history_rows(sym, inc, bs, cf, dates)
            if rows:
                out["rows"][sym] = rows
            else:
                out["failed"][sym] = "no complete annual column"
        except Exception as e:  # one bad symbol never stops the run
            out["failed"][sym] = f"download_failed:{type(e).__name__}"
    out["fetched_at"] = datetime.now(UTC).isoformat()
    path = MdSettings().data_dir() / sdata.FUND_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)
    print(f"fundamentals-history: {len(out['rows'])} symbols, {len(out['failed'])} failed → {path}")
    return 0


def cmd_backtest(a: argparse.Namespace) -> int:
    strat = REGISTRY[a.id]
    start = date.fromisoformat(a.start) if a.start else DEFAULT_START[strat.style]
    end = min(date.fromisoformat(a.end) if a.end else LAST_RESEARCH_DAY, LAST_RESEARCH_DAY)
    eng = _engine()
    lots = _lots(eng)
    t0 = time.time()
    data = sdata.build(
        eng,
        MdSettings().data_dir(),
        start,
        end,
        with_minute=strat.timeframe == "1m",
        fundamentals_mode="ignore" if a.technical_only else "require",
        lots=lots,
    )
    if "NIFTY" not in data.index:
        print("no NIFTY history yet: run `python -m retcom_market.md bulk` first", file=sys.stderr)
        return 2
    rules = load_rules()
    cov = sdata.coverage(data)
    if a.walk_forward:
        tr, te, pu = WF[strat.style]
        wf = evaluate.walk_forward(strat, data, rules, start, end, tr, te, pu)
        rep = evaluate.report(wf.oos_trades, strat.style, wf.n_variants, wf.pbo)
        rep["walk_forward"] = {
            "windows": wf.windows,
            "n_variants": wf.n_variants,
            "is_expectancy_r": wf.is_expectancy,
            "oos_expectancy_r": wf.oos_expectancy,
            "wfe": wf.wfe,
            "pbo": wf.pbo,
            "chosen_params": wf.chosen,
        }
        params: dict[str, str] = wf.chosen
        trades = wf.oos_trades
        kind = "walk_forward"
    else:
        r = engine.run(strat, data, rules, start, end, _params(a.param))
        rep = evaluate.report(r.trades, strat.style)
        rep["signals"], rep["expired"], rep["skipped_busy"] = r.signals, r.expired, r.skipped_busy
        params = {k: str(v) for k, v in r.params.items()}
        trades = r.trades
        kind = "backtest"
    rep["coverage"] = cov
    rep["technical_only"] = bool(a.technical_only)
    rep["recent_trades"] = [t.as_dict() for t in trades[-200:]]
    rep["seconds"] = round(time.time() - t0, 1)
    _print(strat.id, kind, start, end, rep)
    if not a.no_save:
        _save(strat.id, kind, start, end, params, rep, trades)
    return 0


MAX_LIVE_SIGNALS = 5


def cmd_scan(a: argparse.Namespace) -> int:
    """Run templates on today's data and submit their ideas as advisor recommendations."""
    from zoneinfo import ZoneInfo

    from retcom_market.advisor import store
    from retcom_market.strategies import live

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    if today.weekday() >= 5 and not a.force:
        print(json.dumps({"skipped": "weekend"}))
        return 0
    want_1m = a.when == "intraday"
    strats = [
        s
        for s in REGISTRY.values()
        if (a.id in ("all", s.id)) and ((s.timeframe == "1m") == want_1m)
    ]
    eng = _engine()
    data = sdata.build(eng, MdSettings().data_dir(), today, today, lots=_lots(eng))
    summary: list[dict[str, Any]] = []
    with store.session_scope() as s:
        for strat in strats:
            params, src = live.active_params(s, strat)
            try:
                ctx, extra = _live_context(eng, data, strat, today, params)
            except Exception as e:  # data problems are reported, never crash the other templates
                summary.append({"strategy": strat.id, "error": f"data: {type(e).__name__}"})
                log.warning("live data for %s failed: %s", strat.id, e)
                continue
            if ctx is None:
                summary.append({"strategy": strat.id, "skipped": extra.get("why", "")})
                continue
            sigs = strat.signals(ctx, params)[:MAX_LIVE_SIGNALS]
            rid, regime = live.prepare_run(s, strat, [x.symbol for x in sigs])
            res = live.submit_signals(
                s, strat, sigs, ctx, rid, regime, _to_candidate(eng, data, strat, ctx, extra)
            )
            store.finish_run(s, rid, "ok", f"{strat.id}: {len(res.accepted)} accepted")
            summary.append(
                {
                    "strategy": strat.id,
                    "params_from": src,
                    "run_id": rid,
                    "signals": res.signals,
                    "accepted": len(res.accepted),
                    "vetoed": res.vetoed,
                    "errors": res.errors,
                }
            )
    print(json.dumps({"day": today.isoformat(), "when": a.when, "results": summary}, default=str))
    return 0


def _live_context(
    eng: Any, data: Any, strat: Any, today: date, params: dict[str, Any]
) -> tuple[Any, dict[str, Any]]:
    from zoneinfo import ZoneInfo

    from retcom_market.md.__main__ import _client
    from retcom_market.md.settings import get_settings
    from retcom_market.strategies import live

    ist = ZoneInfo("Asia/Kolkata")
    nifty = data.index.get("NIFTY", ())
    last = engine.ist_day(nifty[-1]) if nifty else None
    if strat.timeframe == "1d":
        if last != today:
            return None, {"why": f"daily bars end {last}, not {today}: run md bulk first"}
        return live.daily_context(data, strat, today), {}
    decide = datetime.combine(today, strat.decide_at, ist).astimezone(UTC)
    if datetime.now(UTC) < decide:
        return None, {"why": f"too early: decides at {strat.decide_at} IST"}
    if last is None or (today - last).days > 4:
        return None, {"why": f"daily bars end {last}: history stale"}

    def want(opens: dict[str, Any]) -> list[str]:
        if strat.style == "options_intraday":
            return ["NIFTY"]
        gap = params.get("gap_min", 0)
        out = []
        for sym, op in opens.items():
            prev = data.daily.get(sym)
            if prev and abs((op / prev[-1].close - 1) * 100) >= gap:
                out.append(sym)
        return out[:25]

    async def fetch() -> Any:
        c = _client(get_settings())
        try:
            await c.login()
            names = ["NIFTY"] if strat.style == "options_intraday" else list(data.daily)
            return await live.intraday_inputs(c, eng, names, today, decide, want)
        finally:
            await c.close()

    opens, minutes = live.run_async(fetch())
    news = (
        live.recent_company_news(eng, decide - timedelta(hours=18)) if "news" in strat.needs else []
    )
    ctx = live.intraday_context(data, strat, today, decide, opens, minutes, news)
    return ctx, {"minutes": minutes}


def _to_candidate(eng: Any, data: Any, strat: Any, ctx: Any, extra: dict[str, Any]) -> Any:
    from retcom_market.strategies import live, synth

    if not strat.needs & {"options"}:

        def eq(sig: Any, snap: str) -> dict[str, Any]:
            return live.equity_candidate(
                strat,
                sig,
                ctx.bars.get(sig.symbol, ()),
                snap,
                ctx.asof,
                ctx.sectors.get(sig.symbol, ""),
            )

        return eq

    def opt(sig: Any, snap: str) -> dict[str, Any]:
        from retcom_market.md.__main__ import _client
        from retcom_market.md.settings import get_settings

        m = extra.get("minutes", {}).get(sig.symbol)
        spot = m[-1].close if m else ctx.index[sig.symbol][-1].close
        vix = ctx.index["INDIAVIX"][-1].close
        base = ctx.day + timedelta(days=1) if strat.timeframe == "1d" else ctx.day
        exp = live.listed_expiry(eng, sig.symbol, synth.weekly_expiry(base) - timedelta(days=2))
        if exp is None:
            raise ValueError("no listed expiry")
        chain = live.option_rows(eng, sig.symbol, exp)
        step = synth.STRIKE_STEP[sig.symbol]
        k0 = synth.atm(spot, step)
        toks = [
            chain[(k0 + off * step, kind)].token
            for _, kind, off, _ in sig.legs
            if (k0 + off * step, kind) in chain
        ]

        async def q() -> dict[str, Any]:
            c = _client(get_settings())
            try:
                await c.login()
                qs = await c.quotes("FULL", {"NFO": toks})
                return {x.symbolToken: x.ltp for x in qs}
            finally:
                await c.close()

        ltp = live.run_async(q()) if toks else {}
        return live.option_candidate(strat, sig, spot, vix, chain, ltp, snap, ctx.asof)

    return opt


def _params(kv: Sequence[str]) -> dict[str, Any]:
    from decimal import Decimal

    out = {}
    for x in kv:
        k, _, v = x.partition("=")
        out[k] = Decimal(v)
    return out


def _lots(eng: Any) -> dict[str, int]:
    """Current option lot sizes from the instrument master ([Changes often]; used for ₹ only)."""
    from sqlalchemy import select

    from retcom_market.md import db as mdb

    i = mdb.Instrument
    out: dict[str, int] = {}
    with eng.connect() as c:
        rows = c.execute(
            select(i.underlying, i.lot_size).where(
                i.active, i.kind.in_(("CE", "PE")), i.exchange == "NFO", i.is_index_underlying
            )
        ).all()
    for u, lot in rows:
        out.setdefault(str(u), int(lot))
    return out


def _print(sid: str, kind: str, start: date, end: date, rep: dict[str, Any]) -> None:
    g = rep["gates"]
    print(
        f"{sid} {kind} {start}..{end}: trades {rep['trades']}, win rate {g.get('win_rate')} "
        f"CI {g.get('win_rate_ci95')}, expectancy {rep['expectancy_r']}R, "
        f"PF {rep['profit_factor']}, "
        f"maxDD {rep['max_dd']}, net ₹{rep['net_inr']}, synthetic={rep['synthetic']}, "
        f"gates {'passed' if g.get('passed') else 'not passed'}, {rep['seconds']}s"
    )


def _save(
    sid: str,
    kind: str,
    start: date,
    end: date,
    params: dict[str, str],
    rep: dict[str, Any],
    trades: Sequence[engine.TradeRecord],
) -> None:
    eng = adb.make_engine(_db_url())
    with Session(eng) as s, s.begin():
        s.add(
            adb.StrategyBacktest(
                id=f"bt-{datetime.now(UTC):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}",
                strategy_id=sid,
                kind=kind,
                start_day=start,
                end_day=end,
                params=params,
                synthetic=bool(rep["synthetic"]),
                trades=len(trades),
                report=json.loads(json.dumps(rep, default=str)),
            )
        )


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="retcom_market.strategies")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    fh = sub.add_parser("fundamentals-history")
    fh.add_argument("--symbols", default="")
    fh.add_argument("--pause", type=float, default=1.0)
    b = sub.add_parser("backtest")
    b.add_argument("--id", required=True, choices=sorted(REGISTRY))
    b.add_argument("--start", default="")
    b.add_argument("--end", default="")
    b.add_argument("--walk-forward", action="store_true")
    b.add_argument("--technical-only", action="store_true", help="skip the fundamental filter")
    b.add_argument("--param", action="append", default=[], help="name=value (repeatable)")
    b.add_argument("--no-save", action="store_true")
    sc = sub.add_parser("scan", help="run templates live; submit ideas as recommendations")
    sc.add_argument("--id", default="all", choices=["all", *sorted(REGISTRY)])
    sc.add_argument("--when", required=True, choices=["eod", "intraday"])
    sc.add_argument("--force", action="store_true", help="run on a weekend (testing)")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    if a.cmd == "list":
        return cmd_list()
    if a.cmd == "scan":
        return cmd_scan(a)
    if a.cmd == "fundamentals-history":
        syms = [x.strip().upper() for x in a.symbols.split(",") if x.strip()]
        if any(not x.replace("&", "").replace("-", "").isalnum() for x in syms):
            p.error("bad symbol")
        return cmd_fundamentals_history(syms or None, a.pause)
    for d in (a.start, a.end):
        if d:
            try:
                date.fromisoformat(d)
            except ValueError:
                p.error("dates must be YYYY-MM-DD")
    try:
        check_params(REGISTRY[a.id], _params(a.param))
    except (ValueError, ArithmeticError) as e:
        p.error(f"bad --param: {e}")
    return cmd_backtest(a)


if __name__ == "__main__":
    raise SystemExit(main())
