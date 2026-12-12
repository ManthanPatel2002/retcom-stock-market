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
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.advisor.rules import load_rules
from retcom_market.md import bulk, quality
from retcom_market.md.settings import MdSettings
from retcom_market.strategies import data as sdata
from retcom_market.strategies import engine, evaluate
from retcom_market.strategies.base import check_params
from retcom_market.strategies.livesource import live_context as _live_context
from retcom_market.strategies.livesource import lots as _lots
from retcom_market.strategies.livesource import to_candidate as _to_candidate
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
    out: dict[str, Any] = {
        "schema_version": sdata.FUND_SCHEMA,
        "source": "yahoo",
        "rows": {},
        "failed": {},
    }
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
    kept = sdata.archive_fundamentals(path)  # old backtests name the file they read by hash
    if kept:
        print(f"fundamentals-history: previous file kept as {kept.name}")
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
        legacy_zero=a.fund_legacy_zero,
        fundamentals_max_age_days=a.fund_max_age_days,
        jobs=sdata.universe_file(Path(a.universe_file)) if a.universe_file else None,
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
    rep["lineage"] = evaluate.lineage(
        strat.id,
        params,
        cov,
        technical_only=bool(a.technical_only),
        data=data,
        strategy=strat,
        window={"start": start, "end": end, "warm_up_start": sdata.warm_start(start)},
        trades=trades,
        sim_rules=rules.sim,
    )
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
    data = sdata.build(
        eng,
        MdSettings().data_dir(),
        today,
        today,
        lots=_lots(eng),
        legacy_zero=sdata.LIVE_LEGACY_ZERO,
    )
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


def _params(kv: Sequence[str]) -> dict[str, Any]:
    from decimal import Decimal

    out = {}
    for x in kv:
        k, _, v = x.partition("=")
        out[k] = Decimal(v)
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


def cmd_data_audit(a: argparse.Namespace) -> int:
    """Read-only: checks every series and prints the summary; the full report goes to --out."""
    root = Path(a.root) if a.root else MdSettings().data_dir() / "hist"
    intervals = ("ONE_DAY", "ONE_MINUTE") if a.interval == "all" else (a.interval,)
    rep = quality.audit(root, datetime.now(UTC), intervals)
    if a.out:
        Path(a.out).write_text(json.dumps(rep, indent=1, sort_keys=True, default=str) + "\n")
    head = {k: v for k, v in rep.items() if k != "series"}
    print(json.dumps(head, indent=2, default=str))
    return 0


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
    b.add_argument(
        "--fund-legacy-zero",
        choices=["as_reported", "missing"],
        default="as_reported",
        help="pre-C file: read a 0 debt/interest as reported (default) or as not reported",
    )
    b.add_argument(
        "--fund-max-age-days",
        type=int,
        default=None,
        help="ignore a fundamentals row older than this many days (default: no cut-off)",
    )
    b.add_argument(
        "--universe-file",
        default="",
        help="replay the universe recorded in an earlier report (lineage.universe.members)",
    )
    fa = sub.add_parser("fundamentals-audit", help="read-only FD-3 report on the history file")
    fa.add_argument("--file", default="", help="default: the md data dir history file")
    da = sub.add_parser("data-audit", help="read-only bar quality report on the Parquet store")
    da.add_argument("--root", default="", help="default: the md data dir hist/ folder")
    da.add_argument("--interval", choices=["ONE_DAY", "ONE_MINUTE", "all"], default="ONE_DAY")
    da.add_argument("--out", default="", help="write the full JSON report to this file")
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
    if a.cmd == "fundamentals-audit":
        path = Path(a.file) if a.file else MdSettings().data_dir() / sdata.FUND_FILE
        today = datetime.now(UTC).date()
        rep = sdata.audit_fundamentals(path, today)
        rep["freshness"] = sdata.freshness_audit(path, today)
        print(json.dumps(rep, indent=2, default=str))
        return 0
    if a.cmd == "data-audit":
        return cmd_data_audit(a)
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
