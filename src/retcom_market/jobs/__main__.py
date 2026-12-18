"""``bin/jobs worker|enqueue|list|cancel|pause|resume|retry|schedule`` (paper only).

The worker is meant to run as ``deploy/retcom-worker.service`` (written, not enabled: switching
from the timers is a deploy decision, see docs/implementation/jobs-and-scheduler.md)."""

from __future__ import annotations

import argparse
import json
import signal
import threading
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from retcom_market.safety import require_paper


def _engine() -> Any:
    from retcom_market.md.settings import get_settings

    st = get_settings()
    if st.database_url is None:
        raise SystemExit("error: DATABASE_URL is not set")
    return st, create_engine(st.database_url.get_secret_value(), pool_pre_ping=True)


def main(argv: Sequence[str] | None = None) -> int:
    require_paper()
    p = argparse.ArgumentParser(prog="jobs")
    p.add_argument("--config", type=Path, help="jobs.toml (default: packaged)")
    p.add_argument("--schedule", type=Path, help="scheduler.toml (default: packaged)")
    sub = p.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("worker")
    w.add_argument("--no-schedule", action="store_true")
    w.add_argument("--once", action="store_true", help="one step, wait for its jobs, exit")
    e = sub.add_parser("enqueue")
    e.add_argument("kind")
    e.add_argument("--payload", default="{}", help="JSON object")
    e.add_argument("--dedupe-key")
    ls = sub.add_parser("list")
    ls.add_argument("--status")
    ls.add_argument("--limit", type=int, default=30)
    for c in ("cancel", "pause", "resume", "retry"):
        sub.add_parser(c).add_argument("id", type=int)
    sc = sub.add_parser("schedule", help="show the slots due in the next hours (queues nothing)")
    sc.add_argument("--hours", type=int, default=24)
    a = p.parse_args(argv)

    from retcom_market.jobs import queue, scheduler
    from retcom_market.jobs.config import load_jobs, load_schedule
    from retcom_market.jobs.handlers import validate_payload

    cfg = load_jobs(a.config)
    now = datetime.now(UTC)
    if a.cmd == "schedule":
        sch = load_schedule(a.schedule, cfg)
        until = now + timedelta(hours=max(1, min(a.hours, 24 * 14)))
        for ent, slot in scheduler.due(sch, now, until, scheduler.default_is_trading()):
            print(f"{slot:%a %Y-%m-%d %H:%M} IST  {ent.name:20} {ent.kind}")
        return 0
    st, eng = _engine()
    if a.cmd == "worker":
        from retcom_market.jobs.worker import Worker

        wk = Worker(eng, st, cfg, None if a.no_schedule else load_schedule(a.schedule, cfg))
        if a.once:
            wk.step()
            wk.drain()
            return 0
        stop = threading.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.set())
        wk.run(stop)
        return 0
    if a.cmd == "enqueue":
        payload = json.loads(a.payload)
        if not isinstance(payload, dict):
            print("error: --payload must be a JSON object")
            return 2
        validate_payload(a.kind, payload)
        jid = queue.enqueue(eng, cfg, a.kind, payload, now=now, requested_by="cli",
                            dedupe_key=a.dedupe_key)  # fmt: skip
        print(json.dumps({"id": jid, "duplicate": jid is None}))
        return 0
    if a.cmd == "list":
        from retcom_market.advisor import db as adb

        j = adb.Job
        q = select(j).order_by(j.id.desc()).limit(max(1, min(a.limit, 500)))
        if a.status:
            q = q.where(j.status == a.status)
        with Session(eng) as s:
            for r in s.scalars(q):
                print(f"{r.id:6} {r.status:9} {r.kind:16} p{r.priority:<3} try {r.attempts}/"
                      f"{r.max_attempts} {r.progress:3}% {r.error[:60]}")  # fmt: skip
        return 0
    try:
        if a.cmd == "cancel":
            out = queue.cancel(eng, a.id, now)
        elif a.cmd == "pause":
            out = queue.pause(eng, a.id)
        elif a.cmd == "resume":
            out = queue.resume(eng, a.id, now)
        else:
            out = queue.retry(eng, a.id, now)
    except queue.JobError as err:
        print(f"error: {err}")
        return 2
    print(json.dumps({"id": a.id, "status": out}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
