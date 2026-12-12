"""The one fundamentals engine (Milestone B): unchanged scores, explicit gaps, point-in-time."""

from __future__ import annotations

import ast
import random
from dataclasses import asdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from retcom_market import fundamentals as fe
from retcom_market.advisor import fundamentals as advisor_fund
from retcom_market.advisor.data.manual_import import FundamentalRow
from retcom_market.fundamentals import scoring
from retcom_market.strategies import factors as fx

from . import legacy_reference as legacy

D = Decimal
TODAY = date(2026, 12, 12)
SRC = Path(fe.__file__).resolve().parents[1]


def _dec(rng: random.Random, lo: float, hi: float, zero: float = 0.08) -> Decimal:
    """Two-decimal value in [lo, hi], with extra weight on 0 and on band edges."""
    r = rng.random()
    if r < zero:
        return D(0)
    if r < zero + 0.08:
        return D(rng.choice(["0.3", "0.5", "1", "1.5", "2", "8", "10", "15", "20", "25", "80"]))
    return D(str(round(rng.uniform(lo, hi), 2)))


def card_rows(n: int, seed: int) -> list[FundamentalRow]:
    """Random rows over the whole FundamentalRow domain (the import schema)."""
    rng = random.Random(seed)  # noqa: S311 - seeded test data, not security
    out = []
    for _ in range(n):
        out.append(
            FundamentalRow.model_validate(
                {
                    "symbol": "ABC",
                    "sector": rng.choice(["it", "auto", "banks", "nbfc"]),
                    "period_end": TODAY - timedelta(days=rng.randint(0, 400)),
                    "filed_on": TODAY,
                    "revenue_cr": _dec(rng, 0, 50000),
                    "ebit_cr": _dec(rng, -2000, 12000),
                    "pat_cr": _dec(rng, -2000, 9000),
                    "cfo_cr": _dec(rng, -3000, 11000),
                    "total_debt_cr": _dec(rng, 0, 40000, zero=0.25),
                    "equity_cr": _dec(rng, -500, 30000),
                    "interest_cr": _dec(rng, 0, 3000, zero=0.2),
                    "shares_cr": D(str(round(rng.uniform(0.5, 700), 2))),
                    "promoter_pct": _dec(rng, 0, 100),
                    "pledge_pct": _dec(rng, 0, 100, zero=0.5),
                    "auditor_qualified": rng.random() < 0.1,
                    "price": D(str(round(rng.uniform(1, 9000), 2))),
                    "revenue_3y_ago_cr": _dec(rng, 0, 40000),
                    "eps_3y_ago": _dec(rng, -50, 300),
                }
            )
        )
    return out


def factor_rows(n: int, seed: int) -> list[tuple[dict[str, Any], Decimal]]:
    """Random rows shaped like the point-in-time loader output (decimal strings; core fields
    always present; total_debt_cr and interest_cr always written; revenue_prev_cr optional)."""
    rng = random.Random(seed)  # noqa: S311 - seeded test data, not security
    out = []
    for _ in range(n):
        row: dict[str, Any] = {
            "symbol": "ABC",
            "period_end": "2025-03-31",
            "filed_on": date(2025, 5, 20),
            "revenue_cr": str(_dec(rng, 0, 50000)),
            "ebit_cr": str(_dec(rng, -2000, 12000)),
            "pat_cr": str(_dec(rng, -2000, 9000)),
            "cfo_cr": str(_dec(rng, -3000, 11000)),
            "equity_cr": str(_dec(rng, -500, 30000)),
            "shares_cr": str(D(str(round(rng.uniform(0.5, 700), 2)))),
            "total_debt_cr": str(_dec(rng, 0, 40000, zero=0.25)),
            "interest_cr": str(_dec(rng, 0, 3000, zero=0.2)),
            "revenue_prev_cr": None if rng.random() < 0.15 else str(_dec(rng, 0, 50000)),
        }
        out.append((row, D(str(round(rng.uniform(1, 9000), 2)))))
    return out


# ── unchanged results: adapters == frozen pre-B formulas ──────────────────────────────────────
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_scorecard_adapter_equals_the_old_scorecard(seed: int) -> None:
    # every pre-B field must match exactly; Milestone C only adds fields (status, completeness)
    for f in card_rows(1500, seed):
        new, old = asdict(advisor_fund.scorecard(f, TODAY)), asdict(legacy.scorecard(f, TODAY))
        assert {k: new[k] for k in old} == old
        assert set(new) - set(old) == {"unchecked_flags", "complete", "input_status"}


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_factor_adapter_equals_the_old_factor_score(seed: int) -> None:
    for row, px in factor_rows(1500, seed):
        assert fx.fundamental_score(row, px) == legacy.fundamental_score(row, px)
        assert fx.red_flags(row) == legacy.red_flags(row)


def test_random_rows_cover_every_band() -> None:
    """The equivalence tests above are only as good as their coverage: all totals and flags."""
    totals = {fx.fundamental_score(r, p) for r, p in factor_rows(1500, 1)}
    cards = [advisor_fund.scorecard(f, TODAY) for f in card_rows(1500, 1)]
    assert len(totals) >= 15 and len({c.total for c in cards}) >= 15
    flags = {x for c in cards for x in c.red_flags}
    assert flags == set(scoring.profile("scorecard_v1").red_flags)


# ── engine behaviour ──────────────────────────────────────────────────────────────────────────
GOOD = {
    "period_end": "2026-03-31",
    "filed_on": "2026-05-10",
    "revenue_cr": "1000",
    "revenue_prev_cr": "800",
    "ebit_cr": "220",
    "pat_cr": "150",
    "cfo_cr": "180",
    "equity_cr": "700",
    "total_debt_cr": "0",
    "interest_cr": "0",
    "shares_cr": "10",
}


