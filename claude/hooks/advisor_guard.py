#!/usr/bin/env python3
"""PreToolUse guard for the Financial Advisor agents.

Modes (argv[1]):
  orders     - workspace-wide: block any Bash/WebFetch call that looks like placing, modifying or
               cancelling a broker order. The advisor only recommends; it never trades.
  specialist - advisor agents: allow only the advisor/news CLIs in Bash, block Write/Edit,
               block reads of secrets.
Exit 2 = block (reason on stderr). Exit 0 = no objection (normal permission rules still apply).
"""

from __future__ import annotations

import json
import re
import sys

ORDER_PATTERNS = re.compile(
    r"(place_?order|modify_?order|cancel_?order|/orders?/(regular|place|modify|cancel)"
    r"|/v\d/order|order/place|placeorder|kite\.orders|smartapi.*order|gtt/|basket_?order)",
    re.IGNORECASE,
)
SECRET_PATH = re.compile(
    r"(^|/)(\.env(\.[^/]*)?|.*\.(pem|key)|id_rsa[^/]*|credentials[^/]*|secrets?[^/]*)$", re.I
)
CLI_PREFIX = re.compile(r"^\s*(stock-market/bin|\./bin|bin)/(advisor|news)(\s|$)")
SAFE_UNQUOTED = re.compile(r"^[A-Za-z0-9_\-./:,=@+%]*$")
# Decisions only the user takes (approve, promote, roll back, pause, change weights). Agents
# propose; these run only from the user's own terminal or the web app (ARCHITECTURE.md §5.3).
USER_ONLY = re.compile(
    r"\badvisor\s+(change\s+(accept|reject|rollback)"
    r"|strategy\s+(decide|promote|retire|resume)"
    r"|agents\s+(pause|resume|reweight\s+.*--apply))\b"
)


def allowed_bash(cmd: str) -> bool:
    """Exactly one advisor/news CLI call. Arguments are plain words or single-quoted strings
    (no expansion inside single quotes). Anything else (operators, $, backticks, double quotes,
    redirection, newlines outside quotes, heredocs) is refused."""
    if not CLI_PREFIX.match(cmd):
        return False
    i, n = 0, len(cmd)
    word = ""
    while i < n:
        ch = cmd[i]
        if ch == "'":
            j = cmd.find("'", i + 1)
            if j < 0:
                return False
            i = j + 1
            continue
        if ch in " \t":
            if not SAFE_UNQUOTED.match(word):
                return False
            word = ""
            i += 1
            continue
        word += ch
        i += 1
    return bool(SAFE_UNQUOTED.match(word))


def block(reason: str) -> None:
    print(reason, file=sys.stderr)
    sys.exit(2)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "orders"
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        block("advisor_guard: unreadable hook input")
        return
    tool = str(event.get("tool_name", ""))
    tin = event.get("tool_input") or {}
    text = json.dumps(tin)

    if tool in ("Bash", "WebFetch") and ORDER_PATTERNS.search(text):
        block("Blocked: Retcom advisor never places, modifies or cancels orders. Recommend only.")

    if mode != "specialist":
        return
    if tool in ("Write", "Edit", "NotebookEdit"):
        block(
            "Blocked: advisor agents are read-only. Save reports with `stock-market/bin/advisor`."
        )
    if tool == "Bash":
        cmd = str(tin.get("command", ""))
        if not allowed_bash(cmd):
            block("Blocked: advisor agents may only run stock-market/bin/advisor or bin/news.")
        if USER_ONLY.search(cmd):
            block("Blocked: approvals, promotions, rollbacks, pauses and reweights are the user's.")
    if tool in ("Read", "Grep", "Glob"):
        path = str(tin.get("file_path") or tin.get("path") or tin.get("pattern") or "")
        if SECRET_PATH.search(path):
            block("Blocked: secrets are not readable by advisor agents.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # fail closed: a crash in the guard must block, not allow
        block(f"advisor_guard error ({type(exc).__name__}); call blocked")
