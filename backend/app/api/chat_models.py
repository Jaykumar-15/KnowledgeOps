"""Request and response models for ``POST /api/chat`` (API_SPEC §3).

They must match API_SPEC.md and the frontend types in API_SPEC §6. Unknown fields
are rejected and nothing is converted (``strict``): a number is not a string.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HistoryTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    question: str
    history: list[HistoryTurn] = Field(default_factory=list)


class Source(BaseModel):
    title: str
    url: str | None


class ChatResponse(BaseModel):
    status: Literal["answered", "not_found"]
    answer: str
    sources: list[Source]
    support_url: str | None
    request_id: str
