"""Strategy engine: look-ahead safety, fills, busy symbols, holdout, synthetic options, reports."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from retcom_market.advisor.costs import Segment
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.rules import load_rules
from retcom_market.backtest.walkforward import HoldoutLocked
from retcom_market.strategies import engine, evaluate, synth
from retcom_market.strategies.base import Context, Param, Params, Signal, check_params

D = Decimal
IST = ZoneInfo("Asia/Kolkata")
RULES = load_rules()


def day_bars(n: int, start: date, f: Any) -> list[Bar]:
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            c = D(str(f(len(out))))
            ts = datetime.combine(d, time(0, 0), IST).astimezone(UTC)
            out.append(Bar(ts, c, c + 2, c - 2, c, 100_000))
        d += timedelta(days=1)
    return out


class Toy:
    """Buy-stop 1 above today's high when the close rose 2 days in a row."""

    id = "toy"
    style = "swing"
    timeframe = "1d"
    params = (Param("hold", D(2), D(6), D(4), D(2)),)
    needs = frozenset[str]()
    decide_at = time(15, 45)

    def __init__(self) -> None:
        self.seen: list[tuple[date, date]] = []

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        out = []
        for sym, bars in ctx.bars.items():
            if len(bars) < 3:
                continue
            self.seen.append((ctx.day, engine.ist_day(bars[-1])))
            if bars[-1].close > bars[-2].close > bars[-3].close:
                e = bars[-1].high + 1
                out.append(
                    Signal(
                        sym,
                        "buy",
                        "stop",
                        e,
                        e - 10,
                        ((e + 20, 100),),
                        valid_days=3,
                        holding_days_max=int(p["hold"]),
                        segment=Segment.DELIVERY,
                    )
                )
        return out


def data_up() -> engine.Dataset:
    nifty = day_bars(120, date(2023, 1, 2), lambda i: 18000 + i)
    stock = day_bars(120, date(2023, 1, 2), lambda i: 100 + i * 3)
    vix = day_bars(120, date(2023, 1, 2), lambda i: 14)
    return engine.Dataset({"ABC": stock}, {"NIFTY": nifty, "INDIAVIX": vix})


def test_no_look_ahead_and_trades_fill_after_decision() -> None:
    s = Toy()
    r = engine.run(s, data_up(), RULES, date(2023, 1, 10), date(2023, 4, 28))
    assert s.seen and all(last <= d for d, last in s.seen)
    assert r.trades and all(t.entry_at.astimezone(IST).date() > t.day for t in r.trades)
    # one open trade per symbol: next entry only after the previous exit
    for a, b in zip(r.trades, r.trades[1:], strict=False):
        assert b.entry_at > a.exit_at
    assert r.skipped_busy > 0
    assert all(t.r > 0 for t in r.trades)  # straight-line uptrend: every trade hits its target


def test_holdout_lock_blocks_research() -> None:
    with pytest.raises(HoldoutLocked):
        engine.run(Toy(), data_up(), RULES, date(2024, 1, 1), date(2025, 1, 31))


def test_params_validated() -> None:
    with pytest.raises(ValueError):
        check_params(Toy(), {"hold": D(9)})
    with pytest.raises(ValueError):
        check_params(Toy(), {"nope": D(1)})
    assert evaluate.grid(Toy()) == [{"hold": D(2)}, {"hold": D(4)}, {"hold": D(6)}]


def test_upto_view_slices_like_a_list() -> None:
    xs = day_bars(10, date(2023, 1, 2), lambda i: 100 + i)
    v = engine.Upto(xs, 6)
    assert len(v) == 6 and v[-1] is xs[5] and list(v[-2:]) == xs[4:6]
    assert list(v[::2]) == xs[0:6:2] and list(v) == xs[:6]
    with pytest.raises(IndexError):
        v[6]


def test_report_and_walk_forward() -> None:
    s = Toy()
    data = data_up()
    trades = engine.run(s, data, RULES, date(2023, 1, 10), date(2023, 4, 28)).trades
    rep = evaluate.report(trades, "swing")
    assert rep["trades"] == len(trades) > 0
    assert rep["gates"]["win_rate"] == 1.0 and rep["profit_factor"] is None  # no losses
    assert rep["years"][0]["year"] == 2023 and not rep["synthetic"]
    from retcom_market.sim import SIM_VERSION

    assert rep["provenance"] == {"sim_version": SIM_VERSION, "rules_version": RULES.sim.version}
    assert rep["cost_basis"]["trades_before_rate_date"] == len(trades)  # 2023: approximated
    lin = evaluate.lineage("toy", {"n": 3}, {"daily_span": ["2023-01-02", "2023-04-28"]})
    assert lin["params_hash"] == evaluate.lineage("toy", {"n": "3"}, {})["params_hash"]
    assert lin["fundamentals"]["profile"] == "factor_v1" and lin["bars"]["files_hashed"] is False
    assert lin["simulator"] == rep["provenance"]
    assert evaluate.lineage("toy", {}, {}, technical_only=True)["fundamentals"] is None
    wf = evaluate.walk_forward(s, data, RULES, date(2023, 1, 10), date(2023, 6, 1), 40, 20, 7)
    assert wf.windows and wf.n_variants == 3 and wf.oos_trades
    assert all(t.day >= date.fromisoformat(wf.windows[0]["test_start"]) for t in wf.oos_trades)


