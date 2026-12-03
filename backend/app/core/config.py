"""Typed settings (RULES §5, ARCHITECTURE §8).

All settings come from environment variables, or from the git-ignored ``.env`` file
at the repository root. Settings are added as the features that use them are built.
The API key is a ``SecretStr``: printing the settings shows ``**********``.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
# One allowed browser origin: scheme and host, optionally a port; no path, no "*".
_ORIGIN = re.compile(r"https?://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::\d{1,5})?")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env also holds settings for later milestones
        # An empty value (RAG_MIN_RELEVANCE=, SUPPORT_URL=) means "not set": the
        # default is used instead of failing to parse "".
        env_ignore_empty=True,
    )

    gemini_api_key: SecretStr = SecretStr("")
    gemini_embedding_model: str = "gemini-embedding-2"
    gemini_embedding_dim: int = Field(default=768, ge=128, le=3072)
    # Texts per batch request. The API reference publishes no maximum (D-019).
    gemini_embedding_batch_size: int = Field(default=20, ge=1, le=100)
    # Free-tier pacing: Google counts each text as one request; the limit is 100 per
    # minute for gemini-embedding-2 (measured 2026-11-25, D-022).
    gemini_embedding_texts_per_minute: int = Field(default=90, ge=1)

    # Chat generation (DESIGN §5.3, D-029, D-024). Thinking tokens count toward
    # rag_max_output_tokens; we use "low" (the model's own default is "minimal").
    # Free tier: Google allows 15 a minute and 500 a day; our budget is 9 and 400
    # (D-029).
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_chat_thinking_level: Literal["low", "medium", "high"] = "low"
    rag_max_output_tokens: int = Field(default=2048, ge=256, le=65536)

    # Vector store (D-002). A relative path is taken from the repository root, so
    # the default is the git-ignored chroma_db/ there, whichever folder you run from.
    chroma_persist_dir: Path = Path("chroma_db")
    chroma_collection: str = "university_docs"

    # Retrieval (DESIGN §4). The threshold has no default: the server refuses to
    # start until it is set (measured value 0.65, D-025).
    rag_top_k: int = Field(default=5, ge=1, le=20)
    rag_min_relevance: float | None = Field(default=None, ge=0.0, le=1.0)
    # Whole documents in the context (DESIGN §4, D-039): a found document up to
    # this many characters is sent whole (0 = only the found chunks), and the
    # context stops growing at the second limit.
    rag_doc_max_chars: int = Field(default=8000, ge=0)
    rag_context_max_chars: int = Field(default=24000, ge=1000)

    # Chat request limits (DESIGN §7, API_SPEC §3.1).
    chat_max_question_chars: int = Field(default=1000, ge=1)
    chat_max_history_turns: int = Field(default=6, ge=0)
    chat_max_history_chars: int = Field(default=6000, ge=0)
    # Requests per client per minute on POST /api/chat (API_SPEC §5; D-029: chat
    # budget 9 a minute).
    chat_rate_limit_per_minute: int = Field(default=9, ge=1)
    # Shared by all clients, so the server stays within the Gemini free-tier chat
    # budget of 9 a minute and 400 a day (D-029, T-075, D-046).
    chat_shared_limit_per_minute: int = Field(default=9, ge=1)
    chat_shared_limit_per_day: int = Field(default=400, ge=1)
    # Proxies in front of the server that append to X-Forwarded-For (T-074,
    # API_SPEC §5). 0: count the direct connection (local). 1: Koyeb, whose edge
    # appends the client's address as the last entry (D-045).
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    # Web (API_SPEC §1). A comma-separated list, as in .env.example; kept as a plain
    # string because pydantic-settings would expect JSON for a list setting.
    cors_allowed_origins: str = "http://localhost:5173"
    # Official support link for "not found" answers; empty until the university
    # provides one (PRD Open Question 8).
    support_url: str | None = None

    @field_validator("cors_allowed_origins")
    @classmethod
    def _check_origins(cls, value: str) -> str:
        for origin in (o.strip() for o in value.split(",")):
            if origin and not _ORIGIN.fullmatch(origin):
                raise ValueError(
                    "each origin must look like https://host or http://host:port, "
                    "without a path or '*'"
                )
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def chroma_path(self) -> Path:
        if self.chroma_persist_dir.is_absolute():
            return self.chroma_persist_dir
        return REPO_ROOT / self.chroma_persist_dir


@lru_cache
def get_settings() -> Settings:
    return Settings()
