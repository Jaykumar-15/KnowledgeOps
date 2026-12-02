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


class RetrievedChunk(BaseModel):
    """One search hit, before the relevance threshold: document ID and score only."""

    doc_id: str
    similarity: float


class AnswerTrace(BaseModel):
    """Metadata about how an answer was made, for logging only (ARCHITECTURE §7.5).

    Never holds text: only counts, document IDs, and token numbers.
    """

    chunks_retrieved: int = 0  # returned by the search
    chunks_used: int = 0  # sent to Gemini (passed the threshold)
    doc_ids: list[str] = []  # documents of the chunks sent, in order
    # Every search hit in rank order, before the threshold (T-057: retrieval hit
    # rate in the evaluation). Not written to the log line (`_trace_fields`).
    retrieved: list[RetrievedChunk] = []
    prompt_tokens: int | None = None
    output_tokens: int | None = None
    thinking_tokens: int | None = None


class ChatAnswer(BaseModel):
    status: Literal["answered", "not_found"]
    answer: str
    sources: list[SourceRef]
    trace: AnswerTrace | None = None  # never sent to the client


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
