"""SmartAPI + infra settings from env / ``stock-market/.env`` (git-ignored). Secrets are SecretStr
and never logged; ``repr`` hides them."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class MdSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    angel_api_key: SecretStr | None = None
    angel_client_code: SecretStr | None = None
    angel_pin: SecretStr | None = None
    angel_totp_secret: SecretStr | None = None
    angel_client_local_ip: str = "127.0.0.1"
    angel_client_public_ip: str = "127.0.0.1"
    angel_mac_address: str = "00:00:00:00:00:00"
    angel_base_url: str = "https://apiconnect.angelone.in"
    angel_ws_url: str = "wss://smartapisocket.angelone.in/smart-stream"
    angel_scrip_master_url: str = (
        "https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json"
    )
    database_url: SecretStr | None = None
    redis_url: SecretStr | None = None
    md_data_dir: Path = Path("data/md")

    def has_angel_credentials(self) -> bool:
        return all(
            v is not None
            for v in (
                self.angel_api_key,
                self.angel_client_code,
                self.angel_pin,
                self.angel_totp_secret,
            )
        )

    def data_dir(self) -> Path:
        d = self.md_data_dir
        return d if d.is_absolute() else PROJECT_ROOT / d


@lru_cache
def get_settings() -> MdSettings:
    return MdSettings()
