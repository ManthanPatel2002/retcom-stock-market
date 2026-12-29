"""Options capability table: every level is honest and option backtests carry it."""

from retcom_market import options_capability as oc
from retcom_market.strategies import evaluate
from retcom_market.strategies.templates import REGISTRY


def test_no_capability_claims_real_history_it_does_not_have() -> None:
    assert oc.level("historical_option_chain") == "partially_supported"  # no bid/ask before 2026-12
    assert oc.level("historical_lot_sizes") == "unsupported"
    assert oc.level("backtest_option_prices") == "synthetic"
    assert oc.level("backtest_option_results") == "research_only"
    assert len({c.id for c in oc.CAPABILITIES}) == len(oc.CAPABILITIES)


def test_option_backtests_record_the_table_and_others_do_not() -> None:
    opt = next(s for s in REGISTRY.values() if "options" in s.needs)
    eq = next(s for s in REGISTRY.values() if "options" not in s.needs)
    m = evaluate.lineage(opt.id, {}, {}, strategy=opt)
    assert m["options_capability"]["version"] == oc.CAPABILITY_VERSION
    assert any("research-only" in c for c in m["reproducibility"]["caveats"])
    assert evaluate.lineage(eq.id, {}, {}, strategy=eq)["options_capability"] is None
