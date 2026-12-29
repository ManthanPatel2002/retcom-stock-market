"""What each step of a session does. The worker runs ``run_stage`` in a job thread.

A step returns a ``Commit``: its database effects. They are saved together with the step's result
in one transaction that locks the stage row at its end, so a job that runs twice (restart, lost
lease) changes nothing the second time. Downloads, model calls and backtests run before it."""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, cast

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor import cli as acli
from retcom_market.advisor import db, store
from retcom_market.advisor.risk import load_risk_config
from retcom_market.advisor.rules import default_rules
from retcom_market.agents import cli as agents_cli
from retcom_market.agents import lifecycle, service
from retcom_market.agents.catalog import meta, strategies_of
from retcom_market.agents.livesource import LiveSource
from retcom_market.agents.registry import AGENTS, TRADERS
from retcom_market.jobs import resources
from retcom_market.jobs.handlers import Ctx, JobStopped, bounded_argv, run_bounded
from retcom_market.llm.config import Role
from retcom_market.llm.errors import LlmError
from retcom_market.llm.router import Answer, ModelRouter
from retcom_market.md import bulk
from retcom_market.md import db as mdb
from retcom_market.news import query as nq
from retcom_market.research import agents as ra
from retcom_market.research import evidence, view
from retcom_market.research import phase as ph
from retcom_market.research import session as rs
from retcom_market.research.config import ResearchCfg, default_cfg
from retcom_market.strategies.base import check_params
from retcom_market.strategies.templates import REGISTRY

Result = dict[str, Any]
log = logging.getLogger("retcom_market.research")
FUND_MAX_AGE_DAYS = 45  # the fundamentals file is refreshed weekly
PROVIDER_MAX_AGE = timedelta(minutes=90)  # provider health runs every 30 minutes
NEWS_MAX_AGE = timedelta(hours=2)
SPARE_VERSIONS = 1  # untested versions picked up when the agents propose nothing


class StageError(RuntimeError):
    """The step cannot be done and trying again now would not help. The text is shown."""


