"""Everything the scoreboard page shows: each strategy's backtest beside its real paper result,
new versions waiting for the user, and whether the daily jobs ran. Read-only."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from retcom_market.advisor import db
from retcom_market.agents import gates, improve, lifecycle
from retcom_market.agents.catalog import meta
from retcom_market.agents.registry import AGENTS
from retcom_market.md import db as mdb
from retcom_market.strategies.engine import IST
from retcom_market.strategies.templates import REGISTRY

D = Decimal
SCAN_NOTE = "code-only"  # agents.cli.run_code_only writes it on every paper scan
SCAN_TYPES = {"intraday": "intraday", "daily": "eod"}


def _q(x: Decimal | None, step: str = "0.01") -> str | None:
    return None if x is None else str(x.quantize(D(step)))


def paper(s: Session) -> dict[tuple[str, int], dict[str, Any]]:
    """Paper trades of every version, after charges. Open trades are counted, never valued."""
    rows = s.execute(
        select(
            db.Recommendation.strategy_id,
            db.Recommendation.strategy_version,
            db.PaperTrade.net_pnl,
            db.PaperTrade.r_multiple,
            db.PaperTrade.exit_at,
            db.PaperTrade.entry_at,
        ).join(db.PaperTrade, db.PaperTrade.rec_id == db.Recommendation.id)
    ).all()
    out: dict[tuple[str, int], dict[str, Any]] = {}
    for sid, ver, net, r, exit_at, entry_at in rows:
        x = out.setdefault(
            (str(sid), int(ver or 1)), {"rs": [], "net": D(0), "wins": 0, "open": 0, "last": None}
        )
        if net is not None and r is not None:
            x["rs"].append(D(str(r)))
            x["net"] += D(str(net))
            x["wins"] += int(net > 0)
            x["last"] = max(filter(None, (x["last"], exit_at)), default=None)
        elif entry_at is not None and exit_at is None:
            x["open"] += 1
    return out


def _paper_json(x: Mapping[str, Any] | None) -> dict[str, Any]:
    rs: Sequence[Decimal] = x["rs"] if x else ()
    n = len(rs)
    return {
        "closed": n,
        "open": x["open"] if x else 0,
        "wins": x["wins"] if x else 0,
        "win_rate_pct": _q(D(x["wins"]) / n * 100, "0.1") if x and n else None,
        "avg_r": _q(sum(rs, D(0)) / n) if n else None,
        "net_inr": _q(x["net"]) if x else "0.00",
        "last_exit_at": x["last"].isoformat() if x and x["last"] else None,
    }


def _bt(m: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not m or m.get("trades") is None:
        return None
    wr = m.get("win_rate")

    def num(k: str, step: str = "0.01") -> str | None:
        v = m.get(k)
        return None if v is None else _q(D(str(v)), step)

    return {
        "trades": int(m["trades"]),
        "avg_r": num("expectancy_r"),
        "profit_factor": num("profit_factor"),
        "max_drawdown_pct": num("max_drawdown_pct"),
        "win_rate_pct": None if wr is None else _q(D(str(wr)) * 100, "0.1"),
    }


def light(status: str, p: Mapping[str, Any], bt: Mapping[str, Any] | None) -> tuple[str, str]:
    """(colour code, plain words) for one version. Never "good" on fewer trades than Gate 6 asks."""
    g = gates.load()
    need_n, drift_n = int(g["gate6_paper"]["min_trades"]), int(g["drift"]["min_trades"])
    if status == "suspended":
        return "bad", "Stopped: the paper results fell below the backtest."
    if status not in lifecycle.TRADING:
        return "idle", "Not trading."
    n = int(p["closed"])
    if n < drift_n:
        return "wait", f"Too early to judge: {n} of {need_n} closed trades."
    avg = D(p["avg_r"] or "0")
    if avg <= 0:
        return "bad", "Losing on paper."
    want = D(bt["avg_r"]) if bt and bt["avg_r"] is not None else None
    if want is not None and avg < want / 2:
        return "warn", "Winning on paper, but less than half of the backtest."
    if n < need_n:
        return "wait", f"Winning so far, too early to trust: {n} of {need_n} closed trades."
    return "good", "Winning on paper, near or above the backtest."


def _check(m: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """A second test of the same rules (backtest.Check): shown, never a gate."""
    if not m:
        return None
    return {"backtest": _bt(m.get("out_of_sample")), "holds": bool(m.get("holds"))}


def _version(v: db.StrategyVersion, p: Mapping[str, Any] | None) -> dict[str, Any]:
    m = v.metrics or {}
    pj, oos = _paper_json(p), _bt(m.get("out_of_sample"))
    code, text = light(v.status, pj, oos)
    return {
        "version": v.version,
        "status": v.status,
        "validation": lifecycle.validation_label(v.status),
        "since": v.status_at.isoformat() if v.status_at else None,
        "note": v.status_note or "",
        "params": {k: str(x) for k, x in (v.params or {}).items()},
        "gates_passed": bool(m.get("passed_backtest_gates")),
        "synthetic": bool(m.get("synthetic")),
        "backtest": oos,
        "wide": _check(m.get("wide")),
        "real_options": _check(m.get("real_options")),
        "paper": pj,
        "light": code,
        "reading": text,
    }


def _blind(notes: str | None) -> int:
    """Strategies that got no prices in a scan, from the run's note."""
    m = re.search(r"(\d+) without data", notes or "")
    return int(m.group(1)) if m else 0


