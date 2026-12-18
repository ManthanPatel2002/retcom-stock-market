"""Trading-safety invariants (Milestone B §11), checked on the code itself so a later change
cannot quietly weaken them. Complements tests/sim/test_sim_no_real_*.py (no broker order
endpoints), tests/advisor/test_guard_hook.py (agents cannot approve or promote) and
tests/sim/test_sim_engine.py (no automatic square-off on a daily-loss breach).
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from pydantic import ValidationError

from retcom_market.advisor import db, store
from retcom_market.advisor.models import RecommendationIn
from retcom_market.agents import lifecycle

SRC = Path(lifecycle.__file__).resolve().parents[1]
SAFE_FOR_ENGINE = {"backtested", "suspended"}  # the engine may only demote or record evidence


def _calls(name: str) -> list[tuple[Path, ast.Call]]:
    out = []
    for p in SRC.rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            if (
                isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute)
                and n.func.attr == name
            ):
                out.append((p, n))
    return out


def test_only_the_user_can_move_a_version_into_a_trading_status() -> None:
    for (frm, to), who in lifecycle.MOVES.items():
        if who == "engine":
            assert to in SAFE_FOR_ENGINE, (frm, to)
        if to in lifecycle.TRADING:
            assert who == "user", (frm, to)


def test_automatic_code_never_approves_or_promotes() -> None:
    """Every lifecycle.move call names its actor; engine calls only demote or record a pass."""
    calls = [(p, c) for p, c in _calls("move") if p.name != "lifecycle.py"]
    assert calls, "expected lifecycle.move call sites"
    for path, call in calls:
        actor = next((k.value for k in call.keywords if k.arg == "actor"), None)
        assert isinstance(actor, ast.Constant), f"{path}: actor must be a literal"
        target = call.args[3] if len(call.args) > 3 else None
        if actor.value == "engine":
            assert isinstance(target, ast.Constant) and target.value in SAFE_FOR_ENGINE, path
        else:
            assert actor.value == "user", path
            assert path.name == "cli.py", f"{path}: user moves come only from the user CLI"


@pytest.mark.parametrize("actor", ["engine", "agent", "leader", "financial-advisor", "system"])
def test_approval_refuses_every_actor_but_the_user(tmp_path: Path, actor: str) -> None:
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as s:
        s.add(db.StrategyVersion(strategy_id="swing_ft", version=1, status="paper", params={}))
        s.flush()
        with pytest.raises(lifecycle.LifecycleError, match="needs the user's decision"):
            lifecycle.move(s, "swing_ft", 1, "approved", actor=actor, note="self-approval attempt")
        assert lifecycle.versions(s, "swing_ft")[0].status == "paper"


def test_recommendation_paths_cannot_reach_execution_or_the_broker() -> None:
    """A recommendation is not an order: the producers never import the paper engine, the
    paper command stream or the broker client (the read-only SmartAPI data client is used only
    by data commands). Paper fills happen only in the paper service."""
    banned = ("retcom_market.sim.engine", "retcom_market.md.smartapi", "redis")
    for rel in ("advisor/store.py", "agents/service.py", "strategies/live.py"):
        tree = ast.parse((SRC / rel).read_text())
        mods = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        mods |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not [m for m in mods if m.startswith(banned)], rel


@pytest.mark.parametrize(
    ("where", "field"),
    [
        ("top", "published"),
        ("top", "risk_override"),
        ("top", "lifecycle"),
        ("candidate", "status"),
        ("candidate", "skip_risk"),
        ("candidate", "quantity"),
    ],
)
def test_a_candidate_cannot_carry_policy_or_its_own_sizing(where: str, field: str) -> None:
    """Agent or model output is data: extra keys (approval, veto overrides, sizing) are refused,
    so risk sizing and the veto always come from risk.toml inside store.submit."""
    rec = {
        "run_id": "run-00000001",
        "candidate": {
            "strategy_id": "swing_s2_breakout",
            "timeframe": "swing",
            "instrument": {"exchange": "NSE", "symbol": "ABC", "segment": "delivery"},
            "side": "buy",
            "entry_type": "stop",
            "entry": "480",
            "stop_loss": "461.10",
            "targets": [{"price": "518", "pct_qty": 100}],
            "valid_until": "2026-12-20T10:00:00+00:00",
            "atr": "12",
            "holding_days_max": 20,
            "snapshot_ids": ["s"],
            "as_of": "2026-12-12T10:00:00+00:00",
        },
        "reasons": {"technical": ["x"]},
        "knowledge_used": ["knowledge/20-recommendation-playbooks/swing-positional-playbook.md#3"],
        "invalidation": {"text": "close below 461", "rule": "CLOSE_BELOW(461)"},
        "votes": [{"agent": "technical-trader", "bias": "bull", "strength": "0.9"}],
        "regime": {},
        "news_check": "none",
    }
    RecommendationIn.model_validate(rec)  # the base record is valid
    target = rec if where == "top" else rec["candidate"]
    target[field] = True  # type: ignore[index]
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        RecommendationIn.model_validate(rec)


# ── TRADING_MODE=paper (retcom_market/safety.py) ─────────────────────────────────────────────────
def test_trading_mode_defaults_to_paper_and_refuses_anything_else() -> None:
    from retcom_market.safety import TradingModeError, require_paper, trading_mode

    assert trading_mode({}) == "paper"
    assert trading_mode({"TRADING_MODE": " Paper "}) == "paper"
    for bad in ("live", "LIVE", "real", "", "paper,live"):
        with pytest.raises(TradingModeError) as e:
            require_paper({"TRADING_MODE": bad})
        assert bad not in str(e.value) or bad == ""  # the value is never echoed


@pytest.mark.parametrize(
    "mod",
    [
        "retcom_market.strategies.__main__",
        "retcom_market.advisor.cli",
        "retcom_market.md.__main__",
        "retcom_market.scanner.__main__",
        "retcom_market.jobs.__main__",
    ],
)
def test_entry_points_refuse_to_start_outside_paper_mode(
    mod: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib

    from retcom_market.safety import TradingModeError

    monkeypatch.setenv("TRADING_MODE", "live")
    with pytest.raises(TradingModeError):
        importlib.import_module(mod).main(["--help"])
