"""``llm.toml`` (routing) and the secrets/env settings, both validated."""

from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULTS = Path(__file__).resolve().parent / "defaults" / "llm.toml"
Role = Literal[
    "news", "fundamental", "technical", "fundtech", "options", "reviewer", "advisor",
    "chat", "chat_intent",
]  # fmt: skip
CHAT_ROLES: frozenset[Role] = frozenset({"chat", "chat_intent"})  # the advisor chat (backend)
ModelId = Annotated[str, Field(pattern=r"^~?[a-z0-9_.\-]+/[A-Za-z0-9_.\-]+(:[a-z]+)?$")]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ProviderCfg(_Strict):
    base_url: Annotated[str, Field(pattern=r"^https://")]
    timeout_s: Annotated[int, Field(ge=5, le=600)]
    catalog_ttl_s: Annotated[int, Field(ge=60, le=604800)]
    free_only: bool = True
    data_collection: Literal["allow", "deny"] = "allow"
    reasoning_effort: Literal["low", "medium", "high"] | None = None


class LimitsCfg(_Strict):
    session_requests: Annotated[int, Field(ge=1, le=200)]
    summary_reserve: Annotated[int, Field(ge=0, le=20)] = 0
    daily_requests: Annotated[int, Field(ge=1, le=5000)]
    chat_daily_requests: Annotated[int, Field(ge=0, le=5000)]
    prompt_chars: Annotated[int, Field(ge=1000, le=400_000)]
    chat_prompt_chars: Annotated[int, Field(ge=1000, le=1_000_000)]
    rate_limit_wait_s: Annotated[int, Field(ge=0, le=300)]
    unhealthy_after: Annotated[int, Field(ge=1, le=20)]
    unhealthy_minutes: Annotated[int, Field(ge=1, le=1440)]

    @model_validator(mode="after")
    def _chat_inside_total(self) -> LimitsCfg:
        if self.chat_daily_requests > self.daily_requests:
            raise ValueError("chat_daily_requests cannot be above daily_requests")
        return self


class RoleCfg(_Strict):
    models: Annotated[tuple[ModelId, ...], Field(min_length=1, max_length=3)]
    max_tokens: Annotated[int, Field(ge=256, le=32000)]


class LlmCfg(_Strict):
    openrouter: ProviderCfg
    limits: LimitsCfg
    roles: dict[Role, RoleCfg]


def load(path: Path | None = None) -> LlmCfg:
    with (path or DEFAULTS).open("rb") as f:
        return LlmCfg.model_validate(tomllib.load(f))


@lru_cache
def default_cfg() -> LlmCfg:
    return load()


class LlmSettings(BaseSettings):
    """Secrets from the environment or ``stock-market/.env`` (git-ignored); never logged."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    openrouter_api_key: SecretStr | None = None


@lru_cache
def get_settings() -> LlmSettings:
    return LlmSettings()
