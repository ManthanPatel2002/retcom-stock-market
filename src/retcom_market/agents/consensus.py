"""Leader consensus: trader votes -> one decision per symbol x horizon (ARCHITECTURE §2.3).

Pure functions (no DB, no I/O) so every rule is unit-tested. Never a majority vote: votes are
weighted by each agent's allocation weight, correlated pairs are discounted, the score must pass a
per-horizon threshold, and hard rules (event mode, regime, red flags, strong news/flows views
against) win over any score. Thresholds are [Strategy] starting values from
``advisor/defaults/consensus.toml`` (knowledge: recommendation-framework.md §2 and §4).

Extension point: a vote is ``(source, signed strength)``. Today the sources are the five trader
agents (LLM review or code-only default). A future model (ML ranker, another LLM) plugs in as one
more voter with its own weight in ``weights`` — no change to the rules here.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from retcom_market.agents.registry import CORRELATED, canonical, is_trader

D = Decimal
ZERO, ONE = D(0), D(1)
CONFIG = Path(__file__).resolve().parents[1] / "advisor" / "defaults" / "consensus.toml"


@dataclass(frozen=True)
class Config:
    thresholds: Mapping[str, Decimal]
    correlation_discount: Decimal  # weight multiplier for a correlated pair voting the same way
    strong_view: Decimal  # news/flows view strength that drops a trade it opposes
    conflict_strength: Decimal  # both sides at least this strong = a conflict
    conflict_margin: Decimal  # extra score needed to trade through a conflict
    conflict_size: Decimal  # size multiplier when trading through a conflict
    default_strength: Decimal  # code-only vote of an approved strategy with no agent review
    default_weight: Decimal
    tranches_long_term: int
    blocking_view_agents: tuple[str, ...]


def load_config(path: Path | None = None) -> Config:
    raw = tomllib.loads((path or CONFIG).read_text(encoding="utf-8"))
    t = raw["thresholds"]
    return Config(
        thresholds={k: D(str(v)) for k, v in t.items()},
        correlation_discount=D(str(raw["correlation_discount"])),
        strong_view=D(str(raw["strong_view"])),
        conflict_strength=D(str(raw["conflict_strength"])),
        conflict_margin=D(str(raw["conflict_margin"])),
        conflict_size=D(str(raw["conflict_size"])),
        default_strength=D(str(raw["default_strength"])),
        default_weight=D(str(raw["default_weight"])),
        tranches_long_term=int(raw["tranches_long_term"]),
        blocking_view_agents=tuple(raw["blocking_view_agents"]),
    )


@dataclass(frozen=True)
class Cand:
    """A candidate as the consensus sees it (levels are irrelevant here)."""

    id: str
    agent: str
    symbol: str  # the underlying for options
    horizon: str
    kind: str  # equity / option
    bullish: bool
    version_status: str  # approved / paper
    overnight_short_ok: bool = True  # False for a cash-equity short held overnight
    regime_ok: bool = True


@dataclass(frozen=True)
class Review:
    keep: bool
    strength: Decimal


@dataclass(frozen=True)
class View:
    agent: str
    symbol: str
    horizon: str
    signed: Decimal  # +strength bull, -strength bear, 0 neutral


@dataclass(frozen=True)
class Vote:
    agent: str
    signed: Decimal
    weight: Decimal
    source: str  # candidate / view / dropped


@dataclass(frozen=True)
class Decision:
    symbol: str
    horizon: str
    votes: tuple[Vote, ...]
    score: Decimal
    threshold: Decimal
    final: str  # buy / sell / no_trade
    rule: str
    reason: str
    candidate_id: str | None = None
    size_mult: Decimal = ONE
    tranches: int = 1
    agent_book: tuple[str, ...] = field(default=())  # candidate ids for the agents' own books


def _q(x: Decimal) -> Decimal:
    return x.quantize(D("0.001"))


def _sign(x: Decimal) -> int:
    return (x > 0) - (x < 0)


def decide(
    cands: Sequence[Cand],
    reviews: Mapping[str, Review],
    views: Sequence[View],
    weights: Mapping[str, Decimal],
    cfg: Config,
    *,
    event_mode: str = "normal",
    red_flags: Iterable[str] = (),
    paused_agents: Iterable[str] = (),
) -> list[Decision]:
    """One decision per (symbol, horizon) that has at least one candidate."""
    flags, paused = set(red_flags), {canonical(a) for a in paused_agents}
    groups: dict[tuple[str, str], list[Cand]] = {}
    for c in cands:
        groups.setdefault((c.symbol, c.horizon), []).append(c)
    out = []
    for (sym, hz), cs in sorted(groups.items()):
        gviews = [v for v in views if v.symbol == sym and v.horizon == hz]
        out.append(
            _decide_one(
                sym, hz, cs, reviews, gviews, weights, cfg, event_mode, sym in flags, paused
            )
        )
    return out


def _decide_one(
    sym: str,
    hz: str,
    cs: Sequence[Cand],
    reviews: Mapping[str, Review],
    views: Sequence[View],
    weights: Mapping[str, Decimal],
    cfg: Config,
    event_mode: str,
    red_flag: bool,
    paused: set[str],
) -> Decision:
    thr = cfg.thresholds.get(hz, cfg.thresholds["swing"])
    kept = [
        c
        for c in cs
        if canonical(c.agent) not in paused
        and reviews.get(c.id, Review(True, cfg.default_strength)).keep
    ]
    book = tuple(c.id for c in kept)

    def w(agent: str) -> Decimal:
        return weights.get(canonical(agent), cfg.default_weight)

    # 1. votes: an agent's approved candidate (reviewed strength or the code-only default), else
    #    its view; paper-version candidates don't vote (they are on probation, own book only).
    votes: dict[str, Vote] = {}
    for c in cs:
        a = canonical(c.agent)
        if a in paused or c.version_status != "approved":
            continue
        r = reviews.get(c.id, Review(True, cfg.default_strength))
        signed = (r.strength if c.bullish else -r.strength) if r.keep else ZERO
        prev = votes.get(a)
        if prev is None or abs(signed) > abs(prev.signed):
            votes[a] = Vote(a, signed, w(a), "candidate" if r.keep else "dropped")
    for v in views:
        a = canonical(v.agent)
        if a not in votes and a not in paused and is_trader(a):
            votes[a] = Vote(a, v.signed, w(a), "view")
    # 2. correlation discount: a correlated pair voting the same way counts less.
    adj = dict(votes)
    for x, y in CORRELATED:
        if x in adj and y in adj and _sign(adj[x].signed) == _sign(adj[y].signed) != 0:
            for k in (x, y):
                adj[k] = Vote(
                    k, adj[k].signed, adj[k].weight * cfg.correlation_discount, adj[k].source
                )
    vs = tuple(adj[k] for k in sorted(adj))
    active = [v for v in vs if v.signed != 0]
    tw = sum((v.weight for v in active), ZERO)
    score = _q(sum((v.weight * v.signed for v in active), ZERO) / tw) if tw > 0 else ZERO

    def done(final: str, rule: str, reason: str, **kw: object) -> Decision:
        return Decision(sym, hz, vs, score, thr, final, rule, reason, agent_book=book, **kw)  # type: ignore[arg-type]

    # 3. hard rules
    if event_mode == "no_new_trades":
        return done("no_trade", "EVENT_MODE", "News check: no new trades in this window.")
    if not any(c.regime_ok for c in cs):
        return done("no_trade", "REGIME", f"The regime does not allow this {hz} setup.")
    long = score > 0
    if red_flag and long and hz in ("swing", "long_term"):
        return done("no_trade", "RED_FLAG", "Fundamental red flag: no swing or long-term long.")
    for v in views:
        if (
            canonical(v.agent) in cfg.blocking_view_agents
            and abs(v.signed) >= cfg.strong_view
            and score != 0
            and _sign(v.signed) != _sign(score)
        ):
            return done(
                "no_trade",
                "VIEW_AGAINST",
                f"{v.agent} view {v.signed:+} is against the trade (>= {cfg.strong_view}).",
            )
    if not active:
        return done("no_trade", "NO_VOTES", "No approved strategy or view supports a trade.")
    # 4. threshold and conflicts (never a majority vote)
    size = ONE
    strong_for = any(v.signed >= cfg.conflict_strength for v in active)
    strong_against = any(v.signed <= -cfg.conflict_strength for v in active)
    if strong_for and strong_against:
        if abs(score) < thr + cfg.conflict_margin:
            return done(
                "no_trade",
                "CONFLICT",
                f"Strong views both ways; |score| {abs(score)} < {thr + cfg.conflict_margin}.",
            )
        size = cfg.conflict_size
    if abs(score) < thr:
        return done("no_trade", "BELOW_THRESHOLD", f"|score| {abs(score)} < threshold {thr}.")
    # 5. choose the candidate: approved, kept, same direction, highest weight x strength
    pick = [c for c in kept if c.version_status == "approved" and c.bullish == long]
    pick.sort(
        key=lambda c: (
            -(w(c.agent) * reviews.get(c.id, Review(True, cfg.default_strength)).strength),
            c.id,
        )
    )
    if not pick:
        return done(
            "no_trade",
            "NO_APPROVED_CANDIDATE",
            "The score passed, but no approved candidate points that way.",
        )
    chosen = pick[0]
    if not chosen.overnight_short_ok:
        opt = [c for c in pick if c.kind == "option"]
        if not opt:
            return done(
                "no_trade",
                "ROUTE_OPTION",
                "Bearish swing view on a cash stock: route to the Option Trader as a "
                "defined-risk bear spread (no option candidate yet).",
            )
        chosen = opt[0]
    tranches = 1
    if hz == "long_term" and long:
        tech = votes.get("technical-trader")
        if tech is not None and tech.signed < 0:
            tranches, size = cfg.tranches_long_term, size / cfg.tranches_long_term
    side = "buy" if long else "sell"
    why = f"score {score:+} >= {thr} from {len(active)} vote(s); chosen {chosen.agent} candidate"
    if size != ONE:
        why += f"; size x{_q(size)}"
    if tranches > 1:
        why += f"; {tranches} tranches (weak chart)"
    return done(side, "SCORE", why, candidate_id=chosen.id, size_mult=_q(size), tranches=tranches)
