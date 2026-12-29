"""Manual mode: timers cannot start full research; monitoring jobs keep running."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from retcom_market.advisor import cli as acli
from retcom_market.agents import cli as agents_cli
from retcom_market.jobs.config import load_jobs, load_schedule
from retcom_market.jobs.handlers import validate_payload
from retcom_market.research import config

ROOT = Path(__file__).resolve().parents[2]


def test_manual_is_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RESEARCH_TRIGGER_MODE", raising=False)
    monkeypatch.setitem(config.ResearchSettings.model_config, "env_file", None)
    assert config.trigger_mode() == "manual"
    monkeypatch.setenv("RESEARCH_TRIGGER_MODE", "always")
    with pytest.raises(ValueError, match="research_trigger_mode"):
        config.trigger_mode()


@pytest.mark.parametrize(
    ("mode", "args", "runs"),
    [("manual", [], False), ("manual", ["--force"], True), ("scheduled", [], True)],
)
def test_the_timer_command_is_a_no_op_in_manual_mode(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path,
    mode: str, args: list[str], runs: bool,
) -> None:  # fmt: skip
    monkeypatch.setenv("RESEARCH_TRIGGER_MODE", mode)
    monkeypatch.setattr(acli.store, "database_url", lambda: (f"sqlite:///{tmp_path / 't.db'}", ""))
    monkeypatch.setattr(agents_cli, "run_code_only", lambda *_a: {"ran": True})
    assert acli.main(["agents", "run", "--when", "daily", *args]) == 0
    assert ("ran" in json.loads(capsys.readouterr().out)) is runs


def test_the_worker_keeps_the_safety_jobs_and_never_schedules_research() -> None:
    jobs = load_jobs()
    kinds = {e.kind for e in load_schedule(jobs=jobs).job}
    assert {"paper_update", "paper_guard", "opp_monitor", "provider_health"} <= kinds
    assert not [k for k in kinds if k.startswith("research")]
    assert jobs.kinds["paper_update"] == jobs.kinds["paper_guard"] == "monitor"
    assert jobs.worker.reserved == "monitor"


def test_research_jobs_cannot_be_queued_by_hand() -> None:
    with pytest.raises(ValueError, match="only by a research session"):
        validate_payload("research_stage", {})


def test_the_timer_scripts_ask_for_the_mode() -> None:
    for f in ("advisor-run.sh", "strategies-research.sh", "retcom-strategies-intraday.service"):
        assert "retcom_market.research mode" in (ROOT / "deploy" / f).read_text()
    assert "strategies scan" not in (ROOT / "deploy/retcom-md-bulk.service").read_text()
