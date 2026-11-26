"""Typed settings (RULES §5, ARCHITECTURE §8).

All settings come from environment variables, or from the git-ignored ``.env`` file
at the repository root. Settings are added as the features that use them are built.
The API key is a ``SecretStr``: printing the settings shows ``**********``.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env also holds settings for later milestones
    )

    gemini_api_key: SecretStr = SecretStr("")
    gemini_embedding_model: str = "gemini-embedding-2"
    gemini_embedding_dim: int = Field(default=768, ge=128, le=3072)
    # Texts per batch request. The API reference publishes no maximum (D-019).
    gemini_embedding_batch_size: int = Field(default=20, ge=1, le=100)


@lru_cache
def get_settings() -> Settings:
    return Settings()
