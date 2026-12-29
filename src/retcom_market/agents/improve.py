"""Weekly improvement: find versions that do badly, make a few new ones, test them, ask the user.

1. ``plan`` picks the paper strategies that need work: suspended for drift, losing on paper, or
   with a backtest that did not pass the gates. A strategy that still has an untested version waits.
2. Each gets a few new versions: the setting its own walk-forward test chose, then single steps of
   one parameter. The choice is fixed by the week, never by a result.
3. The job worker backtests them at night, on the develop and validate windows only.
4. ``verdict`` compares old and new. Nothing moves by itself: the user starts a paper trial, and
   later keeps or retires a version (lifecycle.MOVES).

Every version tried is kept and counted, because the best of many tries is partly luck
(17-quant/robustness-testing.md, 17-quant/strategy-evaluation-metrics.md).
"""

from __future__ import annotations

import hashlib
import math
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from retcom_market.advisor import db
from retcom_market.agents import lifecycle
from retcom_market.agents.catalog import meta
from retcom_market.agents.review import paper_results
from retcom_market.strategies import realopt, wide
from retcom_market.strategies.base import Strategy, check_params, defaults
from retcom_market.strategies.engine import IST
from retcom_market.strategies.templates import REGISTRY

D = Decimal
CONFIG = Path(__file__).resolve().parents[1] / "advisor" / "defaults" / "improve.toml"
NOTE = "weekly improvement"
Z90 = 1.645


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    timeframes: tuple[Literal["1d", "1m"], ...]
    max_strategies: Annotated[int, Field(ge=0, le=10)]
    variants: Annotated[int, Field(ge=1, le=5)]
    max_versions: Annotated[int, Field(ge=1, le=500)]
    wide_tests: Annotated[int, Field(ge=0, le=10)]
    paper_min_trades: Annotated[int, Field(ge=1, le=1000)]
    min_better_trades: Annotated[int, Field(ge=10, le=1000)]
    min_oos_trades: Annotated[int, Field(ge=1, le=1000)]
    min_oos_trades_long_term: Annotated[int, Field(ge=1, le=1000)]


@lru_cache
def config() -> Config:
    return Config.model_validate(tomllib.loads(CONFIG.read_text(encoding="utf-8")))


@dataclass(frozen=True)
class Test:
    strategy_id: str
    version: int
    universe: Literal["fo", "wide", "real_options"]


def week_of(now: datetime) -> str:
    y, w, _ = now.astimezone(IST).isocalendar()
    return f"{y}-W{w:02d}"


def _params(strat: Strategy, raw: Mapping[str, Any] | None) -> dict[str, Decimal] | None:
    try:
        return check_params(strat, {k: D(str(v)) for k, v in (raw or {}).items()})
    except (ValueError, ArithmeticError):
        return None


def variants(
    strat: Strategy,
    base: Mapping[str, Decimal],
    tried: Sequence[Mapping[str, Decimal]],
    chosen: Mapping[str, Any] | None,
    n: int,
    seed: str,
) -> list[tuple[dict[str, Decimal], str]]:
    """Up to ``n`` new parameter sets near ``base`` with the reason for each."""
    out: list[tuple[dict[str, Decimal], str]] = []
    seen = [dict(t) for t in tried]

    def add(p: dict[str, Decimal] | None, why: str) -> None:
        if p is not None and p not in seen and len(out) < n:
            seen.append(p)
            out.append((p, why))

    if chosen:
        add(_params(strat, chosen), "the settings its own walk-forward test chose")
    steps = []
    for p in strat.params:
        for sign, word in ((D(1), "up"), (D(-1), "down")):
            v = base[p.name] + sign * p.step
            if p.lo <= v <= p.hi:
                h = hashlib.sha256(f"{seed}|{strat.id}|{p.name}|{word}".encode()).hexdigest()
                steps.append((h, p.name, v, word))
    for _, name, v, word in sorted(steps):
        add(_params(strat, {**base, name: v}), f"{name} one step {word}: {base[name]} -> {v}")
    return out


def _num(m: Mapping[str, Any] | None, k: str) -> Decimal | None:
    v = (m or {}).get(k)
    return None if v is None else D(str(v))


def need(s: Session, vs: Sequence[db.StrategyVersion], cfg: Config) -> tuple[int, str] | None:
    """(urgency, reason) when the strategy needs new versions; lower = more urgent."""
    live = [v for v in vs if v.status in lifecycle.TRADING]
    if not live:
        return (0, "suspended: paper results fell below the backtest") if any(
            v.status == "suspended" for v in vs
        ) else None  # fmt: skip
    cur = live[-1]  # the oldest version that trades is the current one
    rs = paper_results(s, cur.strategy_id, cur.version, cur.status_at)
    if len(rs) >= cfg.paper_min_trades and (e := sum(rs, D(0)) / len(rs)) <= 0:
        return 1, f"losing on paper: {e:.2f}R a trade over {len(rs)} trades"
    m = cur.metrics or {}
    if m.get("evaluated_at") and not m.get("passed_backtest_gates"):
        return 2, "its backtest did not pass every gate"
    return None