class StageP(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: Annotated[str, Field(pattern=r"^[0-9a-f\-]{36}$")]
    stage: Annotated[str, Field(pattern=r"^[a-z_]{2,20}(:[a-z0-9\-]{1,30})?$")]
    attempt: Annotated[int, Field(ge=1, le=100)]


@dataclass(frozen=True)
class Info:
    """The session as the step sees it (plain values: no open transaction)."""

    id: str
    run_id: str | None
    market: ph.Market


@dataclass(frozen=True)
class Env:
    ctx: Ctx
    cfg: ResearchCfg
    info: Info
    key: str
    now: datetime


Commit = Callable[[Session], Result]
Step = Callable[[Env], Commit]


def _router(engine: Engine) -> ModelRouter:
    return ModelRouter(engine)


def _source(day: date) -> LiveSource:
    return LiveSource(day)


# -- readiness ---------------------------------------------------------------------------------
def _check(name: str, status: str, detail: str) -> dict[str, str]:
    return {"name": name, "status": status, "detail": detail}


def bars_current(engine: Engine, data_dir: Path, day: date) -> tuple[int, int]:
    """(symbols whose stored daily bars reach ``day``, symbols in the F&O universe)."""
    jobs = bulk.fo_stock_jobs(engine)
    n = sum(
        1
        for j in jobs
        if not bulk.load(data_dir / "hist", j.exchange, "ONE_DAY", j.token,
                         day - timedelta(days=1), day)
        .filter(_on_day(day)).is_empty()
    )  # fmt: skip
    return n, len(jobs)


def _on_day(day: date) -> Any:
    import polars as pl

    return pl.col("ts").dt.convert_time_zone("Asia/Kolkata").dt.date() == day


def _age(now: datetime, then: datetime | None) -> timedelta | None:
    return None if then is None else now - then


def _check_providers(s: Session, now: datetime) -> dict[str, str]:
    rows = [r for r in s.scalars(select(mdb.ProviderStatus)) if r.enabled]
    if not rows:
        return _check("Data providers", "warn", "no health record yet")
    age = _age(now, max(r.updated_at for r in rows))
    bad = [r.provider for r in rows if r.state not in ("ok", "healthy", "ready")]
    if age is not None and age > PROVIDER_MAX_AGE:
        return _check("Data providers", "warn", "last health check is over 90 minutes old")
    if bad:
        return _check("Data providers", "warn", f"not healthy: {', '.join(sorted(bad)[:6])}")
    return _check("Data providers", "ok", f"{len(rows)} healthy")


def _check_news(s: Session, now: datetime) -> dict[str, str]:
    rows = [h for h in nq.source_health(s) if h.enabled]
    last = max((h.last_success_at for h in rows if h.last_success_at), default=None)
    down = [h.key for h in rows if h.consecutive_failures]
    if last is None or now - last > NEWS_MAX_AGE:
        return _check("News feed", "warn", "no source updated in the last 2 hours")
    if down:
        return _check("News feed", "warn", f"{len(down)} of {len(rows)} sources failing")
    return _check("News feed", "ok", f"{len(rows)} sources up to date")


def _check_chains(s: Session, now: datetime) -> dict[str, str]:
    last = s.scalar(select(func.max(mdb.ChainSnapshot.ts)))
    if last is None:
        return _check("Option chains", "warn", "none stored: option structures cannot be judged")
    old = now - last > timedelta(days=4)
    return _check("Option chains", "warn" if old else "ok", f"latest from {last:%d %b %H:%M} UTC")


def _check_fundamentals(data_dir: Path, now: datetime) -> dict[str, str]:
    from retcom_market.strategies.data import FUND_FILE

    p = data_dir / FUND_FILE
    if not p.is_file():
        return _check("Fundamentals", "warn", "no fundamentals file")
    days = int((now.timestamp() - p.stat().st_mtime) // 86400)
    return _check("Fundamentals", "ok" if days <= FUND_MAX_AGE_DAYS else "warn",
                  f"file is {days} days old")  # fmt: skip


def _check_machine() -> dict[str, str]:
    try:
        snap = resources.read(Path("/proc"))
    except (OSError, ValueError):
        return _check("Computer", "warn", "load and memory could not be read")
    why = resources.gate(snap, 2.0, 500)
    return _check("Computer", "ok" if why is None else "warn", why or "enough free resources")


def _check_llm(router: ModelRouter) -> dict[str, str]:
    if not router.client.configured:
        return _check("Language models", "warn", str(LlmError("not_configured")))
    try:
        ready = {r: router.usable(r) for r in router.cfg.roles}
    except LlmError as e:
        return _check("Language models", "warn", str(e))
    empty = [r for r, m in ready.items() if not m]
    if empty:
        return _check("Language models", "warn", f"no model for: {', '.join(empty)}")
    n = len({m for ms in ready.values() for m in ms})
    return _check("Language models", "ok", f"{n} free models available")


def readiness(env: Env) -> Commit:
    ctx, now, m = env.ctx, env.now, env.info.market
    checks = [_check("Market", "ok" if m.trading_day else "warn", ph.LABEL[m.phase])]
    if m.calendar_note:
        checks.append(_check("Holiday calendar", "warn", m.calendar_note))
    ctx.check(20, "checking price data")
    have, total = bars_current(ctx.engine, ctx.settings.data_dir(), m.session_day)
    if total == 0:
        raise StageError("the instrument list is empty: run the master sync first")
    pct = 100 * have // total
    checks.append(
        _check("Daily prices", "ok" if pct >= env.cfg.min_bars_current_pct else "warn",
               f"{have} of {total} stocks have the {m.session_day:%d %b} session")
    )  # fmt: skip
    with Session(ctx.engine) as s:
        checks += [_check_providers(s, now), _check_news(s, now), _check_chains(s, now)]
        open_n = s.scalar(
            select(func.count()).select_from(db.Recommendation)
            .where(db.Recommendation.status.in_(store.OPEN))
        )  # fmt: skip
    checks.append(_check("Open paper positions", "ok", f"{open_n or 0}, watched as usual"))
    checks.append(_check_fundamentals(ctx.settings.data_dir(), now))
    checks.append(_check_machine())
    ctx.check(80, "checking language models")
    router = _router(ctx.engine)
    checks.append(_check_llm(router))
    models = router.registry() if router.client.configured else []
    return lambda _s: {"checks": checks, "bars_current": [have, total], "models": models}


# -- refresh -----------------------------------------------------------------------------------
def refresh(env: Env) -> Commit:
    ctx, day = env.ctx, env.info.market.session_day
    data_dir = ctx.settings.data_dir()
    have, total = bars_current(ctx.engine, data_dir, day)
    before, ran, failed = have, False, False
    if 100 * have < env.cfg.refresh_below_pct * total:
        ran = True
        tail = ["-m", "retcom_market.md", "bulk", "--interval", "ONE_DAY"]
        try:
            run_bounded(ctx, bounded_argv(ctx.cfg, "research", [sys.executable, *tail]),
                        env.cfg.refresh_timeout_min * 60, "downloading daily prices")  # fmt: skip
        except JobStopped:
            raise
        except (RuntimeError, TimeoutError) as e:  # part of the list may have arrived
            log.warning("daily price download: %s", type(e).__name__)
            failed = True
        have, total = bars_current(ctx.engine, data_dir, day)
    if have == 0:
        why = "the price download failed" if failed else "the download brought nothing new"
        raise StageError(f"no daily prices for {day:%d %b}: {why}")
    if ran:
        ctx.check(90, "updating the coverage report")
        from retcom_market.gateway import coverage

        coverage.refresh(ctx.engine, data_dir, ctx.now)
    out = {"downloaded": ran, "stocks_current": have, "stocks_total": total,
           "stocks_added": have - before, "session_day": day.isoformat(),
           "download_failed": failed}  # fmt: skip
    return lambda _s: out


# -- scan and evidence -------------------------------------------------------------------------
def scan(env: Env) -> Commit:
    ctx, m, now = env.ctx, env.info.market, env.now

    def commit(s: Session) -> Result:
        rid = store.new_run(s, "research", now)
        problems: list[str] = []
        steps: tuple[tuple[str, Callable[[], object]], ...] = (
            ("market regime", lambda: acli.save_regime(s, rid)),
            ("news check", lambda: acli.save_news_check(s, rid, "swing")),
        )
        for label, fn in steps:
            ctx.check(10, label)
            try:
                with s.begin_nested():
                    fn()
            except Exception as e:  # a missing input is reported; submit() vetoes without it
                problems.append(f"{label} failed ({type(e).__name__})")
        src = _source(m.session_day)
        done = 0

        def step(agent: str) -> None:
            nonlocal done
            done += 1
            ctx.check(15 + done * 8, f"scanning: {AGENTS[agent].name}")

        scans = agents_cli.scan_traders(s, src, False, rid, step)
        if ph.intraday_window(ph.current(now), now):
            scans += agents_cli.scan_traders(s, _source(m.today), True, rid)
        ctx.check(60, "collecting evidence")
        sp = evidence.Specialists(src.dataset(), m, now)
        packs = {}
        for i, a in enumerate(TRADERS):
            ctx.check(60 + i * 7, f"evidence: {AGENTS[a].name}")
            pack = evidence.build(s, a, rid, sp, m, env.cfg)
            packs[a] = store.save_snapshot(
                s, kind=evidence.KIND, source=f"research:{a}", as_of=now, payload=pack, run_id=rid
            )
        sess = s.get(db.ResearchSession, env.info.id)
        if sess is not None:
            sess.run_id = rid
        skipped = sorted({f"{x['strategy_id']}: {x['skipped']}" for r in scans
                          for x in r["strategies"] if x.get("skipped")
                          and x["skipped"] != "other timeframe run"})  # fmt: skip
        return {
            "candidates": sum(r["candidates"] for r in scans),
            "strategies_run": sum(1 for r in scans for x in r["strategies"]
                                  if not x.get("skipped")),
            "strategies_skipped": skipped[:20],
            "problems": problems,
            "evidence": packs,
        }  # fmt: skip

    return commit


# -- agents ------------------------------------------------------------------------------------
def _pack(s: Session, sid: str, agent: str) -> tuple[str, dict[str, Any]]:
    st = s.get(db.ResearchStage, (sid, "scan"))
    snap_id = ((st.result if st else {}) or {}).get("evidence", {}).get(agent)
    snap = s.get(db.Snapshot, snap_id) if snap_id else None
    if snap is None:
        raise StageError("the evidence for this agent is missing")
    return snap.id, dict(snap.payload)


def _peer_views(s: Session, sid: str) -> dict[str, Any]:
    out = {}
    for a in ("fundamental-trader", "technical-trader"):
        st = s.get(db.ResearchStage, (sid, rs.agent_key(a)))
        if st is not None and st.status == "completed":
            out[AGENTS[a].name] = [
                {k: v[k] for k in ("symbol", "bias", "strength", "horizon", "why")}
                for v in st.result.get("views", [])
            ]
    return out


def _knowledge(agent: str) -> list[str]:
    """The knowledge files behind the strategies the agent reviewed."""
    refs = [k for x in strategies_of(agent) for k in service.knowledge_of(x)]
    return list(dict.fromkeys(refs))


def _usage(a: Answer[Any]) -> dict[str, Any]:
    return {"model": a.model, "requests": a.requests,
            "tokens": a.prompt_tokens + a.completion_tokens}  # fmt: skip


def _symbols(pack: dict[str, Any]) -> list[str]:
    names = [str(x["symbol"]) for x in pack["evidence"] if x["symbol"] != "MARKET"]
    return list(dict.fromkeys(y for x in names for y in x.split(",")))[:40]


def trader(env: Env) -> Commit:
    ctx, agent, sid = env.ctx, env.key.partition(":")[2], env.info.id
    with Session(ctx.engine) as s:
        snap_id, pack = _pack(s, sid, agent)
        if agent == "fundtech-trader":
            pack["peer_views"] = _peer_views(s, sid)
    seen = {
        "symbols": _symbols(pack),
        "evidence_count": len(pack["evidence"]),
        "candidates": len(pack["candidates"]),
        "sources": sorted({str(x["source"]).split(":")[0] for x in pack["evidence"]})[:12],
    }
    if not pack["evidence"] and not pack["candidates"]:  # nothing to read: no model call
        nothing: Result = {k: [] for k in ("ideas", "views", "reviews", "risks")}
        nothing["missing_data"] = pack["missing"]
        nothing["checks"] = ["the model was not asked: there was no evidence to read"]
        return lambda _s: {**nothing, **seen}
    ctx.check(20, "asking the model")
    n = env.cfg.max_ideas_per_agent
    ans = _router(ctx.engine).ask(
        ra.ROLES[agent], ra.agent_prompt(agent, AGENTS[agent].name, n), ra.user_message(pack),
        ra.AgentOut, session_id=sid,
    )  # fmt: skip
    ctx.check(90, "checking the answer")
    checked = ra.check_agent(ans.value, pack, n)

    def commit(s: Session) -> Result:
        run_id = env.info.run_id
        if run_id is None:
            raise StageError("the scan has no run")
        rep = ra.to_report(agent, run_id, ctx.now(), checked, snap_id, _knowledge(agent))
        store.save_report(s, rep, ctx.now())
        return {**checked, **_usage(ans), **seen}

    return commit


# -- consensus ---------------------------------------------------------------------------------
def consensus(env: Env) -> Commit:
    ctx = env.ctx

    def commit(s: Session) -> Result:
        run_id = env.info.run_id
        if run_id is None:
            raise StageError("the scan has no run")
        now = ctx.now()
        market = ph.current(now)  # the phase now, not when the button was pressed
        decisions = service.run_consensus(s, run_id, agents_cli.red_flags(s))
        block = market.publish_block()
        cfg = load_risk_config()
        sub: dict[str, Any] = {"published": [], "vetoed": [], "agent_book": [], "errors": []}
        if block is None:
            sub = service.submit(s, run_id, cfg, default_rules(), now)
        else:
            for d in decisions:
                if d.status == "proposed":
                    d.status, d.reason = "not_published", f"watchlist: {block}. {d.reason}"[:600]
        paused = service.drawdown_guard(s, cfg, now)
        store.finish_run(s, run_id, "ok", f"research session: {len(sub['published'])} published")
        return {
            "decisions": len(decisions),
            "published": sub["published"],
            "vetoed": sub["vetoed"],
            "agent_book": sub["agent_book"],
            "errors": sub["errors"],
            "watchlist_reason": block or "",
            "paused_agents": paused,
        }

    return commit


# -- hypotheses --------------------------------------------------------------------------------
def _same(a: dict[str, Any], b: dict[str, Any]) -> bool:
    try:
        return {k: Decimal(str(v)) for k, v in a.items()} == {
            k: Decimal(str(v)) for k, v in b.items()
        }
    except ArithmeticError:
        return False


class _Filing:
    def __init__(self, s: Session, env: Env) -> None:
        self.s, self.env, self.sid = s, env, env.info.id
        stages = s.scalars(
            select(db.ResearchStage).where(db.ResearchStage.session_id == self.sid)
        ).all()
        self.stages = {x.key: x for x in stages}
        self.slots = env.cfg.max_backtests - sum(k.startswith("backtest:") for k in self.stages)
        self.counts: dict[str, int] = {}

    def add(self, agent: str, idea: dict[str, Any], status: str, reason: str = "",
            **kw: Any) -> None:  # fmt: skip
        self.counts[status] = self.counts.get(status, 0) + 1
        self.s.add(
            db.ResearchHypothesis(
                session_id=self.sid, created_at=self.env.now, agent=agent, kind=idea["kind"],
                strategy_id=idea["strategy_id"][:40], params=idea["params"],
                text=idea["hypothesis"][:1000], status=status, reason=reason[:500], **kw,
            )
        )  # fmt: skip

    def seen(self, agent: str, idea: dict[str, Any]) -> bool:
        h = db.ResearchHypothesis
        q = select(h).where(h.session_id == self.sid, h.agent == agent, h.kind == idea["kind"])
        self.s.flush()
        return any(
            x.strategy_id == idea["strategy_id"] and _same(x.params, idea["params"])
            and (idea["kind"] == "param_change" or x.text == idea["hypothesis"][:1000])
            for x in self.s.scalars(q)
        )  # fmt: skip

    def backtest(self, strategy_id: str, version: int) -> None:
        used = [int(k.split(":")[1]) for k in self.stages if k.startswith("backtest:")]
        n = max(used, default=0) + 1
        row = db.ResearchStage(
            session_id=self.sid, key=f"backtest:{n}", position=rs.BACKTEST_POS + n,
            title=f"Backtest {strategy_id} v{version}"[:80],
            agent=meta(REGISTRY[strategy_id]).agent,
            status="pending", attempt=1, note="", error="",
            result={"strategy_id": strategy_id, "version": version},
        )  # fmt: skip
        self.s.add(row)
        self.stages[row.key] = row
        self.slots -= 1

    def file(self, agent: str, idea: dict[str, Any]) -> None:
        if self.seen(agent, idea):
            return
        if idea["kind"] == "new_rule":
            text = idea["hypothesis"][:1000]
            req = db.ResearchRequest(created_at=self.env.now, agent=agent, text=text)
            self.s.add(req)
            self.s.flush()
            self.add(agent, {**idea, "strategy_id": "", "params": {}}, "backlog",
                     "needs new rules in code", request_id=req.id)  # fmt: skip
            return
        sid = idea["strategy_id"]
        strat = REGISTRY.get(sid)
        if strat is None or meta(strat).agent != agent:
            self.add(agent, idea, "rejected", "not one of this agent's strategies")
            return
        try:
            params = check_params(strat, {k: Decimal(v) for k, v in idea["params"].items()})
        except (ValueError, ArithmeticError):
            self.add(agent, idea, "rejected", "a parameter is unknown or out of range")
            return
        lifecycle.ensure_versions(self.s, strat)
        old = lifecycle.versions(self.s, sid)
        full = {**idea, "params": {k: str(v) for k, v in params.items()}}
        if self.seen(agent, full):
            return
        same = next((v for v in old if _same(v.params, full["params"])), None)
        n, cfg = len(old), self.env.cfg
        if same is not None:
            self.add(agent, full, "duplicate", f"same as v{same.version}", version=same.version,
                     trial_no=n)  # fmt: skip
        elif n >= cfg.max_versions_per_strategy:
            why = f"{n} versions tried already: another good result could be luck"
            self.add(agent, full, "rejected", why, trial_no=n)
        elif strat.timeframe not in cfg.backtest_timeframes:
            self.add(agent, full, "not_tested", trial_no=n,
                     reason="1-minute backtests take hours: run it by hand")  # fmt: skip
        elif self.slots <= 0:
            self.add(agent, full, "not_tested", trial_no=n,
                     reason=f"only {cfg.max_backtests} backtests run per session")  # fmt: skip
        else:
            row = lifecycle.new_version(
                self.s, strat, params, status="candidate",
                note=f"research session {self.sid[:8]}, {AGENTS[agent].name}: "
                f"{idea['hypothesis']}"[:300],
            )  # fmt: skip
            self.add(agent, full, "testing", version=row.version, trial_no=n + 1)
            self.backtest(sid, row.version)

    def untested(self) -> None:
        """No new idea to test: use a slot for a candidate version that was never backtested."""
        left = min(self.slots, SPARE_VERSIONS)
        for sid, strat in sorted(REGISTRY.items()):
            if left <= 0:
                return
            if strat.timeframe not in self.env.cfg.backtest_timeframes:
                continue
            for v in lifecycle.versions(self.s, sid):
                if v.status == "candidate" and not (v.metrics or {}).get("evaluated_at"):
                    self.backtest(sid, v.version)
                    left -= 1
                    break


def hypotheses(env: Env) -> Commit:
    def commit(s: Session) -> Result:
        f = _Filing(s, env)
        ideas: list[tuple[int, str, dict[str, Any]]] = []
        for a in rs.AGENT_ORDER:
            st = f.stages.get(rs.agent_key(a))
            if st is not None and st.status == "completed":
                ideas += [(i, a, x) for i, x in enumerate(st.result.get("ideas", []))]
        for _, a, idea in sorted(ideas, key=lambda x: x[0]):  # each agent's first idea first
            f.file(a, idea)
        if not any(k.startswith("backtest:") for k in f.stages):
            f.untested()
        return {
            "ideas": len(ideas),
            "by_status": f.counts,
            "backtests": sum(k.startswith("backtest:") for k in f.stages),
        }

    return commit


# -- backtest and evaluation -------------------------------------------------------------------
def _version(s: Session, r: dict[str, Any]) -> db.StrategyVersion:
    row = s.get(db.StrategyVersion, (r["strategy_id"], r["version"]))
    if row is None:
        raise StageError("the strategy version no longer exists")
    return row


def backtest(env: Env) -> Commit:
    """Develop + validate windows and a walk-forward grid for one version, in its own bounded
    process. The locked test window is never read here."""
    ctx = env.ctx
    with Session(ctx.engine) as s:
        st = s.get(db.ResearchStage, (env.info.id, env.key))
        r = dict(st.result) if st is not None else {}
        done = bool((_version(s, r).metrics or {}).get("evaluated_at"))
    if not done:  # a version is tested once; a retry after a crash reuses the saved result
        tail = ["-m", "retcom_market.advisor", "strategy", "backtest", "--id", r["strategy_id"],
                "--version", str(r["version"]), "--walk-forward"]  # fmt: skip
        run_bounded(ctx, bounded_argv(ctx.cfg, "backtest", [sys.executable, *tail]),
                    ctx.cfg.classes["backtest"].timeout_s, "backtest running")  # fmt: skip

    def commit(s: Session) -> Result:
        row = _version(s, r)
        if not (row.metrics or {}).get("evaluated_at"):
            raise StageError("the backtest saved no result")
        return {**r, "reused": done, **view.test_result(row)}

    return commit


def evaluation(env: Env) -> Commit:
    """Write each verdict onto its hypothesis. Pass or fail is the promotion gates' answer."""

    def commit(s: Session) -> Result:
        h = db.ResearchHypothesis
        out: dict[str, Any] = {"passed": [], "failed": [], "not_finished": []}
        for x in s.scalars(select(h).where(h.session_id == env.info.id, h.version.is_not(None))):
            if x.status == "duplicate":
                continue
            row = s.get(db.StrategyVersion, (x.strategy_id, x.version))
            name = f"{x.strategy_id} v{x.version}"
            if row is None or not (row.metrics or {}).get("evaluated_at"):
                x.status, x.reason = "not_tested", "the backtest did not finish"
                out["not_finished"].append(name)
                continue
            res = view.test_result(row)
            others = [v for v in lifecycle.versions(s, x.strategy_id) if v.version != x.version]
            champ = next((v for v in others if v.status in lifecycle.TRADING), None)
            if champ is not None:
                res["current"] = {"version": champ.version, "status": champ.status,
                                  "out_of_sample": view.brief(champ, "out_of_sample")}  # fmt: skip
            x.result, x.status = res, "passed" if res["passed"] else "failed"
            x.reason = "; ".join(res["reasons"])[:500]
            out[x.status].append(name)
        return out

    return commit


# -- written summaries -------------------------------------------------------------------------
def _ask[M: BaseModel](
    env: Env, role: Role, system: str, pack: dict[str, Any], out: type[M]
) -> Any:
    env.ctx.check(20, "asking the model")
    return _router(env.ctx.engine).ask(
        role, system, ra.user_message(pack), out, session_id=env.info.id
    )


def review(env: Env) -> Commit:
    with Session(env.ctx.engine) as s:
        tests = view.tests(s, env.info.id)
        paper = service.leaderboard(s, 90, env.now)
    pack = {"tests": tests, "paper_last_90_days": paper, "gates": view.gate_list()}
    if not tests and not any(x["agent_book"]["n"] for x in paper["items"]):
        out = {"overall": "No backtest finished and no paper trade closed, so there is nothing "
               "to explain yet.", "findings": [], "paper_note": "", "next_questions": [],
               "checks": [], "model": "", "requests": 0, "tokens": 0}  # fmt: skip
        return lambda _s: out
    a = _ask(env, "reviewer", ra.REVIEWER_TASK.format(rules=ra.RULES), pack, ra.ReviewerOut)
    v: ra.ReviewerOut = a.value
    ck = ra.Checker(pack)
    known = {x["hypothesis_id"] for x in tests}
    res = {
        "overall": ck.text(v.overall),
        "findings": [
            {"hypothesis_id": f.hypothesis_id, "reading": ck.text(f.reading),
             "concerns": ck.texts(f.concerns)}
            for f in v.findings if f.hypothesis_id in known
        ],
        "paper_note": ck.text(v.paper_note),
        "next_questions": ck.texts(v.next_questions),
        **_usage(a),
    }  # fmt: skip
    res["checks"] = ck.notes()
    return lambda _s: res


def advisor(env: Env) -> Commit:
    with Session(env.ctx.engine) as s:
        pack = view.advisor_pack(s, env.info.id, env.info.market)
    a = _ask(env, "advisor", ra.ADVISOR_TASK.format(rules=ra.RULES), pack, ra.AdvisorOut)
    v: ra.AdvisorOut = a.value
    ck = ra.Checker(pack)
    res = {
        "headline": ck.text(v.headline),
        "summary": ck.text(v.summary),
        "agreements": ck.texts(v.agreements),
        "disagreements": ck.texts(v.disagreements),
        "risks": ck.texts(v.risks),
        **_usage(a),
    }
    res["checks"] = ck.notes()
    return lambda _s: res


STEPS: dict[str, Step] = {
    "readiness": readiness,
    "refresh": refresh,
    "scan": scan,
    "agent": trader,
    "consensus": consensus,
    "hypotheses": hypotheses,
    "backtest": backtest,
    "evaluation": evaluation,
    "review": review,
    "advisor": advisor,
}


# -- entry point -------------------------------------------------------------------------------
class _Superseded(Exception):
    """Another run of this job finished first: this one's effects are rolled back."""


def _load(engine: Engine, p: StageP, now: datetime) -> Info | None:
    """The session, or None when this job is out of date (finished, retried or cancelled)."""
    with Session(engine) as s:
        sess = s.get(db.ResearchSession, p.session_id)
        st = s.get(db.ResearchStage, (p.session_id, p.stage))
        if sess is None or st is None or st.attempt != p.attempt or st.status in rs.TERMINAL:
            return None
        if sess.cancel_requested:
            raise JobStopped("stopped on request")
        m = ph.current(now)
        market = ph.Market(
            cast(ph.Phase, sess.phase), m.today, sess.session_day, sess.calendar_note
        )
        return Info(sess.id, sess.run_id, market)


def _save(engine: Engine, p: StageP, now: datetime, commit: Commit | None, error: str = "") -> bool:
    try:
        with Session(engine) as s, s.begin():
            result = commit(s) if commit is not None else None
            s.flush()
            st = s.get(db.ResearchStage, (p.session_id, p.stage), with_for_update=True,
                       populate_existing=True)  # fmt: skip
            if st is None or st.attempt != p.attempt or st.status in rs.TERMINAL:
                raise _Superseded
            st.finished_at, st.started_at = now, st.started_at or now
            st.note, st.error = "", error[:300]
            if result is None:
                st.status = "failed"
                rs.add_event(s, p.session_id, p.stage, f"{st.title}: {error}", now, "error")
            else:
                st.status, st.result = "completed", view.json_safe(result)
                rs.add_event(s, p.session_id, p.stage, f"{st.title}: completed", now)
    except _Superseded:
        return False
    return True


def run_stage(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    p = StageP.model_validate(raw)
    now = ctx.now()
    info = _load(ctx.engine, p, now)
    if info is None:
        return {"stage": p.stage, "status": "already finished"}
    env = Env(ctx, default_cfg(), info, p.stage, now)
    try:
        commit = STEPS[p.stage.partition(":")[0]](env)
        ctx.check(95, "saving")
        saved = _save(ctx.engine, p, ctx.now(), commit)
    except StageError as e:
        saved = _save(ctx.engine, p, ctx.now(), None, str(e))
        return {"stage": p.stage, "status": "failed", "saved": saved}
    except LlmError as e:
        if e.transient:
            raise  # the queue tries once more after a pause
        saved = _save(ctx.engine, p, ctx.now(), None, str(e))
        return {"stage": p.stage, "status": "failed", "saved": saved, "code": e.code}
    return {"stage": p.stage, "status": "completed", "saved": saved}
