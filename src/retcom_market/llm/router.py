"""The model router: picks models for a role, enforces the request budget, logs every request in
``advisor.llm_calls``, waits once for a per-minute limit, and retries once with a different first
model when an answer does not match the schema. It never returns unchecked model output."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor import db
from retcom_market.llm.config import CHAT_ROLES, LlmCfg, Role, default_cfg, get_settings
from retcom_market.llm.errors import LlmError
from retcom_market.llm.openrouter import (
    CatalogModel,
    OpenRouter,
    RateLimited,
    Reply,
    strict_schema,
)

log = logging.getLogger("retcom.llm")
BUDGET_LOCK = 0x4C_4C_4D_42  # advisory lock key ("LLMB")
SUMMARY_ROLES: tuple[Role, ...] = ("reviewer", "advisor")  # run last: requests are kept for them
_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


@dataclass(frozen=True)
class Answer[M: BaseModel]:
    value: M
    model: str
    requests: int
    prompt_tokens: int
    completion_tokens: int


def parse[M: BaseModel](text_: str, output: type[M]) -> M:
    """Strict JSON → ``output``. Raises ``LlmError("invalid_output")``."""
    m = _FENCE.match(text_)
    try:
        doc = json.loads(m.group(1) if m else text_, parse_float=Decimal)
        return output.model_validate(doc)
    except (ValueError, ValidationError, RecursionError):
        raise LlmError("invalid_output", 200) from None


@dataclass(frozen=True)
class ChatBudget:
    """The chat's share of today's requests. ``left`` also respects the shared daily total."""

    used: int
    limit: int
    left: int
    resets_at: datetime


def day_start(now: datetime) -> datetime:
    """Provider quotas and ours run on UTC days."""
    return now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)


def _chat_since(s: Session, since: datetime) -> int:
    c = db.LlmCall
    q = select(func.count()).select_from(c).where(c.created_at >= since, c.role.in_(CHAT_ROLES))
    return s.scalar(q) or 0


def chat_budget(s: Session, now: datetime, cfg: LlmCfg | None = None) -> ChatBudget:
    lim, day, c = (cfg or default_cfg()).limits, day_start(now), db.LlmCall
    total = s.scalar(select(func.count()).select_from(c).where(c.created_at >= day)) or 0
    used = _chat_since(s, day)
    left = max(0, min(lim.chat_daily_requests - used, lim.daily_requests - total))
    return ChatBudget(used, lim.chat_daily_requests, left, day + timedelta(days=1))


class ModelRouter:
    def __init__(
        self,
        engine: Engine,
        client: OpenRouter | None = None,
        cfg: LlmCfg | None = None,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.cfg = cfg or default_cfg()
        self.client = client or OpenRouter(self.cfg.openrouter, get_settings().openrouter_api_key)
        self.engine, self.now, self.sleep = engine, now, sleep
        self._catalog: dict[str, CatalogModel] | None = None
        self._catalog_at = datetime.min.replace(tzinfo=UTC)
        self._lock = threading.Lock()

    # -- models ------------------------------------------------------------------------------
    def catalog(self) -> dict[str, CatalogModel]:
        with self._lock:
            age = self.now() - self._catalog_at
            if self._catalog is None or age > timedelta(seconds=self.cfg.openrouter.catalog_ttl_s):
                self._catalog = self.client.catalog()
                self._catalog_at = self.now()
            return self._catalog

    def unhealthy(self) -> set[str]:
        """Models whose last N requests (as first choice) all failed recently."""
        lim = self.cfg.limits
        since = self.now() - timedelta(minutes=lim.unhealthy_minutes)
        c = db.LlmCall
        with Session(self.engine) as s:
            rows = s.execute(
                select(c.requested, c.model, c.status, c.error_code)
                .where(c.created_at >= since, c.status != "started")
                .order_by(c.id.desc())
                .limit(200)
            ).all()
        streak: dict[str, int] = {}
        closed: set[str] = set()
        for requested, served, status, code in rows:
            if status == "ok":
                closed.add(served)
                continue
            if code in ("auth", "budget", "connection", "rate_limited", "bad_request",
                        "cancelled"):  # fmt: skip
                continue  # says nothing about the model
            m = served or (requested[0] if requested else "")
            if m and m not in closed:
                streak[m] = streak.get(m, 0) + 1
        return {m for m, n in streak.items() if n >= lim.unhealthy_after}

    def usable(self, role: Role, *, tools: bool = False) -> list[str]:
        """The role's models that exist, are free, can do JSON-schema output (and tool calls when
        ``tools``) and are healthy."""
        cat, bad = self.catalog(), self.unhealthy()
        out = []
        for mid in self.cfg.roles[role].models:
            m = cat.get(mid)
            if m is None or not m.structured or (tools and not m.tools) or mid in bad:
                continue
            if self.cfg.openrouter.free_only and not m.free:
                continue
            out.append(mid)
        return out

    def registry(self) -> list[dict[str, Any]]:
        """Every configured model with its live facts and usage, for the UI and the CLI."""
        try:
            cat: dict[str, CatalogModel] | None = self.catalog()
        except LlmError:
            cat = None
        roles: dict[str, list[str]] = {}
        for role, rc in self.cfg.roles.items():
            for mid in rc.models:
                roles.setdefault(mid, []).append(role)
        return [
            {**registry_row(mid, rs, cat), **usage}
            for mid, rs in roles.items()
            for usage in [model_usage(self.engine, mid)]
        ]

    # -- budget and log ----------------------------------------------------------------------
    def reserve(self, session_id: str | None, role: Role, models: list[str], sha: str) -> int:
        """Count today's requests and log this one before it is sent. ``LlmError("budget")`` when
        the day, the session or the chat's share is used up."""
        lim, now, c = self.cfg.limits, self.now(), db.LlmCall
        day = day_start(now)
        with Session(self.engine) as s, s.begin():
            if s.get_bind().dialect.name == "postgresql":  # parallel agents: count, then insert
                s.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": BUDGET_LOCK})
            today = s.scalar(select(func.count()).select_from(c).where(c.created_at >= day)) or 0
            mine = 0
            if session_id is not None:
                mine = (
                    s.scalar(select(func.count()).select_from(c).where(c.session_id == session_id))
                    or 0
                )
            cap = lim.session_requests - (0 if role in SUMMARY_ROLES else lim.summary_reserve)
            chat = _chat_since(s, day) if role in CHAT_ROLES else 0
            if (
                today >= lim.daily_requests
                or mine >= cap
                or (role in CHAT_ROLES and chat >= lim.chat_daily_requests)
            ):
                raise LlmError("budget")
            row = c(created_at=now, session_id=session_id, role=role, requested=models,
                    prompt_sha256=sha)  # fmt: skip
            s.add(row)
            s.flush()
            return row.id

    def record(self, call_id: int, t0: float, reply: Reply | None, err: LlmError | None) -> None:
        """Finish the log row of one request (``t0`` from ``time.monotonic()``)."""
        with Session(self.engine) as s, s.begin():
            row = s.get(db.LlmCall, call_id)
            if row is None:
                return
            row.latency_ms = int((time.monotonic() - t0) * 1000)
            row.status = "ok" if err is None else "error"
            if err is not None:
                row.error_code, row.http_status = err.code, err.http_status
            if reply is not None:
                row.model, row.http_status = reply.model, 200
                row.prompt_tokens = reply.prompt_tokens
                row.completion_tokens = reply.completion_tokens
                row.cost_usd = reply.cost_usd

    # -- the call ----------------------------------------------------------------------------
    def ask[M: BaseModel](
        self, role: Role, system: str, user: str, output: type[M], *, session_id: str | None = None
    ) -> Answer[M]:
        """At most 3 HTTP requests: the call, one wait-and-retry on a per-minute limit, and one
        retry when the answer is invalid (with the failing model moved to the end)."""
        if not self.client.configured:
            raise LlmError("not_configured")
        if len(system) + len(user) > self.cfg.limits.prompt_chars:
            raise LlmError("prompt_too_large")
        models = self.usable(role)
        if not models:
            raise LlmError("no_model")
        schema = strict_schema(output)
        sha = hashlib.sha256(f"{system}\n{user}".encode()).hexdigest()
        n = tokens_in = tokens_out = 0
        waited = repaired = False
        while True:
            call_id = self.reserve(session_id, role, models, sha)
            n += 1
            t0 = time.monotonic()
            reply: Reply | None = None
            try:
                reply = self.client.complete(
                    models, system, user, output.__name__, schema, self.cfg.roles[role].max_tokens
                )
                tokens_in += reply.prompt_tokens
                tokens_out += reply.completion_tokens
                value = parse(reply.text, output)
            except LlmError as e:
                self.record(call_id, t0, reply, e)
                log.warning("llm %s failed: %s", role, e.code)
                if isinstance(e, RateLimited) and not waited:
                    waited = True
                    wait = self._wait_for(e)
                    if wait is not None:
                        self.sleep(wait)
                        continue
                if e.code == "invalid_output" and not repaired:
                    repaired = True
                    models = _demote(models, reply.model if reply else models[0])
                    continue
                raise
            self.record(call_id, t0, reply, None)
            return Answer(value, reply.model, n, tokens_in, tokens_out)

    def _wait_for(self, e: RateLimited) -> float | None:
        """Seconds to wait, or None when the limit resets too late (the daily quota)."""
        cap = self.cfg.limits.rate_limit_wait_s
        if e.retry_after_s is not None:
            wait = float(e.retry_after_s)
        elif e.reset_ms is not None:
            wait = e.reset_ms / 1000 - self.now().timestamp()
        else:
            wait = 20.0
        return max(wait, 1.0) if wait <= cap else None