# --- synthetic options -------------------------------------------------------------------------


def test_weekly_expiry_rule_and_atm() -> None:
    assert synth.weekly_expiry(date(2025, 8, 25)) == date(2025, 8, 28)  # Thursday before Sep 2025
    assert synth.weekly_expiry(date(2025, 9, 3)) == date(2025, 9, 9)  # Tuesday after
    assert synth.weekly_expiry(date(2026, 12, 8)) == date(2026, 12, 8)  # expiry day itself
    assert synth.atm(D("25724.9"), 50) == 25700 and synth.atm(D("25725"), 50) == 25750


def test_no_naked_shorts() -> None:
    synth.check_defined_risk([("buy", "CE", 0, 1), ("sell", "CE", 2, 1)])  # bull call spread
    with pytest.raises(synth.SynthError):
        synth.check_defined_risk([("sell", "PE", 0, 1)])
    with pytest.raises(synth.SynthError):
        synth.check_defined_risk([("buy", "CE", 0, 1), ("sell", "CE", 2, 2)])  # ratio = naked


def test_option_buy_gains_on_up_move_and_is_labelled() -> None:
    nifty = day_bars(30, date(2023, 3, 1), lambda i: 17000 + i * 100)  # gaps 100/day
    vix = day_bars(30, date(2023, 3, 1), lambda i: 13)
    data = engine.Dataset({}, {"NIFTY": nifty, "INDIAVIX": vix}, lots={"NIFTY": 50})

    class Opt(Toy):
        id = "opt"
        style = "options_weekly"

        def signals(self, ctx: Context, p: Params) -> list[Signal]:
            b = ctx.index["NIFTY"]
            if len(b) < 3 or ctx.day.weekday() != 0:
                return []
            e = b[-1].close + 1
            return [
                Signal(
                    "NIFTY",
                    "buy",
                    "stop",
                    e,
                    e - 100,
                    ((e + 200, 100),),  # +1 day of move after the gap fill
                    valid_days=1,
                    holding_days_max=3,
                    segment=Segment.OPTIONS,
                    legs=(("buy", "CE", 0, 1),),
                )
            ]

    r = engine.run(Opt(), data, RULES, date(2023, 3, 3), date(2023, 4, 7))
    assert r.trades and all(t.synthetic for t in r.trades)
    assert all(t.net > 0 and t.exit > t.entry for t in r.trades)
    assert evaluate.report(r.trades, "options_weekly")["synthetic"]


def test_planned_risk_debit_spread_is_capped_by_width() -> None:
    legs: Sequence[tuple[str, int, str, int]] = [("buy", 20000, "CE", 1), ("sell", 20100, "CE", 1)]
    v = synth.structure_value(legs, D(20000), 5 / 365, 0.13, 20000, 50)
    assert D(0) < v < D(100)
    risk = synth.planned_risk(legs, D(20000), D(15000), 5 / 365, 0.13, 20000, 50, v)
    assert risk == pytest.approx(v, abs=D("0.5"))  # max loss of a debit spread = the debit


def test_ideas_stay_valid_over_a_weekend_as_in_live_trading() -> None:
    fri = date(2024, 3, 8)
    close = lambda d: datetime.combine(d, time(15, 30), IST).astimezone(UTC)  # noqa: E731
    assert engine.valid_until(fri, 1) == close(date(2024, 3, 11))  # Monday, not Saturday
    assert engine.valid_until(fri, 3) == close(date(2024, 3, 13))
    assert engine.valid_until(date(2024, 3, 6), 1) == close(date(2024, 3, 7))
    assert engine.valid_until(fri, 0) == engine.valid_until(fri, 1)


def test_a_friday_idea_fills_on_monday() -> None:
    class Friday(Toy):
        def signals(self, ctx: Context, p: Params) -> list[Signal]:
            return super().signals(ctx, p) if ctx.day.weekday() == 4 else []

    d = data_up()
    r = engine.run(Friday(), d, load_rules(), date(2023, 1, 2), date(2023, 12, 29))
    assert r.trades and all(t.day.weekday() == 4 for t in r.trades)
    assert all(
        engine.ist_day(Bar(t.entry_at, *[Decimal(1)] * 4, 0)).weekday() == 0 for t in r.trades
    )
