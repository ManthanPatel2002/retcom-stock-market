"""Deterministic contradiction rules between specialist views and a trade plan.
Only ok/partial results with a directional view count; neutral views never contradict."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations

from retcom_market.advisor.models import Bias
from retcom_market.specialists.contract import SpecialistResult
from retcom_market.validation.models import Contradiction, TradePlan


def _directional(rs: Sequence[SpecialistResult]) -> list[tuple[str, Bias]]:
    return [
        (r.agent, r.view.bias)
        for r in rs
        if r.status in ("ok", "partial") and r.view is not None and r.view.bias is not Bias.NEUTRAL
    ]


def find(results: Sequence[SpecialistResult], plan: TradePlan | None) -> list[Contradiction]:
    out: list[Contradiction] = []
    views = _directional(results)
    for (a, ba), (b, bb) in combinations(views, 2):
        if ba is not bb:
            out.append(Contradiction(a=a, b=b, detail=f"{a} is {ba.value}, {b} is {bb.value}"))
    if plan is not None:
        against = Bias.BEAR if plan.side == "long" else Bias.BULL
        out.extend(
            Contradiction(a="trade_plan", b=a, detail=f"{plan.side} plan vs {a} {ba.value} view")
            for a, ba in views
            if ba is against
        )
    return out
