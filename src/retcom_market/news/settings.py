"""Runtime settings from environment variables or ``.env`` (git-ignored). Secrets stay SecretStr."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"  # stock-market/.env, any cwd


class NewsSettings(BaseSettings):
    # extra="ignore": the shared .env may hold variables for other tools.
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: SecretStr | None = None
    bls_api_key: SecretStr | None = None
    log_level: str = "INFO"


@lru_cache
def get_settings() -> NewsSettings:
    return NewsSettings()


def require_database_url() -> str:
    url = get_settings().database_url
    if url is None:
        raise RuntimeError("DATABASE_URL is not set (see README: news sync)")
    return url.get_secret_value()
