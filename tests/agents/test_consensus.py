"""Consensus rules (docs/agents/ARCHITECTURE.md §2.3): every rule, agree / oppose / correlated."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal as D
from typing import Any

import pytest

from retcom_market.agents.consensus import Cand, Decision, Review, View, decide, load_config

CFG = load_config()
W = {
    "news-trader": D("0.14"),
    "fundamental-trader": D("0.18"),
    "technical-trader": D("0.22"),
    "fundtech-trader": D("0.28"),
    "option-trader": D("0.18"),
}


def c(cid: str, agent: str, bull: bool = True, hz: str = "swing", **kw: object) -> Cand:
    base: dict[str, object] = {
        "id": cid,
        "agent": agent,
        "symbol": "ABC",
        "horizon": hz,
        "kind": "equity",
        "bullish": bull,
        "version_status": "approved",
    }
    base.update(kw)
    return Cand(**base)  # type: ignore[arg-type]


def one(
    cands: list[Cand],
    reviews: dict[str, Review] | None = None,
    views: Sequence[View] = (),
    **kw: Any,
) -> Decision:
    out = decide(cands, reviews or {}, list(views), W, CFG, **kw)
    assert len(out) == 1
    return out[0]


def test_single_approved_candidate_code_only_trades() -> None:
    d = one([c("1", "technical-trader")])
    assert (d.final, d.rule, d.candidate_id) == ("buy", "SCORE", "1")
    assert d.score == D("0.600")


def test_agreement_with_correlation_discount_keeps_direction() -> None:
    d = one(
        [c("1", "technical-trader"), c("2", "fundtech-trader")],
        {"1": Review(True, D("0.86")), "2": Review(True, D("0.82"))},
    )
    assert d.final == "buy"
    assert d.candidate_id == "2"  # higher weight x strength wins the levels
    assert all(v.weight < W[v.agent] for v in d.votes)  # both discounted


def test_not_a_majority_vote_weak_agreement_below_threshold() -> None:
    d = one(
        [c("1", "technical-trader", hz="long_term"), c("2", "fundtech-trader", hz="long_term")],
        {"1": Review(True, D("0.3")), "2": Review(True, D("0.35"))},
    )
    assert (d.final, d.rule) == ("no_trade", "BELOW_THRESHOLD")


def test_strong_conflict_blocks_unless_margin() -> None:
    d = one(
        [c("1", "technical-trader"), c("2", "fundtech-trader", bull=False)],
        {"1": Review(True, D("0.8")), "2": Review(True, D("0.7"))},
    )
    assert (d.final, d.rule) == ("no_trade", "CONFLICT")


def test_conflict_traded_through_at_half_size() -> None:
    d = one(
        [c("1", "fundtech-trader"), c("2", "news-trader"), c("3", "option-trader", bull=False)],
        {"1": Review(True, D("1")), "2": Review(True, D("1")), "3": Review(True, D("0.5"))},
    )
    assert d.final == "buy" and d.size_mult == D("0.500")


@pytest.mark.parametrize(
    "kw,rule",
    [
        ({"event_mode": "no_new_trades"}, "EVENT_MODE"),
        ({"red_flags": ["ABC"]}, "RED_FLAG"),
    ],
)
def test_hard_rules(kw: dict[str, object], rule: str) -> None:
    assert one([c("1", "technical-trader")], **kw).rule == rule


def test_red_flag_does_not_block_intraday() -> None:
    d = one([c("1", "technical-trader", hz="intraday")], red_flags=["ABC"])
    assert d.final == "buy"


def test_regime_not_allowed() -> None:
    assert one([c("1", "technical-trader", regime_ok=False)]).rule == "REGIME"


def test_strong_flows_view_against_drops() -> None:
    d = one([c("1", "technical-trader")], views=[View("money-flows", "ABC", "swing", D("-0.7"))])
    assert d.rule == "VIEW_AGAINST"


def test_weak_flows_view_does_not_drop() -> None:
    d = one([c("1", "technical-trader")], views=[View("money-flows", "ABC", "swing", D("-0.4"))])
    assert d.final == "buy"


def test_agent_drop_review_means_no_vote_and_no_book_entry() -> None:
    d = one([c("1", "technical-trader")], {"1": Review(False, D("0.6"))})
    assert d.final == "no_trade" and d.agent_book == ()


def test_paper_version_does_not_vote_but_fills_agent_book() -> None:
    d = one([c("1", "news-trader", version_status="paper")])
    assert d.final == "no_trade" and d.agent_book == ("1",)


def test_paused_agent_is_ignored() -> None:
    d = one([c("1", "technical-trader")], paused_agents=["technical-trader"])
    assert d.final == "no_trade" and d.agent_book == ()


def test_bearish_cash_swing_routes_to_option_candidate() -> None:
    d = one(
        [
            c("1", "technical-trader", bull=False, overnight_short_ok=False),
            c("2", "option-trader", bull=False, kind="option"),
        ],
        {"1": Review(True, D("0.9")), "2": Review(True, D("0.5"))},
    )
    assert (d.final, d.candidate_id) == ("sell", "2")


def test_bearish_cash_swing_without_option_is_no_trade() -> None:
    d = one([c("1", "technical-trader", bull=False, overnight_short_ok=False)])
    assert d.rule == "ROUTE_OPTION"


def test_long_term_weak_chart_tranches() -> None:
    d = one(
        [
            c("1", "fundamental-trader", hz="long_term"),
            c("2", "technical-trader", bull=False, hz="long_term"),
        ],
        {"1": Review(True, D("0.84")), "2": Review(True, D("0.3"))},
        views=[View("fundtech-trader", "ABC", "long_term", D("0.71"))],
    )
    assert d.final == "buy" and d.tranches == 3


def test_view_of_old_alias_counts_as_trader() -> None:
    d = one(
        [c("1", "technical-trader")],
        {"1": Review(True, D("0.4"))},
        views=[View("fundamental-analyst", "ABC", "swing", D("0.6"))],
    )
    assert any(v.agent == "fundamental-trader" for v in d.votes)


def test_groups_by_symbol_and_horizon() -> None:
    out = decide(
        [
            c("1", "technical-trader"),
            c("2", "technical-trader", hz="intraday"),
            c("3", "technical-trader", symbol="XYZ"),
        ],
        {},
        [],
        W,
        CFG,
    )
    assert [(d.symbol, d.horizon) for d in out] == [
        ("ABC", "intraday"),
        ("ABC", "swing"),
        ("XYZ", "swing"),
    ]
