"""A small fake market and a fake model provider for the session tests."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from datetime import time as dtime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from retcom_market.advisor import cli as acli
from retcom_market.advisor import db, store
from retcom_market.advisor.indicators import Bar
from retcom_market.agents import cli as agents_cli
from retcom_market.agents import lifecycle
from retcom_market.agents.service import SourceResult
from retcom_market.jobs.config import load_jobs
from retcom_market.jobs.worker import Worker
from retcom_market.llm.config import default_cfg as llm_cfg
from retcom_market.llm.openrouter import OpenRouter
from retcom_market.llm.router import ModelRouter
from retcom_market.md.settings import MdSettings
from retcom_market.news import db as ndb
from retcom_market.research import phase as ph
from retcom_market.research import session as rs
from retcom_market.research import stages, view
from retcom_market.strategies.base import Signal, Strategy
from retcom_market.strategies.engine import Dataset

JOBS = load_jobs()
FRI_EVENING = datetime(2026, 12, 18, 12, 30, tzinfo=UTC)  # 18:00 IST, a trading day
SAT_MORNING = datetime(2026, 12, 19, 4, 30, tzinfo=UTC)
D = Decimal
FUND = {
    "revenue_cr": "1000", "revenue_prev_cr": "850", "ebit_cr": "250", "pat_cr": "180",
    "cfo_cr": "200", "equity_cr": "900", "total_debt_cr": "100", "interest_cr": "10",
    "shares_cr": "10", "period_end": "2026-09-30", "filed_on": date(2026, 11, 10),
}  # fmt: skip
SYMS = ("AAA", "BBB", "CCC")


def bars(end: date, n: int, drift: float, base: float = 300.0) -> list[Bar]:
    days: list[date] = []
    d = end
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d -= timedelta(days=1)
    out = []
    for i, day in enumerate(reversed(days)):
        c = D(str(round(base * (1 + drift) ** i + 4 * math.sin(i / 4), 2)))
        ts = datetime.combine(day, dtime(0, 0), ph.IST).astimezone(UTC)
        out.append(Bar(ts, c, c + 2, c - 2, c, 1_000_000))
    return out


def dataset(day: date) -> Dataset:
    return Dataset(
        daily={s: bars(day, 460, 0.001 * (i + 1)) for i, s in enumerate(SYMS)}
        | {"OLD": bars(day - timedelta(days=9), 460, 0.01)},
        index={"NIFTY": bars(day, 460, 0.001, 20000), "INDIAVIX": bars(day, 460, 0.0, 14)},
        fundamentals={s: [FUND] for s in SYMS},
        fundamentals_meta={"sha256": "ab" * 32},
    )


class Source:
    """Fake market data: one swing_ft signal on AAA unless ``signals`` is empty."""

    def __init__(self, day: date, now: datetime, signals: tuple[str, ...]) -> None:
        self.day, self.now, self.signals = day, now, signals

    def dataset(self) -> Dataset:
        return dataset(self.day)

    def run(self, strat: Strategy, params: Mapping[str, Decimal]) -> SourceResult:
        syms = self.signals if strat.id == "swing_ft" else ()
        sigs = [
            Signal(x, "buy", "stop", D(480), D("461.10"), ((D(518), 50), (D(537), 50)), 3, 20,
                   "delivery", ("52-week high on 2x volume",))
            for x in syms
        ]  # fmt: skip

        def build(x: Signal, snap: str) -> dict[str, Any]:
            return {
                "strategy_id": strat.id, "timeframe": "swing",
                "instrument": {"exchange": "NSE", "symbol": x.symbol, "segment": "delivery",
                               "sector": "it"},
                "side": x.side, "entry_type": x.entry_type, "entry": str(x.entry),
                "stop_loss": str(x.stop),
                "targets": [{"price": str(p), "pct_qty": q} for p, q in x.targets],
                "valid_until": (self.now + timedelta(days=3)).isoformat(), "atr": "12",
                "holding_days_max": 20, "snapshot_ids": [snap], "as_of": self.now.isoformat(),
                "impact_cost_pct": "0.01",
            }  # fmt: skip

        return SourceResult(self.now, sigs, build, {"news_mode": "proxy"})


def agent_answer(pack: dict[str, Any], ideas: list[dict[str, Any]]) -> dict[str, Any]:
    ev = [e for e in pack["evidence"] if e["symbol"] != "MARKET"][:1]
    return {
        "market_view": "The trend is steady.",
        "views": [{"symbol": e["symbol"].split(",")[0], "bias": "bull", "strength": 0.6,
                   "horizon": "swing", "evidence_ids": [e["id"]], "why": "Trend is up."}
                  for e in ev],
        "reviews": [{"candidate_id": c["candidate_id"], "keep": True, "bias": "bull",
                     "strength": 0.7, "why": "Fits the regime."} for c in pack["candidates"]],
        "ideas": ideas, "risks": ["Results season is near."], "missing_data": [],
        "confidence": "medium",
    }  # fmt: skip


def idea(sid: str, kind: str = "param_change", text: str = "Wider stops suit this market.",
         **params: float) -> dict[str, Any]:  # fmt: skip
    return {"kind": kind, "strategy_id": sid, "hypothesis": text,
            "params": [{"name": k, "value": v} for k, v in params.items()]}  # fmt: skip


class Models:
    """The provider: answers by the shape of the requested schema. ``down`` agents get a 503."""

    def __init__(self) -> None:
        self.ideas: dict[str, list[dict[str, Any]]] = {}
        self.down: set[str] = set()
        self.packs: list[dict[str, Any]] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        ids = {m for r in llm_cfg().roles.values() for m in r.models}
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [
                {"id": m, "context_length": 9, "supported_parameters": ["structured_outputs"],
                 "pricing": {"prompt": "0", "completion": "0"}} for m in ids]})  # fmt: skip
        body = json.loads(req.content)
        name = body["response_format"]["json_schema"]["name"]
        pack = json.loads(body["messages"][1]["content"])
        self.packs.append(pack)
        who = pack.get("agent", name)
        if who in self.down or "all" in self.down:
            return httpx.Response(503, json={})
        if name == "AgentOut":
            out: dict[str, Any] = agent_answer(pack, self.ideas.get(who, []))
        elif name == "ReviewerOut":
            out = {"overall": "Small samples.", "paper_note": "", "next_questions": [],
                   "findings": [{"hypothesis_id": t["hypothesis_id"], "reading": "Weak edge.",
                                 "concerns": []} for t in pack["tests"]]}  # fmt: skip
        else:
            out = {"headline": "No idea qualified.", "summary": "The gates did their job.",
                   "agreements": [], "disagreements": [], "risks": []}  # fmt: skip
        usage = {"prompt_tokens": 100, "completion_tokens": 50}
        choice = {"message": {"content": json.dumps(out)}, "finish_reason": "stop"}
        doc = {"model": body["models"][0], "usage": usage, "choices": [choice]}
        return httpx.Response(200, json=doc)


METRICS = {
    "in_sample": {"trades": 60, "win_rate": 0.5, "expectancy_r": 0.2, "profit_factor": 1.4},
    "out_of_sample": {"trades": 25, "win_rate": 0.48, "expectancy_r": 0.1, "profit_factor": 1.2},
    "passed_backtest_gates": False,
    "gate_reasons": ["out-of-sample PF 1.2 < 1.3"],
}


class World:
    def __init__(self, engine: Engine, mp: pytest.MonkeyPatch, tmp: Path, now: datetime) -> None:
        self.engine, self.t = engine, now
        self.signals: tuple[str, ...] = ("AAA",)
        self.models = Models()
        self.key: str | None = "sk-test"
        self.current = (3, 3)
        self.commands: list[list[str]] = []
        self.on_command: Callable[[list[str]], None] = self.save_metrics
        (tmp / "loadavg").write_text("0.05 0.05 0.05 1/100 1\n")
        (tmp / "meminfo").write_text("MemTotal: 6000000 kB\nMemAvailable: 4000000 kB\n")
        self.tmp = tmp
        self.worker = self.new_worker()
        self.add_news("AAA wins a large order", ["AAA"])
        cl = OpenRouter(llm_cfg().openrouter, None, httpx.MockTransport(self.models))

        def router(eng: Engine) -> ModelRouter:
            cl._key = SecretStr(self.key) if self.key else None
            return ModelRouter(eng, cl, now=lambda: self.t, sleep=lambda _s: None)

        mp.setattr(stages, "_router", router)
        mp.setattr(stages, "_source", lambda day: Source(day, self.t, self.signals))
        mp.setattr(stages, "bars_current", lambda *_a: self.current)
        mp.setattr(stages, "run_bounded", self.run_bounded)
        mp.setattr(acli, "save_regime", self.regime)
        mp.setattr(acli, "save_news_check", self.news)
        mp.setattr(agents_cli, "red_flags", lambda _s: lambda _x: [])

    def add_news(self, title: str, symbols: list[str]) -> None:
        with Session(self.engine) as s, s.begin():
            src = s.scalars(select(ndb.Source)).first()
            if src is None:
                src = ndb.Source(
                    key="nse", name="NSE", kind="rss", url="https://x", region="IN", tier=1,
                    interval_s=60, enabled=True, last_success_at=self.t,
                )  # fmt: skip
                s.add(src)
                s.flush()
            s.add(ndb.Item(
                source_id=src.id, external_id=title, url="https://x", url_hash=title[:64],
                title=title, summary="", published_at=self.t - timedelta(hours=2),
                published_estimated=False, fetched_at=self.t, region="IN", tier=1,
                raw_categories=[], categories=["orders"], impact="high", impact_reason="",
                sectors=[], symbols=symbols))  # fmt: skip

    def new_worker(self) -> Worker:
        return Worker(self.engine, MdSettings(), JOBS, None, name=f"w{self.t:%H%M%S}",
                      now=lambda: self.t, proc=self.tmp)  # fmt: skip

    def regime(self, s: Session, rid: str) -> None:
        store.save_snapshot(
            s, kind="regime", source="t", as_of=self.t, run_id=rid,
            payload={"trend": "up", "vix": "13", "nifty_bar_date": "2026-12-18",
                     "allowed_styles": {"long_breakout": "full", "mean_reversion_long": "full",
                                        "long_term_add": "full"}},
        )  # fmt: skip

    def news(self, s: Session, rid: str, _scope: str) -> None:
        store.save_snapshot(s, kind="news_check", source="t", as_of=self.t, run_id=rid,
                            payload={"event_mode": "normal"})  # fmt: skip

    def run_bounded(self, _ctx: Any, argv: list[str], _timeout: int, _note: str) -> list[str]:
        self.commands.append(argv)
        self.on_command(argv)
        return []

    def save_metrics(self, argv: list[str]) -> None:
        if "backtest" not in argv:
            return
        sid, v = argv[argv.index("--id") + 1], int(argv[argv.index("--version") + 1])
        with Session(self.engine) as s, s.begin():
            row = s.get(db.StrategyVersion, (sid, v))
            assert row is not None
            row.metrics = {**METRICS, "evaluated_at": self.t.isoformat()}

    # -- driving -----------------------------------------------------------------------------
    def start(self, key: str = "click-0001", user: int = 1) -> tuple[str, bool]:
        return rs.create(self.engine, JOBS, user_id=user, key=key, now=self.t)

    def spin(self, n: int = 40, until: Callable[[], bool] | None = None) -> None:
        for _ in range(n):
            self.worker.step()
            for r in list(self.worker.running.values()):
                assert r.thread is not None
                r.thread.join(timeout=20)
            self.t += timedelta(seconds=90)  # past the retry pause of a failed job
            if (until or (lambda: not self.live()))():
                return

    def live(self) -> bool:
        with Session(self.engine) as s:
            return rs.active_id(s) is not None

    def see(self, sid: str) -> dict[str, Any]:
        with Session(self.engine) as s:
            return view.session(s, sid, self.t)

    def status(self, sid: str) -> dict[str, str]:
        return {x["key"]: x["status"] for x in self.see(sid)["stages"]}

    def rows(self, model: Any) -> list[Any]:
        with Session(self.engine) as s:
            return list(s.scalars(select(model)))

    def versions(self, sid: str) -> list[db.StrategyVersion]:
        with Session(self.engine) as s:
            return lifecycle.versions(s, sid)