def daily_loop(s: Session, now: datetime) -> dict[str, Any]:
    """When the unattended jobs last ran, so a silent failure is visible."""
    scans = {}
    for when, kind in SCAN_TYPES.items():
        r = s.scalars(
            select(db.Run)
            .where(db.Run.type == kind, db.Run.notes.like(f"{SCAN_NOTE} {when}%"))
            .order_by(db.Run.started_at.desc())
            .limit(1)
        ).first()
        ideas = taken = 0
        if r is not None:
            ideas = s.scalar(select(func.count()).where(db.AgentCandidate.run_id == r.id)) or 0
            taken = s.scalar(select(func.count()).where(db.Recommendation.run_id == r.id)) or 0
        scans[when] = {
            "at": r.started_at.isoformat() if r else None,
            "ideas": ideas,
            "taken": taken,
            "without_data": _blind(r.notes if r else ""),
        }
    c = mdb.ChainSnapshot
    midnight = datetime.combine(now.astimezone(IST).date(), time(0), IST)
    chain = {
        "last_at": last.isoformat()
        if (last := s.scalar(select(func.max(c.ts)).where(c.ts >= now - timedelta(days=30))))
        else None,
        "rows_today": s.scalar(select(func.count()).where(c.ts >= midnight)) or 0,
    }
    return {"scans": scans, "option_chain": chain}


def board(s: Session, now: datetime) -> dict[str, Any]:
    results = paper(s)
    items: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    for sid, strat in REGISTRY.items():
        vs = lifecycle.versions(s, sid)
        shown = [v for v in vs if v.status not in ("retired",)]
        if not shown:
            continue
        m = meta(strat)
        live = [v for v in shown if v.status in lifecycle.TRADING]
        cur = min(live or shown, key=lambda v: v.version)
        for v in shown:
            if v.version == cur.version:
                continue
            d = improve.verdict(s, cur, v)
            decisions.append(
                {"strategy_id": sid, "current": cur.version, "version": v.version,
                 "status": v.status, **d}
            )  # fmt: skip
        items.append(
            {
                "strategy_id": sid,
                "agent": m.agent,
                "agent_name": AGENTS[m.agent].name,
                "horizon": m.horizon,
                "instrument": m.instrument,
                "timeframe": m.timeframe,
                "versions": [
                    _version(v, results.get((sid, v.version)))
                    for v in sorted(shown, key=lambda v: v.version)
                ],
            }
        )
    closed = [r for x in results.values() for r in x["rs"]]
    g = gates.load()["gate6_paper"]
    return {
        "as_of": now.isoformat(),
        "items": items,
        "decisions": decisions,
        "loop": daily_loop(s, now),
        "totals": {
            "strategies_on_paper": sum(
                any(v["status"] in lifecycle.TRADING for v in i["versions"]) for i in items
            ),
            "closed_trades": len(closed),
            "open_trades": sum(x["open"] for x in results.values()),
            "net_inr": _q(sum((x["net"] for x in results.values()), D(0))),
        },
        "rules": {"min_trades": int(g["min_trades"]), "min_days": int(g["min_days"])},
    }
