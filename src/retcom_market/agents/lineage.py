"""AI lineage of an agent-sourced recommendation (Milestone D, docs/DATA_LINEAGE.md §7).

What the pipeline can know: which agent definition (prompt template) and skill files were in
force, their content hashes, the model *declared* in the registry, and the knowledge files those
agents cite. What it cannot know: the exact model snapshot the provider served, the sampled
response, or the full prompt text at run time - Claude Code runs the agents and hands the
pipeline a structured candidate, not the model call. So an agent decision is auditable and its
inputs can be reconstructed (snapshot checksums), but it is never an exact replay.

No prompt text, no secrets and no user data are stored: only ids, versions and hashes.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from functools import cache
from pathlib import Path
from typing import Any

from retcom_market.agents import registry

AGENT_LINEAGE_VERSION = "agent-lineage.v1"
CLAUDE_DIR = Path(__file__).resolve().parents[3] / "claude"
REPRODUCIBILITY = "non_reproducible_provider_inference"
REPLAY = "input_reconstruction"  # snapshots and checksums recorded; model output not replayable


@cache
def _file_hash(path: Path, mtime_ns: int, size: int) -> str:
    del mtime_ns, size  # cache key only: a changed file is hashed again
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def file_hash(path: Path) -> str | None:
    if not path.is_file():
        return None
    st = path.stat()
    return _file_hash(path, st.st_mtime_ns, st.st_size)


def agent_entry(agent_id: str, root: Path = CLAUDE_DIR) -> dict[str, Any]:
    cid = registry.canonical(agent_id)
    spec = registry.AGENTS.get(cid)
    if spec is None:
        return {"id": agent_id, "known": False}
    skills = []
    for sid in registry.skills_of(cid):
        sk = registry.SKILLS.get(sid)
        skills.append(
            {
                "id": sid,
                "version": None if sk is None else sk.version,
                "sha256": file_hash(root / "skills" / sid / "SKILL.md"),
            }
        )
    return {
        "id": cid,
        "known": True,
        "role": spec.role,
        "definition_sha256": file_hash(root / "agents" / f"{cid}.md"),
        "model_declared": spec.model,
        "skills": skills,
        "knowledge_refs": sorted(spec.knowledge),
    }


def agent_lineage(agent_ids: Iterable[str], root: Path = CLAUDE_DIR) -> dict[str, Any]:
    """Lineage block for the agents behind one decision (empty ids are skipped)."""
    entries = [agent_entry(a, root) for a in dict.fromkeys(a for a in agent_ids if a)]
    hashes = sorted(
        h
        for e in entries
        for h in [e.get("definition_sha256"), *(s["sha256"] for s in e.get("skills", []))]
        if h
    )
    missing = [e["id"] for e in entries if e.get("known") and e.get("definition_sha256") is None]
    return {
        "lineage_version": AGENT_LINEAGE_VERSION,
        "provider": "anthropic",
        "runtime": "claude-code subagents (agent files in stock-market/claude/)",
        "model_observed": None,  # the pipeline never sees the model call
        "prompt_set_sha256": "sha256:" + hashlib.sha256("\n".join(hashes).encode()).hexdigest()
        if hashes
        else None,
        "agents": entries,
        "definitions_missing": missing,
        "reproducibility": REPRODUCIBILITY,
        "replay": REPLAY,
    }
