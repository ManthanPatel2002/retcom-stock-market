"""Strategy library CLI (research only; never places anything anywhere).

  python -m retcom_market.strategies list
  python -m retcom_market.strategies fundamentals-history   # Yahoo -> data/fundamentals_hist.json
  python -m retcom_market.strategies backtest --id swing_ft [--start 2021-01-01 --end 2024-11-29]
        [--walk-forward] [--technical-only] [--no-save]

Reports are saved to ``advisor.strategy_backtests`` for the Paper Trading UI. Research stops
before the locked holdout (2024-12-01); ``end`` is clamped to the day before it.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import logging
import sys
import time
import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.advisor.paper import LiquidityCap
from retcom_market.advisor.rules import load_rules
from retcom_market.backtest.walkforward import windows
from retcom_market.md import bulk, quality
from retcom_market.md.registry import Registry
from retcom_market.md.settings import MdSettings
from retcom_market.safety import require_paper
from retcom_market.strategies import checkpoint as ckpt
from retcom_market.strategies import data as sdata
from retcom_market.strategies import engine, evaluate, universe
from retcom_market.strategies.base import Strategy, check_params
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
# First day with sourced trading costs (sim/defaults/paper_rules.toml). Earlier results would rest
# on invented costs, so no backtest starts before it (owner's decision, 2026-12-30).
COSTS_FROM = date(2020, 7, 1)
DATA_FROM = {
    "swing": date(2008, 1, 1),
    "long_term": date(2006, 1, 1),
    "intraday": date(2017, 6, 1),
    "options_intraday": date(2015, 6, 1),
    "options_weekly": date(2012, 1, 1),
}
DEFAULT_START = {style: max(day, COSTS_FROM) for style, day in DATA_FROM.items()}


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


def cmd_fundamentals_history(
    symbols: Sequence[str] | None, pause: float, stage_only: bool = False
) -> int:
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
    if stage_only:  # Milestone E: review with `fundamentals-refresh compare`, then promote
        from retcom_market.fundamentals import refresh

        try:
            staged = refresh.stage(path, out, today=datetime.now(UTC).date())
        except refresh.RefreshError as e:
            print(f"fundamentals-history: not staged: {e}", file=sys.stderr)
            return 2
        print(f"fundamentals-history: staged {staged.name} (live file unchanged)")
        return 0
    kept = sdata.archive_fundamentals(path)  # old backtests name the file they read by hash
    if kept:
        print(f"fundamentals-history: previous file kept as {kept.name}")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)
    print(f"fundamentals-history: {len(out['rows'])} symbols, {len(out['failed'])} failed → {path}")
    return 0


def cmd_backtest(a: argparse.Namespace) -> int:
    """``--offline``: no database at all (needs a recorded or point-in-time universe; no option
    strategies, whose lot sizes come from the instrument master; nothing is saved).
    ``--snapshot``: bars are read from that dataset snapshot (md/registry.py checkout)."""
    strat = REGISTRY[a.id]
    if a.offline and not (a.universe_file or a.universe_history):
        print("--offline needs --universe-file or --universe-history", file=sys.stderr)
        return 2
    if a.offline and "options" in strat.needs:
        print("--offline: option strategies need lot sizes from the database", file=sys.stderr)
        return 2
    history = universe.load(Path(a.universe_history)) if a.universe_history else None
    with contextlib.ExitStack() as stack:
        bars_root, snap = None, None
        if a.snapshot:
            reg = Registry(MdSettings().data_dir() / "hist")
            man = reg.load(a.snapshot)
            bars_root = stack.enter_context(reg.view(man["id"]))
            snap = {"id": man["id"], "files": man["summary"]["files"]}
        return _backtest(a, strat, history, bars_root, snap)


def _checkpoint(
    a: argparse.Namespace,
    strat: Strategy,
    data: Any,
    rules: Any,
    start: date,
    end: date,
    sizes: tuple[int, int, int],
    ex: Any,
    snap: dict[str, Any] | None,
) -> ckpt.Checkpoint | None:
    """``--resume``: per-window checkpoint under ``<data_dir>/backtests/checkpoints``. Minute
    strategies need ``--snapshot`` (the key cannot fingerprint lazily loaded minute bars)."""
    if not a.resume:
        return None
    if strat.timeframe == "1m" and snap is None:
        print("--resume: minute strategies need --snapshot; running without", file=sys.stderr)
        return None
    fp = ckpt.data_fingerprint(data) + (f"|snapshot:{snap['id']}" if snap else "")
    key = ckpt.run_key(
        strat.id,
        evaluate.grid(strat),
        start,
        end,
        sizes,
        ex.describe(),
        rules.model_dump_json(),
        fp,
    )
    return ckpt.Checkpoint(MdSettings().data_dir() / "backtests" / "checkpoints", key, strat.id)


def _backtest(
    a: argparse.Namespace,
    strat: Strategy,
    history: universe.UniverseHistory | None,
    bars_root: Path | None,
    snap: dict[str, Any] | None,
) -> int:
    start = date.fromisoformat(a.start) if a.start else DEFAULT_START[strat.style]
    end = min(date.fromisoformat(a.end) if a.end else LAST_RESEARCH_DAY, LAST_RESEARCH_DAY)
    if a.walk_forward:
        train, test, purge = WF[strat.style]
        if not windows(start, end, train, test, purge_days=purge):
            print(
                f"{strat.id}: no walk-forward test possible: {start} to {end} is shorter than one "
                f"training and test period ({train + purge + test} days)"
            )
            return 1
    eng = None if a.offline else _engine()
    lots = {} if eng is None else _lots(eng)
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
        history=history,
        bars_root=bars_root,
    )
    if "NIFTY" not in data.index:
        print("no NIFTY history yet: run `python -m retcom_market.md bulk` first", file=sys.stderr)
        return 2
    rules = load_rules()
    cov = sdata.coverage(data)
    ex = _execution(a)
    liquidity: dict[str, int] = {}
    if a.liquidity_sensitivity:
        rep_s = evaluate.liquidity_sensitivity(
            strat, data, rules, start, end, _params(a.param), ex, SENSITIVITY_CAPS
        )
        print(json.dumps({"liquidity_sensitivity": rep_s}, indent=1, default=str))
        return 0
    if a.walk_forward:
        tr, te, pu = WF[strat.style]
        cp = _checkpoint(a, strat, data, rules, start, end, (tr, te, pu), ex, snap)
        wf = evaluate.walk_forward(
            strat, data, rules, start, end, tr, te, pu, execution=ex, checkpoint=cp
        )
        rep = evaluate.report(wf.oos_trades, strat.style, wf.n_variants, wf.pbo)
        rep["walk_forward"] = {
            "windows": wf.windows,
            "n_variants": wf.n_variants,
            "is_expectancy_r": wf.is_expectancy,
            "oos_expectancy_r": wf.oos_expectancy,
            "wfe": wf.wfe,
            "resumed_windows": wf.resumed_windows,
            "pbo": wf.pbo,
            "chosen_params": wf.chosen,
        }
        params: dict[str, str] = wf.chosen
        trades = wf.oos_trades
        kind = "walk_forward"
    else:
        r = engine.run(strat, data, rules, start, end, _params(a.param), execution=ex)
        liquidity = r.liquidity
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
        snapshot=snap,
        execution=ex,
        liquidity=liquidity,
    )
    rep["technical_only"] = bool(a.technical_only)
    rep["recent_trades"] = [t.as_dict() for t in trades[-200:]]
    rep["seconds"] = round(time.time() - t0, 1)
    _print(strat.id, kind, start, end, rep)
    if not a.no_save and not a.offline:
        _save(strat.id, kind, start, end, params, rep, trades)
    return 0


SENSITIVITY_CAPS = (None, Decimal("0.10"), Decimal("0.05"), Decimal("0.01"))


def _execution(a: argparse.Namespace) -> engine.Execution:
    cap = (
        LiquidityCap(Decimal(a.max_participation), a.on_short, a.missing_volume)
        if a.max_participation
        else None
    )
    value = Decimal(a.position_value) if a.position_value else None
    return engine.Execution(cap=cap, position_value=value)


def cmd_fundamentals_refresh(a: argparse.Namespace) -> int:
    """Review and promote a staged fundamentals download (fundamentals/refresh.py)."""
    from retcom_market.fundamentals import refresh

    live = Path(a.live) if a.live else MdSettings().data_dir() / sdata.FUND_FILE
    try:
        if a.action == "compare":
            strats = [s.id for s in REGISTRY.values() if "fundamentals" in s.needs]
            rep = refresh.compare(
                live, Path(a.staged), strategies=strats, today=datetime.now(UTC).date()
            )
        else:
            rep = refresh.promote(
                live, Path(a.staged), confirm_sha256=a.confirm_sha256, now=datetime.now(UTC)
            )
    except (refresh.RefreshError, OSError, ValueError) as e:
        print(f"fundamentals-refresh {a.action}: {e}", file=sys.stderr)
        return 2
    print(json.dumps(rep, indent=1, default=str))
    return 0 if rep.get("valid", True) else 1


def cmd_universe(a: argparse.Namespace) -> int:
    """Point-in-time universe files (strategies/universe.py): import a CSV you prepared from
    official lists, or check a file. Local files only."""
    try:
        if a.action == "import-csv":
            h = universe.import_csv(
                Path(a.csv).read_text(encoding="utf-8"),
                name=a.name,
                covers_from=date.fromisoformat(a.covers_from),
                covers_to=date.fromisoformat(a.covers_to),
                source=a.source,
            )
            digest = universe.save(h, Path(a.out), datetime.now(UTC).isoformat())
        else:
            h = universe.load(Path(a.file))
            digest = h.digest()
    except (universe.UniverseError, ValueError, OSError) as e:
        print(f"universe {a.action}: {e}", file=sys.stderr)
        return 2
    print(
        json.dumps(
            {
                "name": h.name,
                "sha256": digest,
                "covers": [h.covers_from.isoformat(), h.covers_to.isoformat()],
                "intervals": len(h.members),
                "instruments": len(h.instruments()),
            },
            indent=1,
        )
    )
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
        for plan in live.scan_plan(s, strats):
            strat = plan.strategy
            if plan.params is None:  # B-01: not a trading lifecycle version → never scanned
                summary.append({"strategy": strat.id, "skipped": plan.why})
                continue
            params, src = plan.params, plan.source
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
    require_paper()  # TRADING_MODE=paper or refuse to start (retcom_market/safety.py)
    p = argparse.ArgumentParser(prog="retcom_market.strategies")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    fh = sub.add_parser("fundamentals-history")
    fh.add_argument("--symbols", default="")
    fh.add_argument("--pause", type=float, default=1.0)
    fh.add_argument(
        "--stage",
        action="store_true",
        help="write a staged file for review instead of replacing the live one",
    )
    fr = sub.add_parser("fundamentals-refresh", help="compare / promote a staged download")
    fra = fr.add_subparsers(dest="action", required=True)
    frc = fra.add_parser("compare")
    frc.add_argument("staged")
    frc.add_argument("--live", default="")
    frp = fra.add_parser("promote")
    frp.add_argument("staged")
    frp.add_argument("--confirm-sha256", required=True, help="the staged sha256 from compare")
    frp.add_argument("--live", default="")
    b = sub.add_parser("backtest")
    b.add_argument("--id", required=True, choices=sorted(REGISTRY))
    b.add_argument("--start", default="")
    b.add_argument("--end", default="")
    b.add_argument("--walk-forward", action="store_true")
    b.add_argument("--technical-only", action="store_true", help="skip the fundamental filter")
    b.add_argument("--param", action="append", default=[], help="name=value (repeatable)")
    b.add_argument("--no-save", action="store_true")
    b.add_argument(
        "--resume",
        action="store_true",
        help="walk-forward: checkpoint each window and skip finished ones on a rerun",
    )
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
    b.add_argument(
        "--universe-history", default="", help="point-in-time universe (universe-history.v1)"
    )
    b.add_argument("--snapshot", default="", help="read bars from this dataset snapshot id")
    b.add_argument("--offline", action="store_true", help="no database; nothing is saved")
    b.add_argument(
        "--max-participation",
        default="",
        help="fill at most this share of each bar's volume, e.g. 0.05 (default: no cap)",
    )
    b.add_argument("--on-short", choices=["partial", "reject"], default="partial")
    b.add_argument("--missing-volume", choices=["reject", "ignore"], default="reject")
    b.add_argument(
        "--position-value", default="", help="rupees per trade (default: fixed 100 units)"
    )
    b.add_argument(
        "--liquidity-sensitivity",
        action="store_true",
        help="compare no cap, 10%%, 5%% and 1%% participation (prints; nothing saved)",
    )
    un = sub.add_parser("universe", help="point-in-time universe files: import-csv / check")
    una = un.add_subparsers(dest="action", required=True)
    ic = una.add_parser("import-csv")
    ic.add_argument("csv")
    ic.add_argument("--name", required=True)
    ic.add_argument("--covers-from", required=True)
    ic.add_argument("--covers-to", required=True)
    ic.add_argument("--source", required=True, help="where the lists came from (cited)")
    ic.add_argument("--out", required=True)
    una.add_parser("check").add_argument("file")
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
    if a.cmd == "universe":
        return cmd_universe(a)
    if a.cmd == "fundamentals-history":
        syms = [x.strip().upper() for x in a.symbols.split(",") if x.strip()]
        if any(not x.replace("&", "").replace("-", "").isalnum() for x in syms):
            p.error("bad symbol")
        return cmd_fundamentals_history(syms or None, a.pause, stage_only=a.stage)
    if a.cmd == "fundamentals-refresh":
        return cmd_fundamentals_refresh(a)
    for d in (a.start, a.end):
        if d:
            try:
                date.fromisoformat(d)
            except ValueError:
                p.error("dates must be YYYY-MM-DD")
    if a.start and date.fromisoformat(a.start) < COSTS_FROM:
        p.error(f"--start must be {COSTS_FROM} or later: no sourced trading costs before that day")
    try:
        check_params(REGISTRY[a.id], _params(a.param))
    except (ValueError, ArithmeticError) as e:
        p.error(f"bad --param: {e}")
    try:
        _execution(a)
    except (ValueError, ArithmeticError) as e:
        p.error(f"bad --max-participation / --position-value: {e}")
    if a.liquidity_sensitivity and a.walk_forward:
        p.error("--liquidity-sensitivity runs plain backtests: drop --walk-forward")
    return cmd_backtest(a)


if __name__ == "__main__":
    raise SystemExit(main())
