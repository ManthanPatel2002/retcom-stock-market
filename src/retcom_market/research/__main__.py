"""``python -m retcom_market.research mode|models|probe|status`` (read-only, except that ``probe``
sends one small test request per model role).

- ``mode``: prints ``manual`` or ``scheduled`` (the deploy scripts ask before they start research).
- ``models``: every configured model with its live availability and usage.
- ``probe``: asks each role for a tiny structured answer, to prove the key and the models work.
- ``status``: the latest sessions."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.safety import require_paper


class ProbeOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trend: Literal["up", "down"]
    symbol: str


PROBE_SYSTEM = "Read the JSON. Say whether the price went up or down. Reply with JSON only."
PROBE_USER = '{"symbol": "TEST", "closes": ["100", "104", "109"]}'


def _engine() -> Engine:
    from retcom_market.advisor import db, store

    return db.make_engine(store.database_url()[0])


def probe(engine: Engine, only: str | None = None) -> list[dict[str, Any]]:
    from retcom_market.llm.errors import LlmError
    from retcom_market.llm.router import ModelRouter

    router, out = ModelRouter(engine), []
    for role in router.cfg.roles:
        if only is not None and role != only:
            continue
        try:
            a = router.ask(role, PROBE_SYSTEM, PROBE_USER, ProbeOut)
            ok = a.value.trend == "up" and a.value.symbol == "TEST"
            out.append({"role": role, "ok": ok, "model": a.model, "requests": a.requests,
                        "tokens": a.prompt_tokens + a.completion_tokens})  # fmt: skip
        except LlmError as e:
            out.append({"role": role, "ok": False, "error": e.code, "detail": str(e)})
            if not e.transient:
                break
    return out


def main(argv: Sequence[str] | None = None) -> int:
    require_paper()
    p = argparse.ArgumentParser(prog="research")
    sub = p.add_subparsers(dest="cmd", required=True)
    for c in ("mode", "models", "status"):
        sub.add_parser(c)
    sub.add_parser("probe").add_argument("--role")
    a = p.parse_args(argv)
    if a.cmd == "mode":
        from retcom_market.research.config import trigger_mode

        print(trigger_mode())
        return 0
    eng = _engine()
    if a.cmd == "models":
        from retcom_market.llm.router import ModelRouter

        print(json.dumps(ModelRouter(eng).registry(), indent=2))
        return 0
    if a.cmd == "probe":
        rows = probe(eng, a.role)
        print(json.dumps(rows, indent=2))
        return 0 if rows and all(r["ok"] for r in rows) else 1
    from retcom_market.research import view

    with Session(eng) as s:
        print(json.dumps(view.history(s, datetime.now(UTC)), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
