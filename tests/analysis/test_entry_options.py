from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

from specialists.helpers import EXPIRY, bars, chain, request, series

from retcom_market.advisor.models import Bias
from retcom_market.advisor.options import Chain, Quote, Strike
from retcom_market.analysis import entry_plan, options_plan
from retcom_market.specialists import config, options, technical
from retcom_market.specialists.inputs import ChainInput, Request
from retcom_market.validation.engine import validate
from retcom_market.validation.models import QuoteIn, ValidationInput

CFG = config.load()


def _tech(drift: float = 0.002):  # type: ignore[no-untyped-def]
    bs = bars(300, drift=drift, start=100 if drift > 0 else 300)
    req = request(bs)
    return technical.run(req, series(bs), CFG), bs, req


def _quote(px: D, now: datetime, live: bool = True) -> QuoteIn:
    return QuoteIn(price=px, live=live, ts=now - timedelta(seconds=20), snapshot_id="quote:T")


def test_entry_plan_from_bullish_technicals_passes_trade_math() -> None:
    tech, bs, req = _tech()
    assert tech.view is not None and tech.view.bias is Bias.BULL
    q = _quote(bs[-1].close, req.now)
    p = entry_plan.build("TEST", "swing", tech, q)
    assert p.status == "plan", p.reasons
    assert p.entry_low is not None and p.entry_high is not None and p.stop is not None
    assert p.stop < p.entry_low <= p.entry_high <= q.price
    assert p.target_r == [D(2), D(3)] and len(p.targets) == 2
    calc_prices = {c.value for c in tech.calculations}
    assert p.stop in calc_prices  # the stop is a technical calculation, never invented
    assert p.trade_plan is not None and "quote:T" in p.trade_plan.snapshot_ids
    atr = next(f.value for f in tech.facts if f.key == "atr14")
    v = validate(
        ValidationInput(
            now=req.now,
            horizon="swing",
            plan=p.trade_plan,
            specialists=(tech,),
            quote=q,
            atr=atr,
            adv_inr=D(2_000_000_000),
        )
    )
    assert "min_reward_risk" not in {c.id for c in v.checks if not c.passed}
    assert "stop_side" not in {c.id for c in v.checks if not c.passed}
    assert v.verdict in ("conditional", "no_suitable_setup"), v.reasons  # ad-hoc idea: not "ok"


def test_entry_plan_refuses_without_setup_or_price() -> None:
    bear, bs, req = _tech(drift=-0.002)
    p = entry_plan.build("TEST", "swing", bear, _quote(bs[-1].close, req.now))
    assert p.status == "no_trade" and "view: bear" in p.reasons[0] and p.trade_plan is None
    tech, bs, req = _tech()
    assert entry_plan.build("TEST", "swing", tech, None).status == "no_trade"
    p = entry_plan.build("TEST", "intraday", tech, _quote(bs[-1].close, req.now, live=False))
    assert p.status == "no_trade" and "live quote" in p.reasons[0]
    assert entry_plan.build("TEST", "swing", None, None).status == "no_trade"


def _liquid_chain() -> Chain:
    def qt(oi: int, mid: str) -> Quote:
        m = D(mid)
        return Quote(
            bid=m - D("0.01"), ask=m + D("0.01"), oi=oi, oi_change=0, volume=50_000, iv=D(15)
        )

    rows = (
        (90, 100, 900, "11", "1"),
        (95, 200, 700, "7", "2"),
        (100, 500, 500, "4", "4"),
        (105, 800, 200, "2", "7"),
        (110, 1200, 100, "1", "11"),
    )
    return Chain(
        underlying="TEST",
        spot=D(100),
        lot_size=50,
        is_index=False,
        strikes=tuple(
            Strike(strike=D(k), call=qt(co * 100, c), put=qt(po * 100, p))
            for k, co, po, c, p in rows
        ),
    )


def _opt(ch: Chain | None = None):  # type: ignore[no-untyped-def]
    now = datetime(2025, 6, 10, 10, tzinfo=UTC)
    req = Request(instrument="TEST", horizon="swing", now=now)
    ci = ChainInput(
        ch or _liquid_chain(),
        EXPIRY,
        now - timedelta(minutes=2),
        "snap:chain",
        tuple(D(10 + i % 10) for i in range(60)),
    )
    return options.run(req, ci, CFG)


def test_options_plan_fits_budget_and_defined_risk_only() -> None:
    r = _opt()
    p = options_plan.build("TEST", r, capital_inr=D(500000))
    assert p.budget_inr == D(2500)  # 0.5% risk per trade (risk.toml)
    assert p.status == "plan" and p.structures, p.reasons
    for st in p.structures:
        assert st.total_max_loss <= p.budget_inr and st.lots >= 1 and st.max_loss_per_lot > 0
        assert "@" in st.legs  # legs come from the specialist's calculation label
    illiquid = options_plan.build("TEST", _opt(chain()), capital_inr=D(500000))
    assert illiquid.status == "no_trade" and "liquidity" in illiquid.reasons[0]
    tiny = options_plan.build("TEST", r, capital_inr=D(500000), budget_inr=D(1))
    assert tiny.status == "no_trade"


def test_options_plan_respects_preferences_and_missing_chain() -> None:
    assert (
        options_plan.build("TEST", _opt(), capital_inr=D(500000), fno_allowed=False).status
        == "no_trade"
    )
    p = options_plan.build("TEST", None, capital_inr=D(500000))
    assert p.status == "no_trade" and "chain" in p.reasons[0]
