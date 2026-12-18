"""``bin/scanner universe|eod|list`` (paper-only; never submits or trades).

- ``universe [--day D]``: build + save the universe snapshot, print counts by reason.
- ``eod [--day D] [--strategy ID ...] [--force]``: one EOD scan of trading strategy versions.
- ``list [--state S] [--limit N]``: active opportunities, newest first.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Sequence
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from retcom_market.safety import require_paper

IST = ZoneInfo("Asia/Kolkata")


def main(argv: Sequence[str] | None = None) -> int:
    require_paper()
    p = argparse.ArgumentParser(prog="scanner")
    sub = p.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("universe")
    u.add_argument("--day", type=date.fromisoformat)
    e = sub.add_parser("eod")
    e.add_argument("--day", type=date.fromisoformat)
    e.add_argument("--strategy", action="append", default=[])
    e.add_argument("--force", action="store_true", help="rescan even with no new bars")
    ls = sub.add_parser("list")
    ls.add_argument("--state")
    ls.add_argument("--limit", type=int, default=50)
    a = p.parse_args(argv)

    from retcom_market.md.settings import get_settings

    st = get_settings()
    if st.database_url is None:
        print("error: DATABASE_URL is not set")
        return 2
    eng = create_engine(st.database_url.get_secret_value(), pool_pre_ping=True)
    day = getattr(a, "day", None) or datetime.now(IST).date()
    if a.cmd == "universe":
        from retcom_market.scanner import universe

        ms = universe.build(eng, day)
        universe.save(eng, day, ms)
        print(json.dumps({"day": day.isoformat(), "by_reason": Counter(m.reason for m in ms)}))
        return 0
    if a.cmd == "eod":
        from retcom_market.scanner.engine import run_eod
        from retcom_market.strategies.templates import REGISTRY

        unknown = [x for x in a.strategy if x not in REGISTRY]
        if unknown:
            print(f"error: unknown strategy {unknown}")
            return 2
        strats = [REGISTRY[x] for x in a.strategy] or list(REGISTRY.values())
        out = run_eod(eng, day, strats, data_dir=st.data_dir(), force=a.force)
        print(json.dumps([o.__dict__ for o in out], indent=1, default=str))
        return 0
    from retcom_market.advisor import db as adb

    o = adb.Opportunity
    q = select(o).order_by(o.updated_at.desc()).limit(max(1, min(a.limit, 500)))
    if a.state:
        q = q.where(o.state == a.state)
    with Session(eng) as s:
        rows = s.scalars(q).all()
        print(
            json.dumps(
                [
                    {
                        k: getattr(r, k)
                        for k in (
                            "id",
                            "strategy_id",
                            "strategy_version",
                            "symbol",
                            "side",
                            "state",
                            "setup_day",
                            "trigger",
                            "entry",
                            "stop",
                            "rec_id",
                        )
                    }
                    for r in rows
                ],
                indent=1,
                default=str,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
