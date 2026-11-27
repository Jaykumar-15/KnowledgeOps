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


# --- Errors the API maps to HTTP statuses (API_SPEC §4) ------------------------
# Messages never contain question, history, prompt, or answer text (RULES R5).


class AnswerError(Exception):
    """Answering failed for a reason outside our code (Gemini)."""


class AnswerBusy(AnswerError):
    """The free-tier quota needs a longer wait (→ 503 service_busy)."""

    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class AnswerTimeout(AnswerError):
    """The 30-second limit ran out (→ 504 upstream_timeout)."""


class AnswerFailed(AnswerError):
    """Gemini returned an error or an unusable answer (→ 502 upstream_error)."""
