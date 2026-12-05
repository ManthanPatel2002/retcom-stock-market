"""Subscription planner: 3 connections x 1000 tokens (SMARTAPI-NOTES §4). Requests come with a
priority; when demand exceeds the budget, the lowest priorities are dropped (and reported) so
open positions and orders are never starved by the recorder.

Priorities: 0 positions/open orders/GTT, 1 user screens (chart, chain, watchlist),
2 strategies in paper, 3 recorder universe (our own F&O history).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from retcom_market.md.ws import LTP, QUOTE, SNAP

CONNECTIONS = 3
PER_CONNECTION = 1000


@dataclass(frozen=True)
class SubRequest:
    token: str
    exchange_type: int
    mode: int
    priority: int


@dataclass
class Plan:
    # connection index -> mode -> exchange_type -> tokens
    conns: list[dict[int, dict[int, list[str]]]] = field(default_factory=list)
    dropped: list[SubRequest] = field(default_factory=list)

    def total(self) -> int:
        return sum(len(t) for c in self.conns for m in c.values() for t in m.values())


def plan(
    requests: list[SubRequest], connections: int = CONNECTIONS, per_conn: int = PER_CONNECTION
) -> Plan:
    if any(r.mode not in (LTP, QUOTE, SNAP) for r in requests):
        raise ValueError("bad mode")
    # Merge duplicates: best (lowest) priority, richest mode.
    best: dict[tuple[str, int], SubRequest] = {}
    for r in requests:
        k = (r.token, r.exchange_type)
        cur = best.get(k)
        if cur is None:
            best[k] = r
        else:
            best[k] = SubRequest(
                r.token, r.exchange_type, max(cur.mode, r.mode), min(cur.priority, r.priority)
            )
    ordered = sorted(best.values(), key=lambda r: (r.priority, -r.mode, r.exchange_type, r.token))
    cap = connections * per_conn
    keep, dropped = ordered[:cap], ordered[cap:]
    p = Plan([{} for _ in range(connections)], dropped)
    for i, r in enumerate(keep):
        c = p.conns[i // per_conn]
        c.setdefault(r.mode, {}).setdefault(r.exchange_type, []).append(r.token)
    return p
