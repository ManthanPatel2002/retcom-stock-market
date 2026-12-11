"""Agent/skill registry and Claude Code files must agree (docs/agents/ARCHITECTURE.md §1, §4)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from retcom_market.agents import catalog
from retcom_market.agents.registry import (
    AGENTS,
    ALIASES,
    GLOBAL_SKILLS,
    SKILLS,
    TRADERS,
    canonical,
    covers,
    skills_of,
)
from retcom_market.strategies.templates import REGISTRY

REPO = Path(__file__).resolve().parents[2]
CLAUDE = REPO / "claude"
KNOWLEDGE = REPO / "knowledge"
KNOWLEDGE_NAMES = {p.name for p in KNOWLEDGE.rglob("*.md")}


def front(path: Path) -> dict[str, object]:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert m, f"{path} has no frontmatter"
    out: dict[str, object] = {}
    key = ""
    for line in m.group(1).splitlines():
        if line.startswith("  - ") and key == "skills":
            skills = out.setdefault("skills", [])
            assert isinstance(skills, list)
            skills.append(line[4:].strip())
        elif re.match(r"^[a-z\-]+:", line):
            key, _, val = line.partition(":")
            out[key] = val.strip() or []
    return out


def repo_path(p: str) -> Path:
    assert p.startswith("stock-market/"), p
    return REPO / p.removeprefix("stock-market/")


@pytest.mark.parametrize("aid", sorted(AGENTS))
def test_agent_file_matches_registry(aid: str) -> None:
    spec = AGENTS[aid]
    f = CLAUDE / "agents" / f"{aid}.md"
    assert f.exists(), f"missing {f}"
    fm = front(f)
    assert fm["name"] == aid
    assert fm["model"] == spec.model
    raw = fm.get("skills", [])
    assert isinstance(raw, list)
    listed = {str(x) for x in raw}
    assert set(spec.skills) <= listed, f"{aid}: registry skills not preloaded"
    assert listed <= set(SKILLS), f"{aid}: unknown skills {listed - set(SKILLS)}"
    for k in spec.knowledge:
        assert repo_path(k).exists(), k


@pytest.mark.parametrize("sid", sorted(SKILLS))
def test_skill_file_matches_registry(sid: str) -> None:
    f = CLAUDE / "skills" / sid / "SKILL.md"
    assert f.exists(), f"missing {f}"
    assert front(f)["name"] == sid
    text = f.read_text(encoding="utf-8")
    for k in SKILLS[sid].knowledge:
        assert repo_path(k).exists(), k
        assert k in text, f"{sid}: SKILL.md does not cite {k}"


def test_no_unregistered_skill_folders() -> None:
    folders = {p.name for p in (CLAUDE / "skills").iterdir() if p.is_dir()}
    assert folders == set(SKILLS)


def test_cited_knowledge_files_exist() -> None:
    """Every knowledge .md cited in an agent or skill file exists in the knowledge base."""
    bad: list[str] = []
    for f in [*(CLAUDE / "agents").glob("*.md"), *(CLAUDE / "skills").glob("*/SKILL.md")]:
        for tok in re.findall(r"([A-Za-z0-9_\-./]+\.md)", f.read_text(encoding="utf-8")):
            name = tok.rsplit("/", 1)[-1]
            if name in {"SKILL.md", "README.md", "ARCHITECTURE.md", "CURRENT-VS-TARGET.md"}:
                continue
            if name.startswith("CHANGELOG") or "/agents/" in tok or tok.endswith(f"{f.stem}.md"):
                continue
            if name not in KNOWLEDGE_NAMES:
                bad.append(f"{f.relative_to(CLAUDE)}: {tok}")
    assert not bad, bad


def test_traders_and_aliases() -> None:
    assert TRADERS == (
        "news-trader",
        "fundamental-trader",
        "technical-trader",
        "fundtech-trader",
        "option-trader",
    )
    for old, new in ALIASES.items():
        assert canonical(old) == new
        assert (CLAUDE / "agents" / f"{old}.md").exists()  # alias kept until Phase 6
    assert covers("option-trader", "swing", "option")
    assert not covers("option-trader", "long_term", "option")
    assert not covers("news-trader", "swing", "option")
    assert set(GLOBAL_SKILLS) <= set(skills_of("news-trader"))


def test_every_strategy_has_one_valid_owner() -> None:
    assert catalog.check_ownership() == []
    for s in REGISTRY.values():
        text = (CLAUDE / "agents" / f"{s.agent}.md").read_text(encoding="utf-8")
        assert f"`{s.id}`" in text, f"{s.agent}.md does not list {s.id}"


def test_strategy_meta() -> None:
    m = catalog.meta_for("options_weekly")
    assert m is not None and (m.agent, m.horizon, m.instrument) == (
        "option-trader",
        "swing",
        "option",
    )
    assert catalog.agent_for("swing_s1_pullback") == "technical-trader"
    assert catalog.agent_for("nope") is None
    assert {s.id for s in catalog.strategies_of("fundtech-trader")} >= {"swing_ft", "longterm_ft"}
