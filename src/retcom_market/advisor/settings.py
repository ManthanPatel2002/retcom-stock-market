"""Advisor settings from env / ``.env`` (git-ignored). Secrets stay SecretStr, never logged."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# stock-market/ (this file: stock-market/src/retcom_market/advisor/settings.py). Relative paths and
# .env resolve here, so runs started from the workspace root (claude -p, timers) use the same files.
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class AdvisorSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore", env_prefix=""
    )

    # PostgreSQL (approved). If unset, the advisor uses a local SQLite file for dev/dry runs.
    advisor_database_url: SecretStr | None = None
    database_url: SecretStr | None = None
    upstox_access_token: SecretStr | None = None  # read-only market data scope; daily token
    fred_api_key: SecretStr | None = None
    redis_url: SecretStr | None = None  # optional: live UI events (advisor/notify.py)
    advisor_data_dir: Path = Path("data/advisor")
    advisor_reports_dir: Path = Path("reports")
    advisor_inbox_dir: Path = Path("data/raw/inbox")

    @field_validator("advisor_data_dir", "advisor_reports_dir", "advisor_inbox_dir")
    @classmethod
    def _anchor(cls, v: Path) -> Path:
        return v if v.is_absolute() else PROJECT_ROOT / v


@lru_cache
def get_settings() -> AdvisorSettings:
    return AdvisorSettings()
