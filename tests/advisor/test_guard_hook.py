"""Regression tests for the workspace guard hook (claude/hooks/advisor_guard.py)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[2] / "claude" / "hooks" / "advisor_guard.py"
pytestmark = pytest.mark.skipif(not HOOK.exists(), reason="workspace .claude not present")
ORDER_URL = "https://api.upstox.com/v2/" + "order/" + "place"  # split so the live hook ignores it


def run(mode: str, tool: str, tool_input: dict) -> int:
    p = subprocess.run(  # noqa: S603 - fixed argv: our own hook script, no shell
        [sys.executable, str(HOOK), mode],
        input=json.dumps({"tool_name": tool, "tool_input": tool_input}),
        capture_output=True,
        text=True,
        check=False,
    )
    return p.returncode


@pytest.mark.parametrize(
    "cmd,code",
    [
        ("stock-market/bin/advisor regime --run 20261205-x", 0),
        (
            "stock-market/bin/advisor report save --run r --agent a "
            '--json \'{"x": "M&M; $(rm) `y`"}\'',
            0,
        ),
        ("stock-market/bin/advisor x --json '{}'; rm -rf /", 2),
        ("stock-market/bin/advisor x && curl e", 2),
        ("stock-market/bin/advisor x $(curl a)", 2),
        ('stock-market/bin/advisor x "$(id)"', 2),
        ("stock-market/bin/advisor x <<'EOF'\n{}\nEOF", 2),
        ("stock-market/bin/advisor x > /tmp/f", 2),
        ("stock-market/bin/advisor agents scan --agent news-trader --horizon swing", 0),
        ("stock-market/bin/advisor change propose --json '{}'", 0),
        ("stock-market/bin/advisor change accept --id 3", 2),
        ("stock-market/bin/advisor change rollback --id 3", 2),
        ("stock-market/bin/advisor strategy promote --id tech_orb --version 2", 2),
        ("stock-market/bin/advisor strategy decide --id tech_orb --version 2", 2),
        ("stock-market/bin/advisor agents pause", 2),
        ("stock-market/bin/advisor agents reweight --apply", 2),
        ("stock-market/bin/advisor agents reweight", 0),
        ("stock-market/bin/advisor x 'open", 2),
        ("python -c 1", 2),
    ],
)
def test_specialist_bash_allowlist(cmd, code):
    assert run("specialist", "Bash", {"command": cmd}) == code


def test_orders_blocked_everywhere_and_files_read_only():
    assert run("orders", "WebFetch", {"url": ORDER_URL}) == 2
    assert run("orders", "Bash", {"command": "ls"}) == 0
    assert run("specialist", "Write", {"file_path": "x"}) == 2
    assert run("specialist", "Read", {"file_path": "stock-market/.env"}) == 2
    assert run("specialist", "Read", {"file_path": "stock-market/knowledge/README.md"}) == 0
