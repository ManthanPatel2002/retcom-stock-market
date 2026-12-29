"""CLI for agents and humans: ``stock-market/bin/advisor <command>`` (JSON on stdout).

Every data command stores a snapshot and returns its ``snapshot_id`` + ``as_of``. Commands that read
stdin (risk check, rec submit, report save, change propose) accept one JSON document (max 256 KB).
No command places orders.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from retcom_market import fundamentals as fe
from retcom_market.advisor import backtest as bt
from retcom_market.advisor import datasvc, db, newscheck, regime, report, scan, store
from retcom_market.advisor import perf as pf
from retcom_market.advisor.data import manual_import as mi
from retcom_market.advisor.data import market as mk
from retcom_market.advisor.fundamentals import Scorecard, scorecard
from retcom_market.advisor.models import AgentReport, Candidate, RecommendationIn
from retcom_market.advisor.risk import evaluate, load_risk_config
from retcom_market.advisor.rules import default_rules
from retcom_market.advisor.settings import PROJECT_ROOT, get_settings
from retcom_market.agents import catalog
from retcom_market.agents.registry import canonical
from retcom_market.safety import require_paper

MAX_STDIN = 256 * 1024
RUN_TYPES = ("premarket", "intraday", "eod", "weekly", "expiry", "review", "event", "dryrun")


def emit(obj: Any) -> int:
    print(json.dumps(obj, indent=2, default=str))
    return 0


def fail(msg: str, code: int = 2) -> int:
    print(json.dumps({"error": msg}), file=sys.stderr)
    return code


_JSON_ARG: list[str | None] = [None]


def read_stdin() -> dict[str, Any]:
    """The JSON document from ``--json '<doc>'`` (preferred by agents) or stdin."""
    raw = _JSON_ARG[0] if _JSON_ARG[0] is not None else sys.stdin.read(MAX_STDIN + 1)
    if len(raw) > MAX_STDIN:
        raise ValueError("stdin larger than 256 KB")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    return data


def now_utc() -> datetime:
    return datetime.now(UTC)


# ---------- data ----------
def _universe_hist() -> tuple[dict[str, mk.History], datetime, dict[str, str]]:
    uni = mk.load_universe()
    hist, fetched = datasvc.histories("universe", mk.nse_tickers(m.symbol for m in uni))
    return hist, fetched, {m.symbol: m.sector for m in uni}


def cmd_data_global(s: Session, a: argparse.Namespace) -> int:
    now = now_utc()
    hist, fetched = datasvc.histories(
        "global", {k: v[0] for k, v in mk.GLOBAL_TICKERS.items()}, "3mo"
    )
    rows = datasvc.cues(hist, mk.GLOBAL_TICKERS, now)
    payload = {
        "source": "yahoo (unofficial, delayed)",
        "fetched_at": fetched.isoformat(),
        "cues": rows,
        "missing": ["GIFT_NIFTY (no confirmed free feed)"],
    }
    sid = store.save_snapshot(
        s, kind="global", source="yahoo", as_of=fetched, payload=payload, run_id=a.run
    )
    return emit({"snapshot_id": sid, "as_of": fetched, **payload})


def cmd_data_macro(s: Session, a: argparse.Namespace) -> int:
    now = now_utc()
    hist, fetched = datasvc.histories(
        "macro", {k: v[0] for k, v in mk.MACRO_TICKERS.items()}, "6mo"
    )
    rules = default_rules()
    last_repo = max(rules.repo_changes, key=lambda r: r.date) if rules.repo_changes else None
    payload = {
        "source": "yahoo (unofficial, delayed); RBI repo from dated rules table",
        "fetched_at": fetched.isoformat(),
        "markets": datasvc.cues(hist, mk.MACRO_TICKERS, now),
        "india_repo": {
            "pct": str(last_repo.repo_pct),
            "last_change": str(last_repo.date),
            "source": last_repo.source,
        }
        if last_repo
        else None,
        "macro_regime": rules.macro_regime(now.date()),
        "missing": ["INDIA_10Y (RBI DBIE, not automated yet)"],
    }
    sid = store.save_snapshot(
        s, kind="macro", source="yahoo+rules", as_of=fetched, payload=payload, run_id=a.run
    )
    return emit({"snapshot_id": sid, "as_of": fetched, **payload})


def cmd_data_flows(s: Session, a: argparse.Namespace) -> int:
    rules = default_rules()
    now = now_utc()
    prev_day = rules.previous_trading_day(now.date() + timedelta(days=1))
    out: dict[str, Any] = {
        "source": "manual import (NSE ToU forbids automated collection)",
        "kinds": {},
    }
    for kind in ("fii_dii", "participant_oi", "bulk_block"):
        snap = store.latest_snapshot(s, f"import_{kind}")
        if snap is None:
            out["kinds"][kind] = {"stale": True, "reason": "never imported"}
            continue
        rows = snap.payload.get("rows", [])
        days = sorted({r.get("day") for r in rows if r.get("day")})
        last = date.fromisoformat(days[-1]) if days else None
        stale = last is None or last < rules.previous_trading_day(prev_day)
        summ: dict[str, Any] = {"snapshot_id": snap.id, "last_day": str(last), "stale": stale}
        if kind == "fii_dii":
            recent = [r for r in rows if r.get("day") in days[-a.days :]]
            for cat in ("FII/FPI", "DII"):
                summ[f"{cat}_net_cr_sum"] = str(
                    sum((Decimal(r["net_cr"]) for r in recent if r["category"] == cat), Decimal(0))
                )
            summ["note"] = "provisional figures"
        if kind == "participant_oi":
            fii = [r for r in rows if r["client_type"] == "FII" and r["day"] == days[-1]]
            if fii:
                lng, sht = fii[0]["fut_index_long"], fii[0]["fut_index_short"]
                summ["fii_index_fut_long_pct"] = (
                    str((Decimal(lng) / (lng + sht) * 100).quantize(Decimal("0.1")))
                    if lng + sht
                    else None
                )
        if kind == "bulk_block":
            summ["deals"] = [
                f"{r['day']} {r['symbol']} {r['side']} {r['quantity']} @ {r['price']}"
                f" ({r['deal_type']})"
                for r in rows[-20:]
            ]
        out["kinds"][kind] = summ
    out["stale"] = any(v.get("stale") for v in out["kinds"].values())
    sid = store.save_snapshot(
        s, kind="flows", source="manual", as_of=now, payload=out, run_id=a.run
    )
    return emit({"snapshot_id": sid, "as_of": now, **out})


def _angel_clients() -> tuple[Any, Any] | None:
    """(engine, client factory) for Angel One read-only data, or None if not configured."""
    from retcom_market.md.settings import MdSettings

    ms = MdSettings()
    if not ms.has_angel_credentials() or ms.database_url is None:
        return None
    from sqlalchemy import create_engine

    from retcom_market.md.ratelimit import MemoryLimiter
    from retcom_market.md.smartapi import SmartApiClient

    eng = create_engine(ms.database_url.get_secret_value(), pool_pre_ping=True)
    return eng, lambda: SmartApiClient(ms, limiter=MemoryLimiter())


def cmd_data_options(s: Session, a: argparse.Namespace) -> int:
    now = now_utc()
    angel = _angel_clients()
    if angel is None:
        payload = {
            "available": False,
            "reason": "no_broker_token (set the ANGEL_* keys in stock-market/.env)",
            "underlying": a.underlying,
        }
        sid = store.save_snapshot(
            s, kind="options", source="none", as_of=now, payload=payload, run_id=a.run
        )
        return emit({"snapshot_id": sid, "as_of": now, **payload})
    import asyncio

    from retcom_market.advisor import options as op
    from retcom_market.advisor.data.angel_options import AngelOptions, OptionDataError

    try:
        got = asyncio.run(AngelOptions(*angel).chain(a.underlying, now.date()))
    except OptionDataError as exc:
        return fail(str(exc))
    summ = op.summary(got.chain)
    if not got.oi_change_available:
        summ["pcr_change_oi"] = None
    payload = {
        "available": True,
        "underlying": a.underlying,
        "expiry": str(got.expiry),
        "strikes": len(got.chain.strikes),
        "lot_size": got.chain.lot_size,
        "oi_change_available": got.oi_change_available,
        **summ,
    }
    sid = store.save_snapshot(
        s, kind="options", source="angel", as_of=now, payload=payload, run_id=a.run
    )
    return emit({"snapshot_id": sid, "as_of": now, **payload})


def save_regime(s: Session, run_id: str) -> dict[str, Any]:
    """Classify the market regime from daily bars and store it as this run's snapshot."""
    idx, fetched = datasvc.histories(
        "index", {k: mk.INDEX_TICKERS[k] for k in ("NIFTY", "INDIAVIX")}
    )
    uni, _, _ = _universe_hist()
    nifty, vix = idx["NIFTY"].bars, [b.close for b in idx["INDIAVIX"].bars]
    bp = regime.breadth_pct([h.bars for h in uni.values()])
    rules = default_rules()
    r = regime.classify(nifty, vix, bp, rules.macro_regime(fetched.date()))  # type: ignore[arg-type]
    payload = {
        **r.as_dict(),
        "allowed_styles": regime.allowed_styles(r),
        "breadth_universe": f"seed universe ({len(uni)} names; Nifty 200 list not loaded) [proxy]",
        "nifty_close": str(nifty[-1].close) if nifty else None,
        "nifty_bar_date": nifty[-1].ts.date().isoformat() if nifty else None,
    }
    sid = store.save_snapshot(
        s, kind="regime", source="yahoo+rules", as_of=fetched, payload=payload, run_id=run_id
    )
    return {"snapshot_id": sid, "as_of": fetched, **payload}


