"""Side-by-side comparison of 2-4 symbols from their specialist results.

All symbols must be compared on the same last session; otherwise the table says which one lags.
Only facts that exist are shown (no gap filling); views are listed per specialist."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from retcom_market.analysis.common import fact, text_fact
from retcom_market.specialists.contract import SpecialistResult

TECH_KEYS = ("close", "ret_1m", "ret_3m", "rsi14", "atr_pct", "adv20_inr", "rs_3m_vs_index")
FUND_KEYS = ("score_total", "roce_pct", "debt_equity", "cfo_pat", "pe", "revenue_growth_1y_pct")


@dataclass
class Comparison:
    symbols: list[str]
    rows: dict[str, dict[str, Decimal | str | None]]  # metric -> symbol -> value
    views: dict[str, dict[str, str]]  # symbol -> agent -> bias
    same_session: bool
    sessions: dict[str, str | None]
    notes: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)


def build(results: Mapping[str, Sequence[SpecialistResult]]) -> Comparison:
    syms = list(results)
    if not 2 <= len(syms) <= 4:
        raise ValueError("compare needs 2 to 4 symbols")
    by: dict[str, dict[str, SpecialistResult]] = {
        s: {r.agent: r for r in rs} for s, rs in results.items()
    }
    rows: dict[str, dict[str, Decimal | str | None]] = {}
    for key in (*TECH_KEYS, *FUND_KEYS):
        agent = "technical-trader" if key in TECH_KEYS else "fundamental-trader"
        vals = {s: fact(by[s].get(agent), key) for s in syms}
        if any(v is not None for v in vals.values()):
            rows[key] = dict(vals)
    trend = {s: text_fact(by[s].get("technical-trader"), "trend") for s in syms}
    if any(trend.values()):
        rows["trend"] = dict(trend)
    sessions = {s: text_fact(by[s].get("technical-trader"), "last_session") for s in syms}
    known = {v for v in sessions.values() if v}
    out = Comparison(
        symbols=syms,
        rows=rows,
        views={
            s: {a: (r.view.bias.value if r.view else r.status) for a, r in by[s].items()}
            for s in syms
        },
        same_session=len(known) <= 1,
        sessions=sessions,
        sources=sorted({ref for rs in results.values() for r in rs for ref in r.evidence_refs}),
    )
    if not out.same_session:
        latest = max(known)
        lag = [s for s, d in sessions.items() if d and d != latest]
        out.notes.append(f"Not the same session: {', '.join(lag)} lag behind {latest}.")
    missing = [s for s in syms if not by[s]]
    if missing:
        out.notes.append(f"No analysis for {', '.join(missing)}.")
    return out
