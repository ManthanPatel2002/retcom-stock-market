"""Persist gateway provider status to ``md.provider_status`` (upsert, throttled) and restore the
counters on start, so reliability survives restarts. Only counters, times and error codes are
stored: never arguments, payloads or secrets."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.gateway.registry import Gateway, ProviderStatus, State
from retcom_market.md.db import ProviderStatus as Row


@dataclass
class DbStatusSink:
    engine: Engine
    min_interval_s: float = 30.0  # per provider, unless the state changed
    clock: Callable[[], float] = time.monotonic
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    _last: dict[str, tuple[float, str]] = field(default_factory=dict)

    def record(self, status: ProviderStatus, state: State) -> None:
        prev = self._last.get(status.name)
        t = self.clock()
        if prev is not None and prev[1] == state and t - prev[0] < self.min_interval_s:
            return
        self.write(status, state)
        self._last[status.name] = (t, state)

    def write(self, st: ProviderStatus, state: State) -> None:
        values: dict[str, Any] = {
            "provider": st.name,
            "enabled": st.enabled,
            "verification": st.verification,
            "state": state,
            "successes": st.successes,
            "failures": st.failures,
            "reliability": Decimal(str(round(st.reliability, 4))),
            "latency_ms": None if st.latency_ms is None else Decimal(str(round(st.latency_ms, 3))),
            "breaker": st.breaker,
            "last_success_at": st.last_success_at,
            "last_failure_at": st.last_failure_at,
            "last_error_code": st.last_error_code[:40],
            "quota_used": st.quota_used,
            "tools": list(st.tools),
            "tools_sha256": st.tools_sha256,
            "schema_drift": st.schema_drift,
            "updated_at": self.now(),
        }
        stmt = insert(Row).values(**values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[Row.provider],
            set_={k: stmt.excluded[k] for k in values if k != "provider"},
        )
        with self.engine.begin() as c:
            c.execute(stmt)

    def restore(self, gw: Gateway) -> int:
        """Seed the gateway's counters from the stored rows (config flags stay from the specs)."""
        with Session(self.engine) as s:
            rows = s.scalars(select(Row)).all()
        n = 0
        for r in rows:
            try:
                st = gw.status(r.provider)
            except KeyError:
                continue  # provider removed from config: its row is kept, not used
            st.successes, st.failures = int(r.successes), int(r.failures)
            st.last_success_at, st.last_failure_at = r.last_success_at, r.last_failure_at
            st.last_error_code = r.last_error_code
            st.latency_ms = None if r.latency_ms is None else float(r.latency_ms)
            n += 1
        return n


def stored(engine: Engine) -> list[dict[str, Any]]:
    """Stored rows for the API (``/api/v1/providers``), newest state per provider."""
    with Session(engine) as s:
        rows = s.scalars(select(Row).order_by(Row.provider)).all()
    return [
        {
            "provider": r.provider,
            "state": r.state,
            "successes": int(r.successes),
            "failures": int(r.failures),
            "reliability": str(r.reliability),
            "latency_ms": None if r.latency_ms is None else str(r.latency_ms),
            "breaker": r.breaker,
            "last_success_at": r.last_success_at,
            "last_failure_at": r.last_failure_at,
            "last_error_code": r.last_error_code,
            "quota_used": r.quota_used,
            "tools": list(r.tools or []),
            "tools_sha256": r.tools_sha256,
            "schema_drift": r.schema_drift,
            "updated_at": r.updated_at,
        }
        for r in rows
    ]
