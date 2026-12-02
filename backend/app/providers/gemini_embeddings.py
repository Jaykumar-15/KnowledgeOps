"""Gemini embedding provider (T-028, DESIGN §3, D-005, D-019).

The only module that calls the Gemini embedding API. ``gemini-embedding-2`` has no
``task_type`` field, so the task is written into the input text (DESIGN §3).

Batching: each text is sent as its **own** ``Content`` item. A plain list of strings
would be packed into one ``Content`` and come back as a single combined embedding
(checked in the SDK source, google-genai 3.6.1). The API returns embeddings in the
order they were sent.

Free-tier pacing (RULES R12, D-022): Google counts **every text** in a batch as one
request against the per-minute limit (100 for ``gemini-embedding-2`` on the free
tier, measured 2026-11-25). The embedder keeps a one-minute window of texts sent and
waits before a batch that would go over ``texts_per_minute``. On HTTP 429 it waits
as long as Google's ``RetryInfo`` asks, if that is longer than its own backoff.

Time budget (D-024): ``embed_query`` can be given a ``budget`` in seconds, so a
chat question never waits longer than the API allows. With a budget, the embedder
never sleeps past it: if pacing or a 429 needs a longer wait it raises
``EmbeddingBusy`` at once, and each request gets only the time left
(``EmbeddingTimeout`` when it runs out). Without a budget (ingestion), it waits as
long as needed, as before.

Errors never contain the input text (RULES R5), only the HTTP status.
"""

from __future__ import annotations

import logging
import math
import time
from collections import deque
from collections.abc import Callable, Sequence

from google import genai
from google.genai import errors, types

from app.core.config import Settings
from app.providers.gemini_retry import (
    RETRY_STATUS_CODES,
    TIMEOUT_ERRORS,
    TRANSPORT_ERRORS,
    retry_delay,
)

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
BACKOFF_SECONDS = 2.0  # waits 2, 4, 8 seconds
WINDOW_SECONDS = 60.0
MAX_RETRY_DELAY = 120.0  # never wait longer than this for one retry


class EmbeddingError(Exception):
    """Embedding failed. The message never contains the input text."""


class EmbeddingBusy(EmbeddingError):
    """The free-tier quota needs a longer wait than the time budget allows."""

    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class EmbeddingTimeout(EmbeddingError):
    """The time budget ran out before the embedding came back."""


def document_input(title: str, text: str) -> str:
    """Input format for a document chunk (DESIGN §3)."""
    return f"title: {title.strip() or 'none'} | text: {text}"


def query_input(query: str) -> str:
    """Input format for a retrieval question (DESIGN §3)."""
    return f"task: search result | query: {query}"


