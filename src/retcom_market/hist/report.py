"""Morning report: what the night did, what failed, what is next. Markdown, no secrets."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

from retcom_market.hist.prices import IST
from retcom_market.hist.schedule import LAST_NIGHT, NIGHTS


def _gb(b: int) -> str:
    return f"{b / 1e9:.2f} GB"


def render(
    *,
    day: date,
    started: datetime,
    finished: datetime,
    stopped: str,
    calls: int,
    rows: int,
    summary: Sequence[tuple[int, str, str, int, int, int]],
    errors: Sequence[tuple[str, int]],
    sizes: Sequence[tuple[str, int]],
    coverage: dict[str, int],
    planned: int,
    pending: int,
    lake: dict[str, int],
    inbox: Sequence[tuple[str, str, int]],
    notes: Sequence[str] = (),
) -> str:
    lines = [
        f"# History backfill report {day.isoformat()}",
        "",
        f"Run {started.astimezone(IST):%Y-%m-%d %H:%M} -> {finished.astimezone(IST):%H:%M} IST; "
        f"stopped: **{stopped}**. "
        f"API calls {calls:,}; rows written {rows:,}.",
        f"Planned up to chunk **{planned}** of {LAST_NIGHT}; pending jobs {pending:,}.",
        "",
        "## Jobs by chunk",
        "",
        "| Chunk | Interval | Status | Jobs | Calls | Rows |",
        "|---|---|---|---|---|---|",
    ]
    lines += [f"| {n} | {iv} | {st} | {j:,} | {c:,} | {r:,} |" for n, iv, st, j, c, r in summary]
    lines += ["", "## Errors since run start", ""]
    lines += [f"- `{e}`: {k}" for e, k in errors] or ["- none"]
    lines += ["", "## Storage", ""]
    lines += [f"- hist.{t}: {_gb(b)}" for t, b in sizes]
    lines += [
        "",
        "## Coverage",
        "",
        f"- Securities with daily history: {coverage.get('daily_done', 0):,}",
        f"- Securities with any 1-minute year: {coverage.get('minute_any', 0):,}",
        f"- md-bulk Parquet imported this run: {lake.get('files', 0)} files, "
        f"{lake.get('rows', 0):,} rows",
        "",
        "## Inbox (manual files)",
        "",
    ]
    lines += [f"- {f}: {o} ({n} rows)" for f, o, n in inbox] or ["- no new files"]
    nxt = planned + 1 if pending == 0 else planned
    if NIGHTS.get(nxt):
        tasks = ", ".join(
            f"{t.universe} {t.interval} {'all' if t.years is None else '/'.join(map(str, t.years))}"
            for t in NIGHTS[nxt]
        )
        lines += ["", f"## Next: chunk {nxt}", "", f"- {tasks}"]
    if notes:
        lines += ["", "## Notes", ""] + [f"- {n}" for n in notes]
    return "\n".join(lines) + "\n"