def cmd_regime(s: Session, a: argparse.Namespace) -> int:
    return emit(save_regime(s, a.run))


def save_news_check(
    s: Session,
    run_id: str,
    scope: str,
    symbols: Sequence[str] = (),
    window_days: int | None = None,
) -> dict[str, Any]:
    """Run the NEWS-CHECK data step and store it as this run's snapshot."""
    res = newscheck.check(scope, symbols, now_utc(), window_days)
    sid = store.save_snapshot(
        s, kind="news_check", source="news_sync", as_of=now_utc(), payload=res, run_id=run_id
    )
    return {"snapshot_id": sid, **res}


def cmd_news_check(s: Session, a: argparse.Namespace) -> int:
    syms = [x.strip().upper() for x in a.symbols.split(",") if x.strip()] if a.symbols else []
    return emit(save_news_check(s, a.run, a.scope, syms, a.window_days))


# bookkeeping keys stored next to a FundamentalRow (status of each value, provenance)
FUND_META = ("source", "missing", "field_status", "filed_on_basis")


def _fund_rows(s: Session) -> dict[str, dict[str, Any]]:
    snap = store.latest_snapshot(s, "import_fundamentals")
    return {r["symbol"]: r for r in snap.payload.get("rows", [])} if snap else {}


def _fund_model(row: dict[str, Any]) -> mi.FundamentalRow:
    return mi.FundamentalRow.model_validate({k: v for k, v in row.items() if k not in FUND_META})


