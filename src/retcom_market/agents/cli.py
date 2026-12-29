"""``advisor agents|context|consensus|strategy|research`` commands (docs/agents/ARCHITECTURE.md).

All print JSON. Approvals (strategy decide, agents pause/resume, reweight --apply) are blocked for
LLM agents by the guard hook; the web app reaches the same functions through the backend API.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from retcom_market.advisor import cli as acli
from retcom_market.advisor import db, store
from retcom_market.advisor.models import utc_now
from retcom_market.advisor.risk import load_risk_config
from retcom_market.advisor.rules import default_rules, load_rules
from retcom_market.agents import lifecycle, service
from retcom_market.agents.catalog import meta, strategies_of
from retcom_market.agents.registry import AGENTS, HORIZONS, SKILLS, TRADERS, canonical
from retcom_market.research import config as research_config
from retcom_market.strategies.templates import REGISTRY

IST = ZoneInfo("Asia/Kolkata")
AGENT_CHOICES = (*TRADERS, *sorted(a for a in AGENTS if a not in TRADERS))


def add_parsers(sub: Any) -> None:
    ag = sub.add_parser("agents", help="multi-agent advisor: list, scan, run, weights, status")
    ag.add_argument(
        "agents_cmd",
        choices=(
            "list",
            "scan",
            "run",
            "replay",
            "review",
            "reweight",
            "leaderboard",
            "pause",
            "resume",
            "skills",
        ),
    )
    ag.add_argument("--agent", choices=(*TRADERS, "all"))
    ag.add_argument("--horizon", choices=HORIZONS)
    ag.add_argument("--run")
    ag.add_argument("--when", choices=("daily", "intraday"), default="daily")
    ag.add_argument("--force", action="store_true", help="run on a weekend or in manual mode")
    ag.add_argument("--day", help="replay: past trading day to replay (dry run)")
    ag.add_argument("--apply", action="store_true", help="reweight: write the new weights (user)")
    ag.add_argument("--reason", default="")
    ag.add_argument("--window-days", type=int, default=30, choices=range(1, 3651), metavar="1-3650")
    cx = sub.add_parser("context", help="shared market context of a run")
    cx.add_argument("context_cmd", choices=("show",))
    cx.add_argument("--run", required=True)
    co = sub.add_parser("consensus", help="leader decisions for a run")
    co.add_argument("consensus_cmd", nargs="?", choices=("run", "show", "submit"), default="run")
    co.add_argument("--run", required=True)
    co.add_argument("--drop", action="append", default=[], metavar="DECISION_ID:REASON")
    st = sub.add_parser("strategy", help="strategy versions and lifecycle")
    st.add_argument("strategy_cmd", choices=("list", "decide", "backtest", "propose"))
    st.add_argument("--final", action="store_true", help="read the locked test window (once)")
    st.add_argument(
        "--universe",
        choices=("fo", "wide", "real_options"),
        default="fo",
        help="backtest: today's F&O list, the 300 most traded shares of each past month, or "
        "option strategies on real past option prices",
    )
    st.add_argument("--walk-forward", action="store_true", help="also run the grid for PBO")
    st.add_argument("--param", action="append", default=[], help="propose: name=value")
    st.add_argument("--agent", choices=TRADERS)
    st.add_argument("--id", choices=sorted(REGISTRY))
    st.add_argument("--version", type=int)
    st.add_argument("--to", choices=lifecycle.STATUSES)
    st.add_argument("--note", default="")
    rr = sub.add_parser("research", help="strategy ideas queued from the web app")
    rr.add_argument("research_cmd", choices=("list", "done"))
    rr.add_argument("--id", type=int)
    rr.add_argument("--result", default="")


def _adopted(s: Session) -> Any:
    from retcom_market.strategies import live

    def f(strat: Any) -> dict[str, Decimal]:
        return live.active_params(s, strat)[0]

    return f


def red_flags(s: Session) -> Any:
    def f(symbols: list[str]) -> list[str]:
        return [x for x, flags in acli.red_flags(s, symbols).items() if flags]

    return f


def cmd_agents(s: Session, a: argparse.Namespace) -> int:
    c = a.agents_cmd
    if c == "list":
        alloc = {x["agent"]: x for x in service.allocation(s)}
        out = []
        for aid, spec in AGENTS.items():
            row: dict[str, Any] = {
                "agent": aid,
                "name": spec.name,
                "role": spec.role,
                "horizons": list(spec.horizons),
                "instrument": spec.instrument,
                "skills": list(spec.skills),
            }
            if aid in alloc:
                row.update(alloc[aid])
                row["strategies"] = [x.id for x in strategies_of(aid)]
            out.append(row)
        return acli.emit({"agents": out})
    if c == "skills":
        return acli.emit(
            {
                "skills": [
                    {
                        "id": k.id,
                        "group": k.group,
                        "version": k.version,
                        "summary": k.summary,
                        "knowledge": list(k.knowledge),
                    }
                    for k in SKILLS.values()
                ]
            }
        )
    if c == "scan":
        if not (a.agent and a.agent != "all" and a.horizon and a.run):
            return acli.fail("scan needs --agent <trader> --horizon <h> --run <run_id>")
        from retcom_market.agents.livesource import LiveSource

        return acli.emit(service.scan(s, LiveSource(), a.agent, a.horizon, a.run, _adopted(s)))
    if c == "run":
        if not a.force and research_config.trigger_mode() == "manual":
            return acli.emit({"skipped": research_config.MANUAL_SKIP})
        return acli.emit(run_code_only(s, a.when, a.force))
    if c == "replay":
        from retcom_market.agents import replay

        if not a.day:
            return acli.fail("replay needs --day YYYY-MM-DD (use a scratch ADVISOR_DATABASE_URL)")
        return acli.emit(replay.dry_run(s, date.fromisoformat(a.day)))
    if c == "review":
        from retcom_market.agents import review

        return acli.emit(review.review(s, utc_now(), apply=a.apply))
    if c == "reweight":
        return acli.emit(
            service.reweight(
                s, apply=a.apply, by="user" if a.apply else "dry-run", window_days=a.window_days
            )
        )
    if c == "leaderboard":
        return acli.emit(service.leaderboard(s, a.window_days))
    if c in ("pause", "resume"):
        if not a.agent:
            return acli.fail("--agent <trader|all> is required")
        return acli.emit(
            service.set_status(
                s,
                a.agent,
                "paused" if c == "pause" else "active",
                a.reason or f"{c} by user",
                "user",
            )
        )
    return acli.fail(f"unknown agents command {c}")


def scan_traders(
    s: Session,
    src: Any,
    want_1m: bool,
    run_id: str,
    on_step: Callable[[str], None] = lambda _agent: None,
) -> list[dict[str, Any]]:
    """Scan every trader's strategies of one timeframe (1m intraday or 1d daily) into a run."""
    scans = []
    for agent in TRADERS:
        on_step(agent)
        for hz in AGENTS[agent].horizons:
            if not any((x.timeframe == "1m") == want_1m for x in strategies_of(agent, hz)):
                continue
            res = service.scan(s, _Filtered(src, want_1m), agent, hz, run_id, _adopted(s))
            scans.append(
                {
                    "agent": agent,
                    "horizon": hz,
                    "candidates": len(res["candidates"]),
                    "strategies": res["strategies"],
                }
            )
    return scans


