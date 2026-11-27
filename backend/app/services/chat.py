"""What the chat route needs from the answering service (ARCHITECTURE §5).

The route depends on this interface, not on Gemini or ChromaDB. The RAG service
(T-038) implements it; tests use a fake.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, Protocol

from pydantic import BaseModel

Role = Literal["user", "assistant"]


class Turn(BaseModel):
    """One earlier message from the client's history. Untrusted input."""

    role: Role
    content: str


class SourceRef(BaseModel):
    title: str
    url: str | None


class ChatAnswer(BaseModel):
    status: Literal["answered", "not_found"]
    answer: str
    sources: list[SourceRef]


class ChatService(Protocol):
    def answer(self, question: str, history: Sequence[Turn]) -> ChatAnswer:
        """``question`` is trimmed and within the limits; ``history`` is checked."""
        ...