def test_score_is_explainable_and_traceable() -> None:
    r = fe.score(GOOD, "factor_v1", price=D(250))
    # ROCE 31.4% -> 4, margin 22% -> 3, quality (4+3)//2 = 3; CFO/PAT 1.2 -> 4; no debt -> 4;
    # growth 25% -> 4; earnings yield 15/250 = 6% -> 3. 18/20 points -> 90/100.
    assert r.total == 90 == legacy.fundamental_score(GOOD, D(250)) and r.out_of == 100
    assert r.pillars == {
        "quality": 3,
        "cash_conversion": 4,
        "balance_sheet": 4,
        "growth": 4,
        "valuation": 3,
    }
    x = r.explain()
    assert x["metrics"]["earnings_yield_pct"] == "6.00"
    assert x["metrics"]["roce_pct"] is not None and x["missing"] == {}
    assert x["profile_hash"].startswith("sha256:") and x["filed_on"] == "2026-05-10"
    assert fe.score(GOOD, "factor_v1", price=D(250)) == r  # deterministic
    assert fe.total(GOOD, "factor_v1", price=D(250)) == r.total


def test_missing_data_is_explicit_never_filled_in() -> None:
    row = {k: v for k, v in GOOD.items() if k not in ("revenue_prev_cr", "total_debt_cr")}
    r = fe.score(row, "factor_v1", price=D(250))
    assert r.metrics["revenue_growth_1y_pct"] is None
    assert r.missing["revenue_growth_1y_pct"] == "missing input: revenue_prev_cr"
    # pre-B code treated an absent debt key as zero debt (full points); the engine does not.
    # The point-in-time loader always writes the key, so loader rows score as before.
    assert r.missing["debt_equity"] == "missing input: total_debt_cr"
    assert r.pillars["balance_sheet"] == 0 and r.pillars["growth"] == 0
    loss = fe.score({**GOOD, "pat_cr": "-5"}, "factor_v1", price=D(250))
    assert loss.missing["cfo_pat"] == "loss-making (PAT <= 0)" and "LOSS_MAKING" in loss.red_flags


def test_unknown_inputs_leave_flags_unchecked_not_cleared() -> None:
    raised, unchecked = fe.red_flags({"pat_cr": "10"}, "scorecard_v1")
    assert raised == ()
    assert set(unchecked) == {
        "PLEDGE_GT_25PCT",
        "AUDITOR_QUALIFIED",
        "CFO_PAT_LT_0_5",
        "INTEREST_COVER_LT_1_5",
    }


def test_price_rules_keep_backtests_point_in_time() -> None:
    with pytest.raises(fe.FundamentalsError, match="price on the decision day"):
        fe.score(GOOD, "factor_v1")
    with pytest.raises(fe.FundamentalsError, match="row's own price"):
        fe.score({**GOOD, "price": "250"}, "scorecard_v1", price=D(250), today=TODAY)
    card = fe.score({**GOOD, "price": "250"}, "scorecard_v1", today=TODAY)
    assert "NOT_POINT_IN_TIME" in card.caveats and fe.profile("scorecard_v1").point_in_time is False
    with pytest.raises(fe.FundamentalsError, match="unknown fundamentals profile"):
        fe.score(GOOD, "factor_v9", price=D(1))


def test_financial_sector_gets_a_caveat_not_a_different_score() -> None:
    bank = fe.score({**GOOD, "sector": "banks"}, "factor_v1", price=D(250))
    plain = fe.score(GOOD, "factor_v1", price=D(250))
    assert "FINANCIAL_SECTOR_RATIOS_NOT_MEANINGFUL" in bank.caveats
    assert bank.total == plain.total


def test_profiles_are_frozen() -> None:
    """Editing a used profile in place changes scores silently: add factor_v2 instead."""
    got = {k: p.hash for k, p in fe.profiles().items()}
    assert got == {
        "factor_v1": "sha256:286bb55e61437803",
        "scorecard_v1": "sha256:0eae0822f8f6cc71",
    }
    assert fe.profile("factor_v1").status == "authoritative"
    assert fe.profile("scorecard_v1").status == "deprecated"


@pytest.mark.parametrize(
    ("pillar", "match"),
    [
        ({"metrics": ["nope"], "cuts": [["1"]]}, "unknown metrics"),
        ({"metrics": ["pe"], "cuts": [["2", "1"]]}, "ascending"),
        ({"metrics": ["pe", "eps"], "cuts": [["1"]]}, "one cut list per metric"),
    ],
)
def test_profile_validation(pillar: dict[str, Any], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        scoring.Pillar.model_validate({"name": "x", "better": "higher", **pillar})


# ── point in time ─────────────────────────────────────────────────────────────────────────────
def test_as_of_never_returns_a_row_filed_later() -> None:
    rows = [
        {"filed_on": date(2024, 5, 1), "v": 1},
        {"filed_on": date(2025, 5, 1), "v": 2},
        {"filed_on": date(2026, 5, 1), "v": 3},
    ]
    assert fe.as_of(rows, date(2024, 4, 30)) is None
    assert fe.as_of(rows, date(2025, 5, 1))["v"] == 2  # type: ignore[index]
    assert fe.as_of(rows, date(2026, 12, 1))["v"] == 3  # type: ignore[index]


def test_historical_code_never_uses_the_non_point_in_time_profile() -> None:
    """Backtests and paper simulation must not import the import-time scorecard."""
    for pkg in ("strategies", "sim", "backtest", "agents"):
        for path in (SRC / pkg).rglob("*.py"):
            tree = ast.parse(path.read_text())
            names = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {
                a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
            }
            assert "retcom_market.advisor.fundamentals" not in names, path
            assert "scorecard_v1" not in path.read_text(), path
