"""RAG configuration: engine choices from ``defaults/rag.toml``, connection settings from the
environment.

``QDRANT_URL`` (default ``http://127.0.0.1:6333``) and ``QDRANT_API_KEY`` (optional) come from the
environment or ``stock-market/.env``. The key is a SecretStr and is never logged."""

from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
DEFAULTS = Path(__file__).resolve().parent / "defaults" / "rag.toml"
MODELS_DIR = Path(__file__).resolve().parents[3] / "data" / "models"
SearchMode = Literal["hybrid", "sparse", "dense"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class IndexCfg(_Strict):
    collection_prefix: str = Field(pattern=r"^[a-z][a-z0-9_]{1,30}$")
    index_version: int = Field(ge=1)
    dense_model: str
    dense_dim: int = Field(ge=8)
    sparse_model: str
    embed_batch: int = Field(ge=1, le=256)
    embed_threads: int = Field(ge=1, le=16)


class SearchCfg(_Strict):
    mode: SearchMode
    top_k: int = Field(ge=1)
    max_top_k: int = Field(ge=1, le=50)
    prefetch_factor: int = Field(ge=1, le=20)
    per_doc_cap: int = Field(ge=1)
    fact_bonus: float = Field(ge=0, le=1)
    stale_penalty: float = Field(ge=0, le=1)
    snippet_chars: int = Field(ge=100, le=4000)
    timeout_s: int = Field(ge=1, le=60)


class ChunkCfg(_Strict):
    max_chars: int = Field(ge=500)
    min_chars: int = Field(ge=0)
    overlap_chars: int = Field(ge=0)


class RagConfig(_Strict):
    index: IndexCfg
    search: SearchCfg
    chunk: ChunkCfg
    freshness_days: dict[str, int]


class RagEnv(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_api_key: SecretStr | None = None


def load_config(path: Path = DEFAULTS) -> RagConfig:
    with path.open("rb") as f:
        return RagConfig.model_validate(tomllib.load(f))


@lru_cache
def get_config() -> RagConfig:
    return load_config()


@lru_cache
def get_env() -> RagEnv:
    return RagEnv()
