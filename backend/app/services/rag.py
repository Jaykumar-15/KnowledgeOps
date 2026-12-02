"""The RAG service: question → retrieval → grounded answer (T-038).

Implements ``ChatService`` (ARCHITECTURE §4, DESIGN §4–§6):

1. One 30-second deadline covers the whole question (D-024).
2. The retrieval query is the current question, then the last 2 **user** questions
   from history, joined by new lines (DESIGN §4). Assistant turns are never used.
3. The query is embedded with the time left, and the store is searched with
   ``access_level = "public"`` inside the query (D-009). Nothing in the request
   can change the access level.
4. Chunks under ``min_relevance`` are dropped; if none are left the answer is "not
   found" and Gemini is not called.
5. Otherwise the prompt is built (``prompt.py``), Gemini answers with the time
   left, and the citations are checked (``citations.py``).

Gemini errors are translated into the service errors in ``chat.py``, so the API
layer never sees provider types. Vector store errors are left alone: they are our
own fault and become ``500 internal_error``.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Protocol

from app.core.config import Settings
from app.providers.chroma_store import SearchHit, VectorStoreError
from app.providers.gemini_chat import (
    ChatBusy,
    ChatProviderError,
    ChatTimeout,
    GeminiChat,
    Generation,
)
from app.providers.gemini_embeddings import (
    EmbeddingBusy,
    EmbeddingError,
    EmbeddingTimeout,
    GeminiEmbedder,
)
from app.services.chat import (
    AnswerBusy,
    AnswerFailed,
    AnswerTimeout,
    AnswerTrace,
    ChatAnswer,
    RetrievedChunk,
    Turn,
)
from app.services.citations import not_found, process_answer
from app.services.prompt import SYSTEM_INSTRUCTION, ContextChunk, build_prompt
from app.services.stores import open_store

ANSWER_TIME_LIMIT = 30.0  # seconds per question (API_SPEC §4, D-024)
ACCESS_LEVEL = "public"  # MVP: every user may see public chunks only (D-009)
FOLLOW_UP_QUESTIONS = 2  # earlier user questions added to the retrieval query


class SetupError(Exception):
    """The server can't answer questions with this configuration (no secrets in
    the message)."""


class QueryEmbedder(Protocol):
    def embed_query(self, query: str, budget: float | None = None) -> list[float]: ...


class ChunkSearch(Protocol):
    def search(
        self, vector: Sequence[float], *, top_k: int, access_level: str
    ) -> list[SearchHit]: ...


class AnswerGenerator(Protocol):
    def generate(
        self, system_instruction: str, user_content: str, budget: float | None = None
    ) -> Generation: ...


def retrieval_query(question: str, history: Sequence[Turn]) -> str:
    """The current question, then the last 2 user questions (DESIGN §4)."""
    earlier = [t.content.strip() for t in history if t.role == "user"]
    recent = earlier[-FOLLOW_UP_QUESTIONS:] if FOLLOW_UP_QUESTIONS else []
    return "\n".join([question.strip(), *reversed(recent)])


class RagService:
    def __init__(
        self,
        *,
        embedder: QueryEmbedder,
        store: ChunkSearch,
        generator: AnswerGenerator,
        top_k: int,
        min_relevance: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not 0.0 <= min_relevance <= 1.0:
            raise ValueError("min_relevance must be between 0 and 1")
        self._embedder = embedder
        self._store = store
        self._generator = generator
        self.top_k = top_k
        self.min_relevance = min_relevance
        self._clock = clock

    def answer(self, question: str, history: Sequence[Turn]) -> ChatAnswer:
        deadline = self._clock() + ANSWER_TIME_LIMIT

        try:
            vector = self._embedder.embed_query(
                retrieval_query(question, history), budget=deadline - self._clock()
            )
        except EmbeddingBusy as error:
            raise AnswerBusy("embedding quota", error.retry_after) from None
        except EmbeddingTimeout:
            raise AnswerTimeout("embedding timed out") from None
        except EmbeddingError:
            raise AnswerFailed("embedding failed") from None

        hits = self._store.search(vector, top_k=self.top_k, access_level=ACCESS_LEVEL)
        chunks = [
            ContextChunk(
                doc_id=hit.chunk.doc_id,
                title=hit.chunk.title,
                source_url=hit.chunk.source_url or None,
                text=hit.chunk.text,
            )
            for hit in hits
            if hit.similarity >= self.min_relevance
            and hit.chunk.access_level == ACCESS_LEVEL  # second check, never trust
        ]
        trace = AnswerTrace(
            chunks_retrieved=len(hits),
            chunks_used=len(chunks),
            doc_ids=list(dict.fromkeys(chunk.doc_id for chunk in chunks)),
            retrieved=[
                RetrievedChunk(doc_id=hit.chunk.doc_id, similarity=hit.similarity)
                for hit in hits
            ],
        )
        if not chunks:
            return not_found().model_copy(update={"trace": trace})  # no Gemini call

        prompt = build_prompt(question, history, chunks)
        try:
            generation = self._generator.generate(
                SYSTEM_INSTRUCTION, prompt, budget=deadline - self._clock()
            )
        except ChatBusy as error:
            raise AnswerBusy("chat quota", error.retry_after) from None
        except ChatTimeout:
            raise AnswerTimeout("generation timed out") from None
        except ChatProviderError:
            raise AnswerFailed("generation failed") from None

        trace.prompt_tokens = generation.prompt_tokens
        trace.output_tokens = generation.output_tokens
        trace.thinking_tokens = generation.thinking_tokens
        return process_answer(generation.text, chunks).model_copy(
            update={"trace": trace}
        )


def build_rag_service(settings: Settings) -> RagService:
    """The real service for the API server. Refuses an incomplete setup (T-040)."""
    if settings.rag_min_relevance is None:
        raise SetupError(
            "RAG_MIN_RELEVANCE is not set; add RAG_MIN_RELEVANCE=0.65 to .env "
            "(DESIGN §4, D-025)"
        )
    if not settings.gemini_api_key.get_secret_value():
        raise SetupError("GEMINI_API_KEY is not set (see DEVELOPMENT §2)")
    try:
        store = open_store(settings)
        stored = store.count()
    except VectorStoreError as error:
        # Includes a collection built with other settings (DESIGN §3).
        raise SetupError(f"{error}; see DEVELOPMENT §6") from None
    if stored == 0:
        raise SetupError(
            f"collection {settings.chroma_collection!r} is empty; run "
            "`uv run python -m app.ingest` first (DEVELOPMENT §6)"
        )
    return RagService(
        embedder=GeminiEmbedder.from_settings(settings),
        store=store,
        generator=GeminiChat.from_settings(settings),
        top_k=settings.rag_top_k,
        min_relevance=settings.rag_min_relevance,
    )
