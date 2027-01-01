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
5. The context has one item per found document (D-039): a short document is sent
   whole, so steps the search missed still reach Gemini; a long one sends only
   its found chunks.
6. Otherwise the prompt is built (``prompt.py``), Gemini answers with the time
   left, and the citations are checked (``citations.py``).

Gemini errors are translated into the service errors in ``chat.py``, so the API
layer never sees provider types. Vector store errors are left alone: they are our
own fault and become ``500 internal_error``.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping, Sequence
from typing import Protocol

from app.core.config import Settings
from app.providers.chroma_store import SearchHit, StoredChunk, VectorStoreError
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
from app.services.source_wording import source_wording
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


class DocumentChunks(Protocol):
    def document_chunks(
        self, doc_ids: Sequence[str], *, access_level: str
    ) -> list[StoredChunk]: ...


class AnswerGenerator(Protocol):
    def generate(
        self, system_instruction: str, user_content: str, budget: float | None = None
    ) -> Generation: ...


def retrieval_query(question: str, history: Sequence[Turn]) -> str:
    """The current question, then the last 2 user questions (DESIGN §4)."""
    earlier = [t.content.strip() for t in history if t.role == "user"]
    recent = earlier[-FOLLOW_UP_QUESTIONS:] if FOLLOW_UP_QUESTIONS else []
    return "\n".join([question.strip(), *reversed(recent)])


def retrieval_queries(question: str, history: Sequence[Turn]) -> list[str]:
    """Texts to search for (DESIGN §4, T-070): the question on its own, plus the
    follow-up combination when there are earlier user questions. The question
    alone keeps a topic switch from being pulled back to the earlier topic; the
    combination finds what a reference such as "it" points to. A question that
    matches a wording rule is also searched in the sources' words (T-083), before
    the combination so that it gets its share of the top-k."""
    alone = question.strip()
    wording = source_wording(alone)
    combined = retrieval_query(question, history)
    queries = [alone, wording, combined] if wording else [alone, combined]
    return list(dict.fromkeys(queries))


def merge_hits(hit_lists: Sequence[Sequence[SearchHit]], top_k: int) -> list[SearchHit]:
    """One list of at most ``top_k`` hits, taking turns between the lists (T-070).

    Rank 1 of each list, then rank 2 of each, and so on, so a strong earlier
    topic in the combined search can't crowd out the question's own topic. A
    chunk found by both searches appears once, at its first position, with its
    higher score.
    """
    merged: dict[str, SearchHit] = {}
    for rank in range(max((len(hits) for hits in hit_lists), default=0)):
        for hits in hit_lists:
            if rank >= len(hits):
                continue
            hit = hits[rank]
            seen = merged.get(hit.chunk.chunk_id)
            if seen is None:
                if len(merged) < top_k:
                    merged[hit.chunk.chunk_id] = hit
            elif hit.similarity > seen.similarity:
                merged[hit.chunk.chunk_id] = hit
    return list(merged.values())


def _size(chunks: Sequence[StoredChunk]) -> int:
    return sum(len(chunk.text) for chunk in chunks)


def build_context(
    hits: Sequence[SearchHit],
    documents: Mapping[str, Sequence[StoredChunk]],
    *,
    doc_max_chars: int,
    context_max_chars: int,
) -> list[ContextChunk]:
    """One context item per document, in the order of its first hit (D-039).

    A document whose stored chunks total at most ``doc_max_chars`` is sent whole,
    in chunk order; otherwise (or if its stored chunks don't include every found
    chunk) only its found chunks are sent, in chunk order. Documents are added
    while the total stays within ``context_max_chars``; a whole document that
    doesn't fit falls back to its found chunks. The first document is always kept.
    """
    found: dict[str, list[StoredChunk]] = {}
    for hit in hits:
        found.setdefault(hit.chunk.doc_id, []).append(hit.chunk)
    items: list[ContextChunk] = []
    total = 0
    for doc_id, chunks in found.items():
        parts = sorted(chunks, key=lambda chunk: chunk.chunk_index)
        whole = sorted(documents.get(doc_id, ()), key=lambda chunk: chunk.chunk_index)
        choices = [parts]
        stored_ids = {chunk.chunk_id for chunk in whole}
        if _size(whole) <= doc_max_chars and all(
            chunk.chunk_id in stored_ids for chunk in parts
        ):
            choices.insert(0, whole)
        for choice in choices:
            if items and total + _size(choice) > context_max_chars:
                continue
            items.append(
                ContextChunk(
                    doc_id=doc_id,
                    title=choice[0].title,
                    source_url=choice[0].source_url or None,
                    text="\n\n".join(chunk.text.strip() for chunk in choice),
                )
            )
            total += _size(choice)
            break
    return items


class RagService:
    def __init__(
        self,
        *,
        embedder: QueryEmbedder,
        store: ChunkSearch,
        generator: AnswerGenerator,
        top_k: int,
        min_relevance: float,
        documents: DocumentChunks | None = None,
        doc_max_chars: int = 0,
        context_max_chars: int = 24000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not 0.0 <= min_relevance <= 1.0:
            raise ValueError("min_relevance must be between 0 and 1")
        self._embedder = embedder
        self._store = store
        self._generator = generator
        self.top_k = top_k
        self.min_relevance = min_relevance
        self._documents = documents
        self.doc_max_chars = doc_max_chars
        self.context_max_chars = context_max_chars
        self._clock = clock

    def answer(self, question: str, history: Sequence[Turn]) -> ChatAnswer:
        deadline = self._clock() + ANSWER_TIME_LIMIT

        hit_lists: list[list[SearchHit]] = []
        for query in retrieval_queries(question, history):
            try:
                vector = self._embedder.embed_query(
                    query, budget=deadline - self._clock()
                )
            except EmbeddingBusy as error:
                raise AnswerBusy("embedding quota", error.retry_after) from None
            except EmbeddingTimeout:
                raise AnswerTimeout("embedding timed out") from None
            except EmbeddingError:
                raise AnswerFailed("embedding failed") from None
            hit_lists.append(
                self._store.search(vector, top_k=self.top_k, access_level=ACCESS_LEVEL)
            )
        hits = merge_hits(hit_lists, self.top_k)
        used = [
            hit
            for hit in hits
            if hit.similarity >= self.min_relevance
            and hit.chunk.access_level == ACCESS_LEVEL  # second check, never trust
        ]
        chunks = build_context(
            used,
            self._whole_documents(used),
            doc_max_chars=self.doc_max_chars,
            context_max_chars=self.context_max_chars,
        )
        trace = AnswerTrace(
            chunks_retrieved=len(hits),
            chunks_used=len(used),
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

    def _whole_documents(
        self, hits: Sequence[SearchHit]
    ) -> dict[str, list[StoredChunk]]:
        """Every stored public chunk of the found documents (none if turned off)."""
        if self._documents is None or self.doc_max_chars == 0 or not hits:
            return {}
        doc_ids = list(dict.fromkeys(hit.chunk.doc_id for hit in hits))
        documents: dict[str, list[StoredChunk]] = {}
        for chunk in self._documents.document_chunks(
            doc_ids, access_level=ACCESS_LEVEL
        ):
            if chunk.access_level == ACCESS_LEVEL:  # second check, never trust
                documents.setdefault(chunk.doc_id, []).append(chunk)
        return documents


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
        documents=store,
        doc_max_chars=settings.rag_doc_max_chars,
        context_max_chars=settings.rag_context_max_chars,
    )