def plan(s: Session, now: datetime, cfg: Config | None = None) -> dict[str, Any]:
    """Create this week's candidate versions and list the backtests to queue."""
    cfg = cfg or config()
    week = week_of(now)
    tests: list[Test] = []
    todo: list[tuple[int, str, Strategy, str]] = []
    skipped: dict[str, str] = {}
    for sid, strat in sorted(REGISTRY.items()):
        if strat.timeframe not in cfg.timeframes:
            continue
        vs = lifecycle.versions(s, sid)
        why = need(s, vs, cfg) if vs else None
        if why is None:
            continue
        if any((v.status_note or "").startswith(f"{NOTE} {week}") for v in vs):
            skipped[sid] = "already done this week"
        elif any(v.status == "candidate" and not (v.metrics or {}).get("evaluated_at") for v in vs):
            skipped[sid] = "a new version is still waiting for its backtest"
        elif len(vs) >= cfg.max_versions:
            skipped[sid] = f"{len(vs)} versions tried already: another good result could be luck"
        else:
            turn = hashlib.sha256(f"{week}|{sid}".encode()).hexdigest()
            todo.append((why[0], turn, strat, why[1]))
    new = []
    for _, _, strat, reason in sorted(todo, key=lambda x: x[:2])[: cfg.max_strategies]:
        vs = lifecycle.versions(s, strat.id)
        cur = next((v for v in reversed(vs) if v.status in lifecycle.TRADING), vs[0])
        base = _params(strat, cur.params) or defaults(strat)
        chosen = ((cur.metrics or {}).get("walk_forward") or {}).get("chosen_params")
        tried = [p for v in vs if (p := _params(strat, v.params)) is not None]
        for params, why_v in variants(strat, base, tried, chosen, cfg.variants, week):
            row = lifecycle.new_version(
                s, strat, params, status="candidate",
                note=f"{NOTE} {week}: {reason}. Try: {why_v}", now=now,
            )  # fmt: skip
            tests.append(Test(strat.id, row.version, "fo"))
            new.append({"strategy_id": strat.id, "version": row.version, "reason": reason,
                        "change": why_v})  # fmt: skip
    tests += wide_tests(s, cfg)
    s.flush()
    return {"week": week, "new": new, "skipped": skipped, "tests": tests}


def wide_tests(s: Session, cfg: Config) -> list[Test]:
    """Trading versions without their second test yet: the wide stock list for price-based daily
    strategies, real option prices for option strategies."""
    out = []
    for sid, strat in sorted(REGISTRY.items()):
        kind: Literal["wide", "real_options"]
        if wide.supports(strat):
            kind = "wide"
        elif realopt.supports(strat):
            kind = "real_options"
        else:
            continue
        for v in lifecycle.versions(s, sid):
            if v.status in lifecycle.TRADING and not (v.metrics or {}).get(kind):
                out.append(Test(sid, v.version, kind))
    return out[: cfg.wide_tests]


def _mean_se(rs: Sequence[Decimal]) -> tuple[float, float]:
    xs = [float(r) for r in rs]
    mean = sum(xs) / len(xs)
    var = sum((x - mean) ** 2 for x in xs) / (len(xs) - 1)
    return mean, var / len(xs)


def paper_winner(
    old: Sequence[Decimal], new: Sequence[Decimal], min_trades: int
) -> Literal["not_enough_trades", "new_better", "old_better", "no_clear_difference"]:
    """Two versions on paper: one is better only when the gap is larger than chance explains
    (90% on each side) and both have enough trades."""
    if min(len(old), len(new)) < max(2, min_trades):
        return "not_enough_trades"
    (a, va), (b, vb) = _mean_se(old), _mean_se(new)
    se = math.sqrt(va + vb)
    if b - a > Z90 * se:
        return "new_better"
    return "old_better" if a - b > Z90 * se else "no_clear_difference"


def verdict(
    s: Session, cur: db.StrategyVersion, new: db.StrategyVersion, cfg: Config | None = None
) -> dict[str, str]:
    """What the results say about ``new`` against ``cur``, and what the user can do."""
    cfg = cfg or config()
    m = new.metrics or {}
    if new.status == "paper" and cur.status in lifecycle.TRADING:
        w = paper_winner(
            paper_results(s, cur.strategy_id, cur.version, new.status_at),
            paper_results(s, new.strategy_id, new.version, new.status_at),
            cfg.min_better_trades,
        )
        text = {
            "not_enough_trades": f"Running side by side. Each needs {cfg.min_better_trades} "
            "closed trades before they can be compared.",
            "new_better": f"v{new.version} is clearly better on paper: you can retire "
            f"v{cur.version}.",
            "old_better": f"v{cur.version} is clearly better on paper: you can retire "
            f"v{new.version}.",
            "no_clear_difference": "No clear difference on paper yet: keep both running.",
        }[w]
        return {"code": w, "text": text}
    if not m.get("evaluated_at"):
        return {"code": "waiting", "text": "Waiting for its backtest."}
    long_term = meta(REGISTRY[new.strategy_id]).horizon == "long_term"
    floor = cfg.min_oos_trades_long_term if long_term else cfg.min_oos_trades
    ins, oos = m.get("in_sample") or {}, m.get("out_of_sample") or {}
    e, old_e = _num(oos, "expectancy_r"), _num((cur.metrics or {}).get("out_of_sample"),
                                               "expectancy_r")  # fmt: skip
    trades = int(oos.get("trades") or 0)
    if trades < floor:
        return {"code": "too_few_trades",
                "text": f"Only {trades} trades in the check period (needs {floor})."}  # fmt: skip
    if e is None or e <= 0 or (_num(ins, "expectancy_r") or D(0)) <= 0:
        return {"code": "worse", "text": "It loses money in the backtest: do not use it."}
    if old_e is not None and e <= old_e:
        return {"code": "worse", "text": f"Not better than v{cur.version} in the backtest."}
    return {
        "code": "try_on_paper",
        "text": f"Better than v{cur.version} in the backtest ({e:.2f}R against "
        f"{'no result' if old_e is None else f'{old_e:.2f}R'}): you can start a paper trial.",
    }
