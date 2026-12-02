"""Tests for the Gemini embedding provider (T-028). Fake client: no API calls."""

from __future__ import annotations

from typing import Any, cast

import httpx
import httpx2
import pytest
from google import genai
from google.genai import errors, types
from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from app.core.config import Settings
from app.providers.gemini_embeddings import (
    EmbeddingBusy,
    EmbeddingError,
    EmbeddingTimeout,
    GeminiEmbedder,
    document_input,
    query_input,
)
from app.providers.gemini_retry import retry_delay

DIM = 4


class OfflineSettings(Settings):
    """Settings that never read the real .env file."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")


class FakeModels:
    def __init__(self, failures: list[Exception] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.configs: list[Any] = []
        self.failures = list(failures or [])
        self.dim = DIM
        self.drop_one = False

    def embed_content(
        self, *, model: str, contents: list[types.Content], config: Any
    ) -> types.EmbedContentResponse:
        assert model == "sample-embedding-model"
        assert config.output_dimensionality == DIM
        self.configs.append(config)
        if self.failures:
            raise self.failures.pop(0)
        texts = []
        for content in contents:
            assert content.parts is not None and len(content.parts) == 1
            texts.append(content.parts[0].text or "")
        self.calls.append(texts)
        if self.drop_one:
            texts = texts[1:]
        return types.EmbedContentResponse(
            embeddings=[
                types.ContentEmbedding(values=[float(len(t))] * self.dim) for t in texts
            ]
        )


class FakeClient:
    def __init__(self, models: FakeModels) -> None:
        self.models = models


class FakeClock:
    """Time that only moves when the embedder sleeps."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.waits: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


def make(
    models: FakeModels, batch_size: int = 2, texts_per_minute: int = 1000
) -> tuple[GeminiEmbedder, list[float]]:
    clock = FakeClock()
    embedder = GeminiEmbedder(
        cast(genai.Client, FakeClient(models)),
        model="sample-embedding-model",
        dim=DIM,
        batch_size=batch_size,
        texts_per_minute=texts_per_minute,
        sleep=clock.sleep,
        clock=lambda: clock.now,
    )
    return embedder, clock.waits


def api_error(code: int, retry_after: str | None = None) -> errors.APIError:
    body: dict[str, Any] = {"error": {"code": code, "message": "fake"}}
    if retry_after is not None:
        body["error"]["details"] = [
            {"@type": "type.googleapis.com/google.rpc.Help"},
            {
                "@type": "type.googleapis.com/google.rpc.RetryInfo",
                "retryDelay": retry_after,
            },
        ]
    return errors.APIError(code, body)


ITEMS = [("Guide A", "one"), ("Guide B", "two"), ("", "three")]


# --- Input format (DESIGN §3) ---------------------------------------------------


def test_input_formats() -> None:
    assert document_input("Guide", "Guide › Setup\n\nText") == (
        "title: Guide | text: Guide › Setup\n\nText"
    )
    assert document_input("  ", "x") == "title: none | text: x"
    assert (
        query_input("How do I reset?") == "task: search result | query: How do I reset?"
    )


# --- Batching -------------------------------------------------------------------


def test_documents_are_sent_in_batches_one_content_per_text() -> None:
    models = FakeModels()
    embedder, _ = make(models, batch_size=2)
    vectors = embedder.embed_documents(ITEMS)
    assert models.calls == [
        ["title: Guide A | text: one", "title: Guide B | text: two"],
        ["title: none | text: three"],
    ]
    assert len(vectors) == 3
    assert all(len(v) == DIM for v in vectors)
    # Order is kept: the fake's values are the input lengths.
    assert vectors[2][0] == len("title: none | text: three")


def test_query_uses_the_search_format() -> None:
    models = FakeModels()
    embedder, _ = make(models)
    assert len(embedder.embed_query("Where is the library?")) == DIM
    assert models.calls == [["task: search result | query: Where is the library?"]]


def test_no_documents_means_no_requests() -> None:
    models = FakeModels()
    embedder, _ = make(models)
    assert embedder.embed_documents([]) == []
    assert models.calls == []


# --- Retries --------------------------------------------------------------------


@pytest.mark.parametrize(
    "failure",
    [
        api_error(429),
        api_error(503),
        # google-genai raises httpx2 errors by default, httpx ones as a fallback.
        httpx2.ConnectError("down"),
        httpx2.RemoteProtocolError("dropped"),
        httpx.ConnectError("down"),
    ],
)
def test_busy_or_connection_errors_are_retried(failure: Exception) -> None:
    models = FakeModels(failures=[failure, failure])
    embedder, waits = make(models)
    assert len(embedder.embed_documents(ITEMS[:1])) == 1
    assert waits == [2.0, 4.0]


def test_gives_up_after_the_retries() -> None:
    models = FakeModels(failures=[api_error(429)] * 4)
    embedder, waits = make(models)
    with pytest.raises(EmbeddingError, match="HTTP 429"):
        embedder.embed_documents(ITEMS[:1])
    assert waits == [2.0, 4.0, 8.0]


def test_client_errors_are_not_retried() -> None:
    models = FakeModels(failures=[api_error(400)])
    embedder, waits = make(models)
    with pytest.raises(EmbeddingError, match="HTTP 400"):
        embedder.embed_documents(ITEMS[:1])
    assert waits == []


def test_error_message_never_contains_the_text() -> None:
    models = FakeModels(failures=[api_error(400)])
    embedder, _ = make(models)
    with pytest.raises(EmbeddingError) as raised:
        embedder.embed_documents([("Guide", "private-looking text")])
    assert "private-looking" not in str(raised.value)
    assert raised.value.__cause__ is None


