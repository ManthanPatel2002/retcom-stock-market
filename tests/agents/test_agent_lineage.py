"""AI lineage (agents/lineage.py): prompt files are hashed, the declared model matches the agent
file, a changed prompt changes the hash, and nothing claims an exact replay."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from retcom_market.agents import lineage, registry


def test_every_registered_agent_has_a_hashed_definition_and_consistent_model() -> None:
    for aid, spec in registry.AGENTS.items():
        e = lineage.agent_entry(aid)
        assert e["known"] and e["definition_sha256"], aid
        text = (lineage.CLAUDE_DIR / "agents" / f"{aid}.md").read_text(encoding="utf-8")
        m = re.search(r"^model:\s*(\w+)", text, re.M)
        assert m and m.group(1) == spec.model == e["model_declared"], aid
        assert all(s["sha256"] for s in e["skills"]), aid


def test_old_alias_resolves_and_unknown_agent_is_marked() -> None:
    assert lineage.agent_entry("technical-analyst")["id"] == "technical-trader"
    assert lineage.agent_entry("nobody") == {"id": "nobody", "known": False}


def test_a_changed_prompt_file_changes_the_prompt_set_hash(tmp_path: Path) -> None:
    root = tmp_path / "claude"
    shutil.copytree(lineage.CLAUDE_DIR / "agents", root / "agents")
    shutil.copytree(lineage.CLAUDE_DIR / "skills", root / "skills")
    a = lineage.agent_lineage(["technical-trader"], root)
    f = root / "agents" / "technical-trader.md"
    f.write_text(f.read_text(encoding="utf-8") + "\nextra rule\n", encoding="utf-8")
    b = lineage.agent_lineage(["technical-trader"], root)
    assert a["prompt_set_sha256"] != b["prompt_set_sha256"]
    f.unlink()
    c = lineage.agent_lineage(["technical-trader"], root)
    assert c["definitions_missing"] == ["technical-trader"]


def test_lineage_holds_ids_and_hashes_only_and_never_claims_replay() -> None:
    lin = lineage.agent_lineage(["fundamental-trader", "financial-advisor", ""])
    assert [a["id"] for a in lin["agents"]] == ["fundamental-trader", "financial-advisor"]
    assert lin["model_observed"] is None and lin["replay"] == "input_reconstruction"
    assert lin["reproducibility"] == "non_reproducible_provider_inference"
    text = json.dumps(lin)
    body = (lineage.CLAUDE_DIR / "agents" / "fundamental-trader.md").read_text(encoding="utf-8")
    long_lines = [ln.strip() for ln in body.splitlines() if len(ln.strip()) > 40]
    assert long_lines and not any(ln in text for ln in long_lines)  # no prompt text copied
    assert len(text) < 20_000  # references, not copied prompts