class GeminiEmbedder:
    def __init__(
        self,
        client: genai.Client,
        *,
        model: str,
        dim: int,
        batch_size: int,
        texts_per_minute: int,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        if texts_per_minute < batch_size:
            raise ValueError("texts_per_minute must be at least batch_size")
        self._client = client
        self.model = model
        self.dim = dim
        self.batch_size = batch_size
        self.texts_per_minute = texts_per_minute
        self._sleep = sleep
        self._clock = clock
        self._sent: deque[tuple[float, int]] = deque()  # (time, texts) per request

    @classmethod
    def from_settings(cls, settings: Settings) -> GeminiEmbedder:
        key = settings.gemini_api_key.get_secret_value()
        if not key:
            raise EmbeddingError("GEMINI_API_KEY is not set (see DEVELOPMENT §2)")
        # The key is passed explicitly so a stray GOOGLE_API_KEY can't override it
        # (D-003).
        return cls(
            genai.Client(api_key=key),
            model=settings.gemini_embedding_model,
            dim=settings.gemini_embedding_dim,
            batch_size=settings.gemini_embedding_batch_size,
            texts_per_minute=settings.gemini_embedding_texts_per_minute,
        )

    def embed_documents(self, items: Sequence[tuple[str, str]]) -> list[list[float]]:
        """Embed ``(title, text)`` pairs, in batches. One vector per pair, in order."""
        texts = [document_input(title, text) for title, text in items]
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            vectors.extend(self._embed_batch(texts[start : start + self.batch_size]))
        return vectors

    def embed_query(self, query: str, budget: float | None = None) -> list[float]:
        """Embed a question. With ``budget`` (seconds), never waits past it."""
        deadline = None if budget is None else self._clock() + budget
        return self._embed_batch([query_input(query)], deadline)[0]

    # --- Internals --------------------------------------------------------------

    def _wait_for_quota(self, count: int, deadline: float | None = None) -> None:
        """Wait until ``count`` more texts fit in the last minute's budget.

        With a ``deadline``, raise ``EmbeddingBusy`` instead of waiting past it.
        """
        while True:
            now = self._clock()
            while self._sent and now - self._sent[0][0] >= WINDOW_SECONDS:
                self._sent.popleft()
            used = sum(texts for _, texts in self._sent)
            if used + count <= self.texts_per_minute:
                self._sent.append((now, count))
                return
            wait = self._sent[0][0] + WINDOW_SECONDS - now
            if deadline is not None and now + wait > deadline:
                raise EmbeddingBusy(
                    "free-tier embedding quota: wait longer than the time budget",
                    retry_after=math.ceil(wait),
                )
            logger.info("free-tier pacing: waiting %.0f s", wait)
            self._sleep(wait)

    def _embed_batch(
        self, texts: list[str], deadline: float | None = None
    ) -> list[list[float]]:
        contents = [types.Content(parts=[types.Part(text=text)]) for text in texts]
        for attempt in range(MAX_RETRIES + 1):
            self._wait_for_quota(len(texts), deadline)
            config = types.EmbedContentConfig(output_dimensionality=self.dim)
            if deadline is not None:
                remaining = deadline - self._clock()
                if remaining <= 0:
                    raise EmbeddingTimeout("embedding request: time budget used up")
                # This request gets only the time that is left (milliseconds).
                config.http_options = types.HttpOptions(
                    timeout=max(1, int(remaining * 1000))
                )
            try:
                response = self._client.models.embed_content(
                    model=self.model, contents=contents, config=config
                )
                return self._check(response, expected=len(texts))
            except errors.APIError as error:
                problem = f"HTTP {error.code}"
                retry = error.code in RETRY_STATUS_CODES
                asked = retry_delay(error)
            except TIMEOUT_ERRORS as error:
                if deadline is not None:
                    raise EmbeddingTimeout("embedding request: timed out") from None
                problem = f"connection error ({type(error).__name__})"
                retry = True
                asked = None
            except TRANSPORT_ERRORS as error:
                problem = f"connection error ({type(error).__name__})"
                retry = True
                asked = None
            if not retry or attempt == MAX_RETRIES:
                raise EmbeddingError(f"Gemini embedding request failed: {problem}")
            wait = BACKOFF_SECONDS * 2**attempt
            if asked is not None:
                wait = min(max(wait, asked + 1.0), MAX_RETRY_DELAY)
            if deadline is not None and self._clock() + wait > deadline:
                if problem == "HTTP 429":
                    raise EmbeddingBusy(
                        "embedding quota used up (HTTP 429)",
                        retry_after=math.ceil(wait),
                    )
                raise EmbeddingError(f"Gemini embedding request failed: {problem}")
            logger.warning("embedding request: %s; retrying in %.0f s", problem, wait)
            self._sleep(wait)
        raise AssertionError("unreachable")  # pragma: no cover

    def _check(
        self, response: types.EmbedContentResponse, expected: int
    ) -> list[list[float]]:
        embeddings = response.embeddings or []
        if len(embeddings) != expected:
            raise EmbeddingError(
                f"expected {expected} embeddings, got {len(embeddings)}"
            )
        vectors: list[list[float]] = []
        for embedding in embeddings:
            values = embedding.values or []
            if len(values) != self.dim:
                raise EmbeddingError(
                    f"expected {self.dim} dimensions, got {len(values)}"
                )
            vectors.append(list(values))
        return vectors