def test_429_waits_as_long_as_google_asks() -> None:
    models = FakeModels(failures=[api_error(429, retry_after="13s")])
    embedder, waits = make(models)
    assert len(embedder.embed_documents(ITEMS[:1])) == 1
    assert waits == [14.0]  # Google's 13 s plus a second, instead of 2 s


def test_retry_delay_is_capped_and_bad_values_ignored() -> None:
    models = FakeModels(
        failures=[api_error(429, retry_after="900s"), api_error(429, retry_after="x")]
    )
    embedder, waits = make(models)
    embedder.embed_documents(ITEMS[:1])
    assert waits == [120.0, 4.0]


def test_retry_delay_reads_only_retry_info() -> None:
    assert retry_delay(api_error(429, retry_after="13.5s")) == 13.5
    assert retry_delay(api_error(429)) is None


# --- Free-tier pacing (D-022) ---------------------------------------------------


def test_pacing_waits_when_the_minute_budget_is_used() -> None:
    models = FakeModels()
    embedder, waits = make(models, batch_size=2, texts_per_minute=4)
    embedder.embed_documents(ITEMS * 2)  # 6 texts: batches of 2, 2, 2
    assert [len(call) for call in models.calls] == [2, 2, 2]
    assert waits == [60.0]  # the third batch waits for the first to leave the window


def test_pacing_does_not_wait_under_the_budget() -> None:
    models = FakeModels()
    embedder, waits = make(models, batch_size=2, texts_per_minute=6)
    embedder.embed_documents(ITEMS * 2)
    assert waits == []


def test_texts_per_minute_must_fit_a_batch() -> None:
    with pytest.raises(ValueError, match="texts_per_minute"):
        make(FakeModels(), batch_size=20, texts_per_minute=10)


# --- Response checks ------------------------------------------------------------


def test_wrong_dimension_is_refused() -> None:
    models = FakeModels()
    models.dim = DIM + 1
    embedder, _ = make(models)
    with pytest.raises(EmbeddingError, match="dimensions"):
        embedder.embed_documents(ITEMS[:1])


def test_missing_embedding_is_refused() -> None:
    models = FakeModels()
    models.drop_one = True
    embedder, _ = make(models)
    with pytest.raises(EmbeddingError, match="expected 2 embeddings, got 1"):
        embedder.embed_documents(ITEMS[:2])


# --- Settings -------------------------------------------------------------------


def test_settings_hide_the_key() -> None:
    settings = OfflineSettings(gemini_api_key=SecretStr("fake-key-123"))
    assert "fake-key-123" not in repr(settings)
    assert settings.gemini_embedding_model == "gemini-embedding-2"
    assert settings.gemini_embedding_dim == 768
    assert settings.gemini_embedding_texts_per_minute == 90


def test_missing_key_is_a_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(EmbeddingError, match="GEMINI_API_KEY is not set"):
        GeminiEmbedder.from_settings(OfflineSettings())


# --- Time budget for chat questions (D-024) ------------------------------------


def test_query_without_budget_sets_no_timeout() -> None:
    models = FakeModels()
    embedder, _ = make(models)
    embedder.embed_query("question")
    assert models.configs[0].http_options is None


def test_query_with_budget_gets_the_time_left_as_timeout() -> None:
    models = FakeModels()
    embedder, _ = make(models)
    embedder.embed_query("question", budget=30)
    assert models.configs[0].http_options.timeout == 30_000


def test_pacing_longer_than_budget_is_busy_without_waiting() -> None:
    models = FakeModels()
    embedder, waits = make(models, batch_size=2, texts_per_minute=2)
    embedder.embed_documents(ITEMS[:2])  # uses the whole minute
    with pytest.raises(EmbeddingBusy) as caught:
        embedder.embed_query("question", budget=30)
    assert caught.value.retry_after == 60
    assert waits == []
    assert len(models.calls) == 1


def test_pacing_within_budget_waits() -> None:
    models = FakeModels()
    embedder, waits = make(models, batch_size=2, texts_per_minute=2)
    embedder.embed_documents(ITEMS[:2])
    embedder.embed_query("question", budget=61)
    assert waits == [60.0]


def test_long_429_wait_with_budget_is_busy() -> None:
    models = FakeModels([api_error(429, retry_after="41s")])
    embedder, waits = make(models)
    with pytest.raises(EmbeddingBusy) as caught:
        embedder.embed_query("question", budget=30)
    assert caught.value.retry_after == 42
    assert waits == []


def test_short_429_wait_with_budget_is_retried() -> None:
    models = FakeModels([api_error(429, retry_after="3s")])
    embedder, waits = make(models)
    embedder.embed_query("question", budget=30)
    assert waits == [4.0]
    assert models.configs[1].http_options.timeout == 26_000


@pytest.mark.parametrize(
    "error", [httpx2.ReadTimeout("slow"), httpx.ReadTimeout("slow")]
)
def test_timeout_with_budget_is_not_retried(error: Exception) -> None:
    models = FakeModels([error])
    embedder, _ = make(models)
    with pytest.raises(EmbeddingTimeout):
        embedder.embed_query("question", budget=30)
    assert models.calls == []


def test_server_error_without_time_left_fails() -> None:
    models = FakeModels([api_error(503)])
    embedder, waits = make(models)
    with pytest.raises(EmbeddingError, match="HTTP 503"):
        embedder.embed_query("question", budget=1.5)  # the 2 s backoff won't fit
    assert waits == []


def test_ingestion_still_waits_without_budget() -> None:
    models = FakeModels([httpx2.ReadTimeout("slow"), api_error(429, retry_after="41s")])
    embedder, waits = make(models)
    embedder.embed_documents(ITEMS[:1])
    assert waits == [2.0, 42.0]