def _fund_card(row: dict[str, Any], today: date) -> Scorecard:
    """The scorecard with the row's own input status (unreported values read as absent)."""
    return scorecard(_fund_model(row), today, fe.input_status(row))


def merge_fund_rows(
    old: dict[str, dict[str, Any]], new: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Keep the row with the newer period per symbol; on a tie a manual row beats Yahoo."""
    out = dict(old)
    for r in new:
        cur = out.get(r["symbol"])
        if cur is None or str(r["period_end"]) > str(cur["period_end"]):
            out[r["symbol"]] = r
    return [out[k] for k in sorted(out)]


def cmd_data_fundamentals(s: Session, a: argparse.Namespace) -> int:
    from retcom_market.advisor.data import fundamentals_yahoo as fy

    syms = [x.strip().upper() for x in (a.symbols or "").split(",") if x.strip()]
    syms = syms or [m.symbol for m in mk.load_universe()]
    got = fy.fetch(syms)
    rows = merge_fund_rows(_fund_rows(s), got.rows)
    now = now_utc()
    payload = {"kind": "fundamentals", "rows": rows, "failed": got.failed, "source": "yahoo+manual"}
    sid = store.save_snapshot(
        s, kind="import_fundamentals", source="yahoo", as_of=now, payload=payload, run_id=a.run
    )
    return emit(
        {
            "snapshot_id": sid,
            "as_of": now,
            "fetched": len(got.rows),
            "failed": got.failed,
            "total_rows": len(rows),
            "not_in_yahoo": list(fy.NOT_IN_YAHOO),
        }
    )


def red_flags(s: Session, symbols: Sequence[str]) -> dict[str, list[str]]:
    """Blocking fundamental flags per symbol from the imported fundamentals: raised flags and
    unchecked financial flags (fail closed). A symbol with no imported row has no entry."""
    rows = _fund_rows(s)
    today = now_utc().date()
    return {
        sym: list(_fund_card(rows[sym], today).blocking_flags) for sym in symbols if sym in rows
    }


def cmd_fundamentals(s: Session, a: argparse.Namespace) -> int:
    rows = _fund_rows(s)
    syms = [x.strip().upper() for x in a.symbols.split(",") if x.strip()]
    out = {}
    for sym in syms:
        if sym not in rows:
            out[sym] = {"available": False, "reason": "not in fundamentals import"}
            continue
        sc = _fund_card(rows[sym], now_utc().date())
        out[sym] = {
            "available": True,
            "period": str(sc.as_of_period),
            "stale": sc.stale,
            "scores": sc.scores,
            "total": sc.total,
            "complete": sc.complete,
            "red_flags": list(sc.red_flags),
            "unchecked_flags": list(sc.unchecked_flags),
            "ratios": sc.ratios,
            "unknown": list(rows[sym].get("missing", [])),
            "input_status": sc.input_status,
            "source": rows[sym].get("source", "manual"),
        }
    sid = store.save_snapshot(
        s, kind="fundamentals", source="import", as_of=now_utc(), payload=out, run_id=a.run
    )
    return emit({"snapshot_id": sid, "as_of": now_utc(), "scorecards": out})


def cmd_scan(s: Session, a: argparse.Namespace) -> int:
    if a.style == "intraday":
        return emit(
            {
                "candidates": [],
                "disabled": "intraday scanner not built yet (strategies/PLAN-5-STYLES.md P4)",
            }
        )
    if a.style == "options":
        if _angel_clients() is None:
            return emit({"candidates": [], "disabled": "no option chain: ANGEL_* keys needed"})
        return emit(
            {
                "candidates": [],
                "note": "options scanner runs on the chain snapshot; see data options",
            }
        )
    hist, fetched, sectors = _universe_hist()
    rets = {k: mk.change_pct(h.bars, 126) for k, h in hist.items()}
    ranks = scan.rs_ranks(rets)
    summary = {
        k: {
            "bars": len(h.bars),
            "last": h.last.ts.date().isoformat() if h.last else None,
            "close": str(h.last.close) if h.last else None,
            "errors": h.errors,
        }
        for k, h in hist.items()
    }
    sid = store.save_snapshot(
        s,
        kind="universe_bars",
        source="yahoo",
        as_of=fetched,
        payload={"summary": summary},
        run_id=a.run,
    )
    params = _active_params(s)
    fund = _fund_rows(s)
    cands: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    for sym, h in hist.items():
        ctx = scan.ScanContext(
            sym, sectors.get(sym, "unknown"), h.bars, ranks.get(sym), sid, fetched
        )
        if a.style == "swing":
            c, r = scan.swing(ctx, params)
        else:
            sc = _fund_card(fund[sym], fetched.date()) if sym in fund else None
            c, r = scan.long_term(ctx, sc.total if sc else None, sc.blocking_flags if sc else ())
        cands += c
        rejected += [x.__dict__ for x in r]
    valid = [Candidate.model_validate(c).model_dump(mode="json") for c in cands]
    reasons: dict[str, int] = {}
    for x in rejected:
        reasons[x["reason"]] = reasons.get(x["reason"], 0) + 1
    return emit(
        {
            "snapshot_id": sid,
            "as_of": fetched,
            "style": a.style,
            "params": params.as_dict(),
            "candidates": valid,
            "rejected_counts": reasons,
            "universe_size": len(hist),
        }
    )


def _active_params(s: Session) -> scan.SwingParams:
    row = s.scalars(
        select(db.StrategyVersion).where(
            db.StrategyVersion.strategy_id == "swing", db.StrategyVersion.status == "approved"
        )
    ).first()
    return scan.SwingParams.from_dict(row.params) if row else scan.SwingParams()


# ---------- risk / recs / reports ----------
def cmd_risk_check(s: Session, a: argparse.Namespace) -> int:
    c = Candidate.model_validate(read_stdin())
    cfg = load_risk_config()
    st = store.portfolio_state(s, cfg, now_utc())
    d = evaluate(c, st, cfg, default_rules(), today=now_utc().date())
    return emit(
        {
            "verdict": d.verdict,
            "quantity": d.quantity,
            "lots": d.lots,
            "risk_inr": d.risk_inr,
            "risk_pct": d.risk_pct,
            "reward_risk": d.reward_risk,
            "costs_inr": d.costs_inr,
            "size_multiplier": d.size_multiplier,
            "reasons": d.reasons,
            "phase": cfg.phase,
            "equity_inr": st.equity_inr,
            "open_positions": len(st.open_positions),
        }
    )


def cmd_rec_submit(s: Session, a: argparse.Namespace) -> int:
    rec = RecommendationIn.model_validate(read_stdin())
    try:
        res = store.submit(
            s, rec, load_risk_config(), default_rules(), now_utc(), source="advisor.cli"
        )
    except store.SubmitError as exc:
        return fail(f"rejected: {exc}")
    return emit(res)


def cmd_rec_list(s: Session, a: argparse.Namespace) -> int:
    q = select(db.Recommendation).order_by(db.Recommendation.created_at.desc()).limit(a.limit)
    if a.status:
        q = q.where(db.Recommendation.status == a.status)
    return emit(
        [
            {
                "id": r.id,
                "created_at": r.created_at,
                "symbol": r.symbol,
                "side": r.side,
                "timeframe": r.timeframe,
                "entry": r.entry,
                "stop": r.stop_loss,
                "qty": r.quantity,
                "status": r.status,
                "confidence": f"{r.confidence_band} {r.confidence_score}",
            }
            for r in s.scalars(q)
        ]
    )


def cmd_report_save(s: Session, a: argparse.Namespace) -> int:
    data = read_stdin()
    data.setdefault("run_id", a.run)
    data.setdefault("agent", a.agent)
    if data["run_id"] != a.run or data["agent"] != a.agent:
        return fail("run_id/agent in JSON must match --run/--agent")
    rep = AgentReport.model_validate(data)
    try:
        rid = store.save_report(s, rep)
    except LookupError as exc:
        return fail(str(exc))
    return emit({"saved": rid, "views": len(rep.views)})


def cmd_report_render(s: Session, a: argparse.Namespace) -> int:
    path = report.write(s, a.run, get_settings().advisor_reports_dir)
    return emit({"report": str(path)})


def cmd_run(s: Session, a: argparse.Namespace) -> int:
    if a.run_cmd == "start":
        return emit({"run_id": store.new_run(s, a.type)})
    store.finish_run(s, a.run, a.status, a.notes or "")
    return emit({"finished": a.run})


def cmd_status(s: Session, a: argparse.Namespace) -> int:
    cfg = load_risk_config()
    st = store.portfolio_state(s, cfg, now_utc())
    url_kind = store.database_url()[1]
    rules = default_rules()
    return emit(
        {
            "phase": cfg.phase,
            "storage": url_kind,
            "equity_inr": st.equity_inr,
            "peak_equity_inr": st.peak_equity_inr,
            "day_pnl_inr": st.day_pnl_inr,
            "consecutive_losses": st.consecutive_losses,
            "paused_strategies": sorted(st.paused_strategies),
            "broker_token": _angel_clients() is not None,
            "holiday_list_loaded": rules.holidays_known(),
            **report.status_payload(s),
        }
    )


# ---------- paper / perf / changes ----------
def _bars_for_paper() -> Any:
    hist, _, _ = _universe_hist()

    def bars_for(r: db.Recommendation) -> Any:
        if r.timeframe == "intraday" or r.segment == "options":
            return None  # needs broker intraday/option prices
        h = hist.get(r.symbol)
        return h.bars if h and h.bars else None

    return bars_for


def update_paper(s: Session) -> list[dict[str, str]]:
    """Re-simulate every open paper trade on real bars (stops, targets, expiry)."""
    return store.update_paper(s, _bars_for_paper(), default_rules(), now_utc())


def cmd_paper(s: Session, a: argparse.Namespace) -> int:
    if a.paper_cmd == "update":
        return emit({"changes": update_paper(s)})
    rows = s.execute(
        select(db.Recommendation, db.PaperTrade)
        .join(db.PaperTrade, db.PaperTrade.rec_id == db.Recommendation.id)
        .order_by(db.Recommendation.created_at.desc())
        .limit(50)
    ).all()
    return emit(
        [
            {
                "id": r.id,
                "symbol": r.symbol,
                "timeframe": r.timeframe,
                "status": r.status,
                "entry": p.entry_price,
                "exit_reason": p.exit_reason,
                "net_pnl": p.net_pnl,
                "r": p.r_multiple,
            }
            for r, p in rows
        ]
    )


def cmd_perf(s: Session, a: argparse.Namespace) -> int:
    since = now_utc() - timedelta(days=a.window_days)
    agent_filter: list[Any] = (
        [db.Recommendation.agent == canonical(a.agent)] if getattr(a, "agent", None) else []
    )
    if a.by in ("agent", "agent_style"):
        col: Any = (
            db.Recommendation.agent
            if a.by == "agent"
            else db.Recommendation.agent + ":" + db.Recommendation.horizon
        )
        rows = s.execute(
            select(col, db.PaperTrade.net_pnl, db.PaperTrade.r_multiple)
            .join(db.PaperTrade, db.PaperTrade.rec_id == db.Recommendation.id)
            .where(
                db.PaperTrade.net_pnl.is_not(None),
                db.PaperTrade.exit_at >= since,
                db.Recommendation.agent != "",
                *agent_filter,
            )
        ).all()
        book = pf.by_group(
            [pf.Outcome(str(g), n, r) for g, n, r in rows if n is not None and r is not None]
        )
        if a.by == "agent_style":
            return emit(
                {
                    "by": a.by,
                    "window_days": a.window_days,
                    "groups": {k: v.as_dict() for k, v in book.items()},
                    "note": "agent book: all risk-passed candidates, net of charges",
                }
            )
    else:
        col = {
            "strategy": db.Recommendation.strategy_id,
            "timeframe": db.Recommendation.timeframe,
            "confidence": db.Recommendation.confidence_band,
        }[a.by]
        book = {}
    if a.by != "agent":
        rows = s.execute(
            select(col, db.PaperTrade.net_pnl, db.PaperTrade.r_multiple)
            .join(db.PaperTrade, db.PaperTrade.rec_id == db.Recommendation.id)
            .where(
                db.PaperTrade.net_pnl.is_not(None), db.PaperTrade.exit_at >= since, *agent_filter
            )
        ).all()
        groups = pf.by_group(
            [pf.Outcome(str(g), n, r) for g, n, r in rows if n is not None and r is not None]
        )
        return emit(
            {
                "by": a.by,
                "window_days": a.window_days,
                "groups": {k: v.as_dict() for k, v in groups.items()},
            }
        )
    views = s.execute(
        select(
            db.AgentViewRow.agent,
            db.AgentViewRow.bias,
            db.AgentViewRow.strength,
            db.AgentViewRow.outcome,
        ).where(db.AgentViewRow.outcome.is_not(None), db.AgentViewRow.created_at >= since)
    ).all()
    scores = pf.agent_scores([(ag, b, st, o) for ag, b, st, o in views if o is not None])
    return emit(
        {
            "by": "agent",
            "scores": [x.__dict__ for x in scores],
            "book": {k: v.as_dict() for k, v in book.items()},
            "note": "views are scored at their horizon by `advisor views score`",
        }
    )


def cmd_views_score(s: Session, a: argparse.Namespace) -> int:
    horizon = {"intraday": 1, "weekly_expiry": 5, "swing": 15, "long_term": 90}
    hist, _, _ = _universe_hist()
    idx, _ = datasvc.histories("index", {k: mk.INDEX_TICKERS[k] for k in ("NIFTY", "INDIAVIX")})
    now = now_utc()
    n = 0
    for v in s.scalars(select(db.AgentViewRow).where(db.AgentViewRow.outcome.is_(None))):
        if now - v.created_at < timedelta(days=horizon.get(v.horizon, 15)):
            continue
        key = v.instrument.upper().removeprefix("NSE:")
        h = idx.get(key) or hist.get(key)
        if h is None or not h.bars:
            v.outcome, v.scored_at = "no_data", now
            continue
        before = [b for b in h.bars if b.ts <= v.created_at]
        after = [
            b for b in h.bars if b.ts <= v.created_at + timedelta(days=horizon.get(v.horizon, 15))
        ]
        if not before or not after:
            v.outcome, v.scored_at = "no_data", now
            continue
        move = (after[-1].close / before[-1].close - 1) * 100
        v.ref_price, v.move_pct, v.scored_at = before[-1].close, move, now
        v.outcome = pf.score_view(v.bias, move, Decimal("0.3"))
        n += 1
    return emit({"scored": n})


CHANGELOG = PROJECT_ROOT / "CHANGELOG-advisor.md"  # absolute: the API runs this CLI from backend/


def _changelog(text: str) -> None:
    p = CHANGELOG
    if not p.exists():
        p.write_text(
            "# Advisor CHANGELOG\nEvery strategy/weight/risk change with before/after metrics.\n"
            "Roll back with `advisor change rollback --id <id>`.\n\n"
        )
    with p.open("a", encoding="utf-8") as f:
        f.write(text + "\n")


def _variants_tried(s: Session) -> int:
    """Variant ledger for the deflated Sharpe: the base params plus every proposal ever made."""
    n = s.scalar(
        select(func.count()).select_from(db.Change).where(db.Change.kind == "swing_params")
    )
    return 1 + int(n or 0)


DECIDABLE = {"accept": ("shadow",), "reject": ("proposed", "shadow", "backtest_failed")}


def _decide(s: Session, ch: db.Change, verb: str) -> int:
    """User decision from the Strategy Lab. Accept only after the backtest gates passed: the
    version goes to paper testing (StrategyVersion status ``shadow``), never straight to active
    (Gate 6 needs ≥ 30 paper trades). Reject is final; both are logged in the CHANGELOG."""
    if ch.status not in DECIDABLE[verb]:
        return fail(f"change #{ch.id} is {ch.status}; cannot {verb}")
    if verb == "reject":
        ch.status = "rejected"
        _changelog(f"- {now_utc():%Y-%m-%d %H:%M} UTC · change #{ch.id} REJECTED by user")
        return emit({"change_id": ch.id, "status": ch.status})
    last = (
        s.scalars(
            select(db.StrategyVersion.version)
            .where(db.StrategyVersion.strategy_id == "swing")
            .order_by(db.StrategyVersion.version.desc())
        ).first()
        or 0
    )
    s.add(
        db.StrategyVersion(
            strategy_id="swing",
            version=last + 1,
            status="paper",
            params=ch.after,
            metrics=ch.after_metrics or {},
        )
    )
    ch.status = "paper_testing"
    _changelog(
        f"- {now_utc():%Y-%m-%d %H:%M} UTC · change #{ch.id} ACCEPTED → paper testing as swing "
        f"v{last + 1} (not active until Gate 6)"
    )
    return emit({"change_id": ch.id, "status": ch.status, "version": last + 1})


def cmd_change(s: Session, a: argparse.Namespace) -> int:
    if a.change_cmd == "propose":
        d = read_stdin()
        if d.get("kind") != "swing_params":
            return fail(
                "only kind=swing_params is automated so far; "
                "weights/risk changes need the user's edit"
            )
        after = scan.SwingParams.from_dict(d["after"]).as_dict()
        new = db.Change(
            kind="swing_params",
            target="swing",
            hypothesis=str(d.get("hypothesis", ""))[:1000],
            before=_active_params(s).as_dict(),
            after=after,
            evidence=d.get("evidence", {}),
        )
        s.add(new)
        s.flush()
        _changelog(
            f"- {now_utc():%Y-%m-%d %H:%M} UTC · change #{new.id} PROPOSED · "
            f"{new.hypothesis} · after={after}"
        )
        return emit({"change_id": new.id, "status": "proposed"})
    if a.change_cmd == "list":
        return emit(
            [
                {
                    "id": c.id,
                    "status": c.status,
                    "kind": c.kind,
                    "hypothesis": c.hypothesis,
                    "after": c.after,
                }
                for c in s.scalars(select(db.Change).order_by(db.Change.id.desc()).limit(20))
            ]
        )
    ch = s.get(db.Change, a.id)
    if ch is None:
        return fail("unknown change")
    if a.change_cmd == "backtest":
        hist, _, sectors = _universe_hist()
        uni = {k: h.bars for k, h in hist.items() if h.bars}
        rules = default_rules()
        tb = bt.run_swing(uni, sectors, scan.SwingParams.from_dict(ch.before), rules, step=a.step)
        ta = bt.run_swing(uni, sectors, scan.SwingParams.from_dict(ch.after), rules, step=a.step)
        n_var, pbo = _variants_tried(s), bt.pbo_of([tb, ta])
        bm, am = bt.gates(tb, n_var, pbo), bt.gates(ta, n_var, pbo)
        ch.before_metrics, ch.after_metrics = bm, am
        better = Decimal(am["out_of_sample"]["expectancy_r"] or "-9") > Decimal(
            bm["out_of_sample"]["expectancy_r"] or "-9"
        )
        ch.status = "shadow" if am["passed_backtest_gates"] and better else "backtest_failed"
        _changelog(
            f"- {now_utc():%Y-%m-%d %H:%M} UTC · change #{ch.id} BACKTEST → {ch.status} · "
            f"before OOS exp R {bm['out_of_sample']['expectancy_r']} · "
            f"after {am['out_of_sample']['expectancy_r']}"
        )
        return emit({"change_id": ch.id, "status": ch.status, "before": bm, "after": am})
    if a.change_cmd in ("accept", "reject"):
        return _decide(s, ch, a.change_cmd)
    if a.change_cmd == "rollback":
        if ch.status != "applied":
            return fail("only applied changes can be rolled back")
        cur = s.scalars(
            select(db.StrategyVersion).where(
                db.StrategyVersion.strategy_id == "swing", db.StrategyVersion.status == "approved"
            )
        ).first()
        if cur:
            cur.status = "retired"
        last = (
            s.scalars(
                select(db.StrategyVersion.version)
                .where(db.StrategyVersion.strategy_id == "swing")
                .order_by(db.StrategyVersion.version.desc())
            ).first()
            or 0
        )
        s.add(
            db.StrategyVersion(
                strategy_id="swing", version=last + 1, status="approved", params=ch.before
            )
        )
        rb = db.Change(
            kind=ch.kind,
            target=ch.target,
            hypothesis=f"rollback of #{ch.id}",
            before=ch.after,
            after=ch.before,
            status="applied",
            rollback_of=ch.id,
        )
        ch.status = "rolled_back"
        s.add(rb)
        s.flush()
        _changelog(
            f"- {now_utc():%Y-%m-%d %H:%M} UTC · change #{rb.id} ROLLBACK of #{ch.id} · "
            f"params restored {ch.before}"
        )
        return emit({"rolled_back": ch.id, "new_change": rb.id})
    return fail("unknown change command")


def cmd_backtest(s: Session, a: argparse.Namespace) -> int:
    """Walk-forward backtest of the active swing params; registers per-setup evidence."""
    hist, _, sectors = _universe_hist()
    uni = {k: h.bars for k, h in hist.items() if h.bars}
    params = _active_params(s)
    trades = bt.run_swing(uni, sectors, params, default_rules(), step=a.step)
    out: dict[str, Any] = {
        "params": params.as_dict(),
        "universe": len(uni),
        "step": a.step,
        "total_trades": len(trades),
        "setups": {},
    }
    for setup in ("swing_s1_pullback", "swing_s2_breakout"):
        g = bt.gates([x for x in trades if x.setup == setup], _variants_tried(s))
        out["setups"][setup] = g
        if a.dry_run:
            continue
        last = (
            s.scalars(
                select(db.StrategyVersion.version)
                .where(db.StrategyVersion.strategy_id == setup)
                .order_by(db.StrategyVersion.version.desc())
            ).first()
            or 0
        )
        # Evidence only: a backtest never activates a version by itself (docs/agents §5.3).
        s.add(
            db.StrategyVersion(
                strategy_id=setup,
                version=last + 1,
                status="backtested",
                agent=catalog.agent_for(setup) or "",
                horizon="swing",
                params=params.as_dict(),
                metrics=g,
            )
        )
    s.flush()
    out["dry_run"] = bool(a.dry_run)
    out["note"] = (
        "Per-signal test, no portfolio limits; survivorship bias: today's seed universe "
        "(knowledge data-inputs-catalogue #4). Treat as a first estimate, not proof."
    )
    return emit(out)


def cmd_import(s: Session, a: argparse.Namespace) -> int:
    inbox = get_settings().advisor_inbox_dir.resolve()
    path = Path(a.file).resolve()
    if inbox not in path.parents:
        return fail(f"file must be inside {inbox}")
    day = date.fromisoformat(a.date) if a.date else None
    try:
        res = mi.import_file(path, a.kind, day=day, deal_type=a.deal_type)
    except mi.ImportError_ as exc:
        return fail(str(exc))
    sid = store.save_snapshot(
        s,
        kind=f"import_{a.kind}",
        source=f"manual:{path.name}",
        as_of=now_utc(),
        payload=res.payload(),
    )
    return emit(
        {
            "snapshot_id": sid,
            "rows": len(res.rows),
            "rejected": res.rejected,
            "unknown_columns": res.unknown_columns,
        }
    )


# ---------- parser ----------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="advisor", description="Retcom Financial Advisor engine (paper trading)"
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    rs = r.add_subparsers(dest="run_cmd", required=True)
    st = rs.add_parser("start")
    st.add_argument("--type", choices=RUN_TYPES, required=True)
    fi = rs.add_parser("finish")
    fi.add_argument("--run", required=True)
    fi.add_argument("--status", default="ok", choices=("ok", "partial", "failed"))
    fi.add_argument("--notes")
    sub.add_parser("status")
    d = sub.add_parser("data")
    d.add_argument("what", choices=("global", "macro", "flows", "options", "fundamentals"))
    d.add_argument("--symbols", default="", help="fundamentals: comma list (default: universe)")
    d.add_argument("--run")
    d.add_argument("--days", type=int, default=5, choices=range(1, 61), metavar="1-60")
    d.add_argument(
        "--underlying",
        default="NIFTY",
        choices=("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "SENSEX"),
    )
    g = sub.add_parser("regime")
    g.add_argument("--run")
    n = sub.add_parser("news-check")
    n.add_argument("--scope", choices=tuple(newscheck.WINDOW_DAYS), default="market")
    n.add_argument("--symbols", default="")
    n.add_argument("--window-days", type=int, choices=range(1, 366), metavar="1-365")
    n.add_argument("--run")
    f = sub.add_parser("fundamentals")
    f.add_argument("--symbols", required=True)
    f.add_argument("--run")
    sc = sub.add_parser("scan")
    sc.add_argument("--style", choices=("swing", "long_term", "intraday", "options"), required=True)
    sc.add_argument("--run")
    rk = sub.add_parser("risk")
    rk.add_argument("--json", help="JSON document (instead of stdin)")
    rk.add_argument("risk_cmd", choices=("check",))
    rc = sub.add_parser("rec")
    rc.add_argument("--json", help="JSON document (instead of stdin)")
    rc.add_argument("rec_cmd", choices=("submit", "list"))
    rc.add_argument("--status")
    rc.add_argument("--limit", type=int, default=20, choices=range(1, 201), metavar="1-200")
    rp = sub.add_parser("report")
    rp.add_argument("--json", help="JSON document (instead of stdin)")
    rp.add_argument("report_cmd", choices=("save", "render"))
    rp.add_argument("--run", required=True)
    rp.add_argument("--agent")
    pp = sub.add_parser("paper")
    pp.add_argument("paper_cmd", choices=("update", "status"))
    pe = sub.add_parser("perf")
    pe.add_argument(
        "--by",
        choices=("strategy", "timeframe", "confidence", "agent", "agent_style"),
        default="strategy",
    )
    pe.add_argument("--agent", help="only this agent's book (trader id)")
    pe.add_argument("--window-days", type=int, default=30, choices=range(1, 3651), metavar="1-3650")
    vs = sub.add_parser("views")
    vs.add_argument("views_cmd", choices=("score",))
    ch = sub.add_parser("change")
    ch.add_argument("--json", help="JSON document (instead of stdin)")
    ch.add_argument(
        "change_cmd", choices=("propose", "list", "backtest", "accept", "reject", "rollback")
    )
    ch.add_argument("--id", type=int)
    ch.add_argument("--step", type=int, default=5, choices=range(1, 21), metavar="1-20")
    b = sub.add_parser("backtest")
    b.add_argument("--step", type=int, default=5, choices=range(1, 21), metavar="1-20")
    b.add_argument(
        "--dry-run",
        action="store_true",
        help="report evidence only; do not register or retire strategy versions",
    )
    im = sub.add_parser("import")
    im.add_argument(
        "--kind", choices=("fii_dii", "participant_oi", "bulk_block", "fundamentals"), required=True
    )
    im.add_argument("--date", help="YYYY-MM-DD (participant_oi)")
    im.add_argument("--deal-type", choices=("bulk", "block"), default="bulk")
    im.add_argument("file")
    from retcom_market.agents import cli as agents_cli

    agents_cli.add_parsers(sub)
    return p


HANDLERS = {
    "run": cmd_run,
    "status": cmd_status,
    "regime": cmd_regime,
    "news-check": cmd_news_check,
    "fundamentals": cmd_fundamentals,
    "scan": cmd_scan,
    "paper": cmd_paper,
    "perf": cmd_perf,
    "import": cmd_import,
    "backtest": cmd_backtest,
}


def main(argv: Sequence[str] | None = None) -> int:
    require_paper()  # TRADING_MODE=paper or refuse to start (retcom_market/safety.py)
    a = build_parser().parse_args(argv)
    _JSON_ARG[0] = getattr(a, "json", None)
    if a.cmd == "report" and a.report_cmd == "save" and not a.agent:
        return fail("--agent is required for report save")
    if a.cmd == "change" and a.change_cmd in ("backtest", "rollback") and a.id is None:
        return fail("--id is required")
    try:
        with store.session_scope() as s:
            if a.cmd == "data":
                return {
                    "global": cmd_data_global,
                    "macro": cmd_data_macro,
                    "flows": cmd_data_flows,
                    "options": cmd_data_options,
                    "fundamentals": cmd_data_fundamentals,
                }[a.what](s, a)
            if a.cmd == "risk":
                return cmd_risk_check(s, a)
            if a.cmd == "rec":
                return cmd_rec_submit(s, a) if a.rec_cmd == "submit" else cmd_rec_list(s, a)
            if a.cmd == "report":
                return cmd_report_save(s, a) if a.report_cmd == "save" else cmd_report_render(s, a)
            if a.cmd == "views":
                return cmd_views_score(s, a)
            if a.cmd == "change":
                return cmd_change(s, a)
            from retcom_market.agents import cli as agents_cli

            if a.cmd in agents_cli.HANDLERS:
                return agents_cli.HANDLERS[a.cmd](s, a)
            return HANDLERS[a.cmd](s, a)
    except ValidationError as exc:
        return fail(
            "validation: "
            + "; ".join(
                f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors()[:8]
            )
        )
    except (ValueError, LookupError, json.JSONDecodeError) as exc:
        return fail(str(exc)[:300])