def _demote(models: list[str], failed: str) -> list[str]:
    bad = failed if failed in models else models[0]
    return [m for m in models if m != bad] + [bad]


def registry_row(mid: str, roles: list[str], cat: dict[str, CatalogModel] | None) -> dict[str, Any]:
    m = None if cat is None else cat.get(mid)
    return {
        "provider": "openrouter",
        "model": mid,
        "roles": roles,
        "available": None if cat is None else m is not None,
        "free": None if m is None else m.free,
        "context_length": None if m is None else m.context_length,
        "structured_output": None if m is None else m.structured,
        "tool_calls": None if m is None else m.tools,
    }


def model_usage(engine: Engine, mid: str, days: int = 30) -> dict[str, Any]:
    """Requests this model answered, and those that failed with it as the first choice."""
    c = db.LlmCall
    since = datetime.now(UTC) - timedelta(days=days)
    with Session(engine) as s:
        rows = s.execute(
            select(c.requested, c.model, c.status, c.latency_ms, c.prompt_tokens,
                   c.completion_tokens)
            .where(c.created_at >= since, c.status != "started")
            .order_by(c.id.desc()).limit(2000)
        ).all()  # fmt: skip
    ok = [r for r in rows if r.status == "ok" and r.model == mid]
    bad = [r for r in rows if r.status == "error"
           and (r.model or (r.requested or [""])[0]) == mid]  # fmt: skip
    n = len(ok) + len(bad)
    return {
        "requests": n,
        "error_rate": None if n == 0 else round(len(bad) / n, 3),
        "avg_latency_ms": None if not ok else int(sum(r.latency_ms for r in ok) / len(ok)),
        "tokens": sum(r.prompt_tokens + r.completion_tokens for r in ok),
    }