def run_code_only(
    s: Session,
    when: str,
    force: bool = False,
    src: Any = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """The whole pipeline without an LLM (timers): scan every trader -> consensus -> submit.
    ``src``/``now`` replay a past session (dry runs); default = today's live data."""
    from retcom_market.agents.livesource import LiveSource

    now = now or utc_now()
    today = now.astimezone(IST).date()
    if today.weekday() >= 5 and not force:
        return {"skipped": "weekend"}
    if when == "daily" and src is None:  # close paper trades on today's bars first
        acli.update_paper(s)
    rid = store.new_run(s, "intraday" if when == "intraday" else "eod", now)
    acli.save_regime(s, rid)
    acli.save_news_check(s, rid, "intraday" if when == "intraday" else "swing")
    scans = scan_traders(s, src or LiveSource(today), when == "intraday", rid)
    decisions = service.run_consensus(s, rid, red_flags(s))
    cfg = load_risk_config()
    sub = service.submit(s, rid, cfg, default_rules(), now)
    paused = service.drawdown_guard(s, cfg, now)
    reviewed = None
    if when == "daily":
        from retcom_market.agents import review

        rv = review.review(s, now, apply=True)  # Gate 6 scores + drift suspensions (logged)
        reviewed = [x for x in rv["items"] if x.get("action") or x.get("gate6")]
    blind = sum(
        str(x.get("skipped", "")).startswith("data:") for sc in scans for x in sc["strategies"]
    )
    note = f"code-only {when}: {len(sub['published'])} published, {blind} without data"
    store.finish_run(s, rid, "ok", note)
    return {
        "run_id": rid,
        "when": when,
        "scans": scans,
        "decisions": [service.decision_json(d) for d in decisions],
        "submit": sub,
        "paused_agents": paused,
        "review": reviewed,
    }


class _Filtered:
    """Only strategies of the timeframe this run handles (1m intraday vs 1d daily)."""

    def __init__(self, src: Any, want_1m: bool) -> None:
        self.src, self.want_1m = src, want_1m

    def run(self, strat: Any, params: Any) -> service.SourceResult:
        if (strat.timeframe == "1m") != self.want_1m:
            return service.SourceResult(None, skipped="other timeframe run")
        res: service.SourceResult = self.src.run(strat, params)
        return res


def cmd_context(s: Session, a: argparse.Namespace) -> int:
    return acli.emit(service.context(s, a.run))


def cmd_consensus(s: Session, a: argparse.Namespace) -> int:
    if a.consensus_cmd == "show":
        rows = s.scalars(select(db.Decision).where(db.Decision.run_id == a.run)).all()
        return acli.emit({"run_id": a.run, "decisions": [service.decision_json(d) for d in rows]})
    if a.consensus_cmd == "run":
        rows = service.run_consensus(s, a.run, red_flags(s))
        return acli.emit({"run_id": a.run, "decisions": [service.decision_json(d) for d in rows]})
    drops: dict[str, str] = {}
    for x in a.drop:
        did, _, why = x.partition(":")
        if not why.strip():
            return acli.fail("--drop needs DECISION_ID:REASON")
        drops[did.strip()] = why.strip()[:280]
    return acli.emit(
        service.submit(s, a.run, load_risk_config(), default_rules(), utc_now(), drops)
    )


def cmd_strategy(s: Session, a: argparse.Namespace) -> int:
    if a.strategy_cmd == "list":
        out = []
        for strat in REGISTRY.values():
            if a.agent and strat.agent != canonical(a.agent):
                continue
            m = meta(strat)
            out.append(
                {
                    "strategy_id": strat.id,
                    "agent": m.agent,
                    "horizon": m.horizon,
                    "instrument": m.instrument,
                    "timeframe": m.timeframe,
                    "versions": [
                        {
                            "version": v.version,
                            "status": v.status,
                            "params": v.params,
                            "metrics": v.metrics or {},
                            "status_note": v.status_note,
                            "status_at": v.status_at,
                        }
                        for v in lifecycle.versions(s, strat.id)
                    ],
                }
            )
        return acli.emit({"strategies": out})
    if a.strategy_cmd == "backtest":
        return _cmd_backtest(s, a)
    if a.strategy_cmd == "propose":
        if not (a.id and a.note):
            return acli.fail("propose needs --id --note and --param name=value")
        try:
            kv = dict(x.split("=", 1) for x in a.param)
            row = lifecycle.new_version(
                s,
                REGISTRY[a.id],
                {k: Decimal(v) for k, v in kv.items()},
                status="candidate",
                note=a.note,
            )
        except (ValueError, ArithmeticError) as e:
            return acli.fail(f"bad params: {e}")
        return acli.emit(
            {
                "strategy_id": a.id,
                "version": row.version,
                "status": row.status,
                "params": row.params,
            }
        )
    if not (a.id and a.version and a.to):
        return acli.fail("decide needs --id --version --to")
    row = lifecycle.move(s, a.id, a.version, a.to, actor="user", note=a.note or f"user: {a.to}")
    return acli.emit({"strategy_id": row.strategy_id, "version": row.version, "status": row.status})


def _cmd_backtest(s: Session, a: argparse.Namespace) -> int:
    """Backtest a version on the fixed split (heavy: run when sysinfo is not HIGH)."""
    from retcom_market.agents import backtest as abt
    from retcom_market.md.settings import MdSettings
    from retcom_market.strategies import data as sdata
    from retcom_market.strategies import evaluate
    from retcom_market.strategies.__main__ import DEFAULT_START, WF, _engine
    from retcom_market.strategies.livesource import lots as _lots

    if not a.id:
        return acli.fail("backtest needs --id")
    strat = REGISTRY[a.id]
    lifecycle.ensure_versions(s, strat)
    vs = [v for v in lifecycle.versions(s, a.id) if v.status != "retired"]
    version = a.version or (vs[0].version if vs else None)
    if version is None:
        return acli.fail("no live version to backtest")
    w = abt.windows(strat, DEFAULT_START[strat.style])
    end = w["test"][1] if a.final else w["validate"][1]
    eng = _engine()
    check = a.universe if a.universe != "fo" else None
    first = DEFAULT_START[strat.style]
    if check == "real_options":
        from retcom_market.md.optioncheck import OptionStore, first_day
        from retcom_market.strategies import realopt

        store_ = OptionStore(MdSettings().data_dir())
        begin = first_day(store_, "NIFTY")
        if a.final or a.walk_forward or not realopt.supports(strat):
            return acli.fail("--universe real_options: option strategies, normal windows only")
        if begin is None:
            return acli.fail("no checked option history yet: run md options fetch, then check")
        first = max(first, begin)
        w = abt.windows(strat, first)
    if check == "wide":
        from retcom_market.strategies import wide

        if a.final or a.walk_forward or not wide.supports(strat):
            return acli.fail("--universe wide: daily price-based strategies, normal windows only")
        data = wide.build(eng, MdSettings().data_dir(), w["develop"][0], end)
    else:
        data = sdata.build(
            eng,
            MdSettings().data_dir(),
            w["develop"][0],
            end,
            with_minute=strat.timeframe == "1m",
            fundamentals_mode="require",
            lots=_lots(eng),
        )
    if "NIFTY" not in data.index:
        return acli.fail("no NIFTY history loaded yet")
    rules = load_rules()
    model: dict[str, Any] = {}
    if check == "real_options":  # the same months on modelled prices, to see the difference
        modelled = abt.EngineRunner(data, rules)
        vp = s.get(db.StrategyVersion, (strat.id, version))
        pv = {k: Decimal(str(v)) for k, v in ((vp.params if vp else None) or {}).items()}
        for split in ("develop", "validate"):
            rep, n = modelled.report(strat, *w[split], pv, False)
            model[split] = {"trades": n, "expectancy_r": rep.get("expectancy_r")}
        data.real_options = realopt.RealOptions(store_)
    cov = sdata.coverage(data)
    vrow = s.get(db.StrategyVersion, (strat.id, version))
    params = dict(vrow.params) if vrow is not None else {}
    lin = evaluate.lineage(
        strat.id,
        params,
        cov,
        data=data,
        strategy=strat,
        sim_rules=rules.sim,
        window={
            "start": w["develop"][0],
            "end": end,
            "warm_up_start": sdata.warm_start(w["develop"][0]),
        },
    )
    pbo, extra = None, {"coverage": cov, "lineage": lin}
    if a.walk_forward:
        tr, te, pu = abt.WF_FIT.get(strat.style, WF[strat.style])
        wf = evaluate.walk_forward(strat, data, rules, *w["develop"], tr, te, pu)
        pbo = wf.pbo
        extra["walk_forward"] = {
            "pbo": wf.pbo,
            "wfe": wf.wfe,
            "n_variants": wf.n_variants,
            "chosen_params": wf.chosen,
        }
    out = abt.evaluate_version(
        s,
        abt.EngineRunner(data, rules, n_variants=max(1, len(lifecycle.versions(s, strat.id)))),
        strat,
        version,
        first_day=first,
        final=a.final,
        pbo=pbo,
        extra=json.loads(json.dumps(extra, default=str)),
        check=check,
    )
    if check == "real_options" and data.real_options is not None and vrow is not None:
        seen = {"model_same_period": model, "prices": data.real_options.describe()}
        found = {**(vrow.metrics or {})[check], **json.loads(json.dumps(seen, default=str))}
        vrow.metrics = {**(vrow.metrics or {}), check: found}
        out[check] = found
    return acli.emit(out)


def cmd_research(s: Session, a: argparse.Namespace) -> int:
    if a.research_cmd == "list":
        rows = s.scalars(
            select(db.ResearchRequest)
            .where(db.ResearchRequest.status != "done")
            .order_by(db.ResearchRequest.id)
        ).all()
        return acli.emit(
            {
                "requests": [
                    {
                        "id": r.id,
                        "agent": r.agent,
                        "horizon": r.horizon,
                        "text": r.text,
                        "status": r.status,
                        "created_at": r.created_at,
                    }
                    for r in rows
                ]
            }
        )
    row = s.get(db.ResearchRequest, a.id) if a.id else None
    if row is None:
        return acli.fail("unknown --id")
    row.status, row.result = "done", a.result[:1000]
    s.flush()
    return acli.emit({"id": row.id, "status": row.status})


HANDLERS = {
    "agents": cmd_agents,
    "context": cmd_context,
    "consensus": cmd_consensus,
    "strategy": cmd_strategy,
    "research": cmd_research,
}
