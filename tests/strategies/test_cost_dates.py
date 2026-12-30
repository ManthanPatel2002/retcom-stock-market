"""Backtests start where sourced trading costs start (B-04): no invented costs, no crash."""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from decimal import Decimal

import pytest

from retcom_market.advisor.costs import Segment, round_trip
from retcom_market.advisor.rules import load_rules
from retcom_market.strategies import __main__ as cli
from retcom_market.strategies.templates import REGISTRY


def cost(segment: Segment, day: date) -> Decimal:
    v = Decimal(100_000)
    return round_trip(load_rules(), segment=segment, buy_value=v, sell_value=v, day=day).total


@pytest.mark.parametrize("segment", list(Segment))
def test_costs_exist_from_the_first_backtest_day(segment: Segment) -> None:
    assert cost(segment, cli.COSTS_FROM) > 0


def test_no_costs_the_day_before() -> None:
    """If older sourced costs are added one day, COSTS_FROM has to move with them."""
    with pytest.raises(LookupError):
        cost(Segment.DELIVERY, cli.COSTS_FROM - timedelta(days=1))


def test_every_style_starts_on_or_after_the_costs() -> None:
    assert set(cli.DEFAULT_START) == {s.style for s in REGISTRY.values()} | set(cli.WF)
    assert min(cli.DEFAULT_START.values()) >= cli.COSTS_FROM


def test_an_earlier_start_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        cli.main(["backtest", "--id", "longterm_ft", "--start", "2012-03-07"])
    assert "no sourced trading costs" in capsys.readouterr().err


def test_too_little_history_for_a_walk_forward_test(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "_engine", lambda: pytest.fail("must stop before the database"))
    a = argparse.Namespace(start="", end="", walk_forward=True, offline=False)
    assert cli._backtest(a, REGISTRY["longterm_ft"], None, None, None) == 1
    assert "no walk-forward test possible" in capsys.readouterr().out
