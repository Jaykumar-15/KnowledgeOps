"""Logging and privacy tests (T-042, TEST_PLAN §3.3, attack A10).

A marker word is placed in the question, the history, a retrieved chunk, the
model's answer, and Gemini's error messages. Requests of every outcome run through
the real route, the real RAG service, and the real Gemini chat provider (with a fake
Gemini client). All loggers are captured at DEBUG: the marker must never appear.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Sequence
from typing import Any, cast

import httpx
import httpx2
import pytest
from fastapi.testclient import TestClient
from google import genai
from google.genai import errors, types
from pydantic_settings import SettingsConfigDict

from app.api.app import create_app
from app.api.rate_limit import RateLimiter
from app.core.config import Settings
from app.core.logging import CrashReportFilter, configure_logging, error_type
from app.providers.chroma_store import SearchHit, StoredChunk
from app.providers.gemini_chat import GeminiChat
from app.services.rag import RagService

CANARY = "CANARY-7Q3"


class OfflineSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def hit(similarity: float) -> SearchHit:
    return SearchHit(
        chunk=StoredChunk(
            chunk_id="kb-1-0",
            doc_id="kb-1",
            chunk_index=0,
            title="Guide",
            heading="Guide",
            source_url="https://example.invalid/guide",
            category="sample",
            access_level="public",
            content_hash="h",
            chunking_version=1,
            ingested_at="2026-11-30T00:00:00+00:00",
            text=f"Guide\n\nSteps that mention {CANARY}.",
        ),
        similarity=similarity,
    )


class FakeEmbedder:
    def embed_query(self, query: str, budget: float | None = None) -> list[float]:
        return [1.0]


class FakeStore:
    def __init__(self, similarity: float = 0.9, error: Exception | None = None):
        self.similarity = similarity
        self.error = error

    def search(
        self, vector: Sequence[float], *, top_k: int, access_level: str
    ) -> list[SearchHit]:
        if self.error:
            raise self.error
        return [hit(self.similarity)]


def api_error(code: int, retry_after: str | None = None) -> errors.APIError:
    body: dict[str, Any] = {"error": {"code": code, "message": f"bad {CANARY}"}}
    if retry_after:
        body["error"]["details"] = [
            {
                "@type": "type.googleapis.com/google.rpc.RetryInfo",
                "retryDelay": retry_after,
            }
        ]
    return errors.APIError(code, body)


def reply(text: str) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(role="model", parts=[types.Part(text=text)]),
                finish_reason=types.FinishReason.STOP,
            )
        ],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=321, candidates_token_count=45, thoughts_token_count=67
        ),
    )


class FakeModels:
    def __init__(self, results: list[Any]) -> None:
        self.results = results

    def generate_content(self, **_: Any) -> types.GenerateContentResponse:
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return cast(types.GenerateContentResponse, result)


class FakeClient:
    def __init__(self, results: list[Any]) -> None:
        self.models = FakeModels(results)


def client_for(
    gemini_results: list[Any], store: FakeStore | None = None, limit: int = 20
) -> TestClient:
    generator = GeminiChat(
        cast(genai.Client, FakeClient(gemini_results)),
        model="sample-chat-model",
        max_output_tokens=2048,
        thinking_level="low",
        sleep=lambda _: None,
    )
    service = RagService(
        embedder=FakeEmbedder(),
        store=store or FakeStore(),
        generator=generator,
        top_k=5,
        min_relevance=0.65,
    )
    app = create_app(
        OfflineSettings(), chat_service=service, rate_limiter=RateLimiter(limit)
    )
    return TestClient(app, raise_server_exceptions=False)


BODY = {
    "question": f"How do I fix {CANARY}?",
    "history": [
        {"role": "user", "content": f"Earlier {CANARY}"},
        {"role": "assistant", "content": f"Answer {CANARY} [1]"},
    ],
}


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    caplog.set_level(logging.DEBUG)
    yield caplog


def chat_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "app.chat"]


# --- The canary (A10) ----------------------------------------------------------


@pytest.mark.parametrize(
    ("results", "store", "expected_http"),
    [
        ([reply(f"Do this {CANARY} [1].")], None, 200),  # answered
        ([reply("NOT_FOUND")], None, 200),  # model says not found
        ([], FakeStore(similarity=0.1), 200),  # below threshold, no Gemini
        ([api_error(400)], None, 502),  # Gemini error
        ([api_error(503), api_error(503), api_error(503)], None, 502),  # retried
        ([api_error(429, retry_after="60s")], None, 503),  # busy
        ([httpx2.ReadTimeout(CANARY)], None, 504),  # timeout (SDK default library)
        ([httpx.ReadTimeout(CANARY)], None, 504),  # timeout (fallback library)
        (  # dropped connections, retried, then a clean 502 (Q008 in T-043)
            [httpx2.RemoteProtocolError(CANARY)] * 3,
            None,
            502,
        ),
        ([], FakeStore(error=RuntimeError(CANARY)), 500),  # our own bug
    ],
)
def test_marker_never_appears_in_logs(
    logs: pytest.LogCaptureFixture,
    results: list[Any],
    store: FakeStore | None,
    expected_http: int,
) -> None:
    response = client_for(results, store).post("/api/chat", json=BODY)
    assert response.status_code == expected_http
    assert logs.records, "nothing was logged"
    assert CANARY not in logs.text
    for record in logs.records:
        assert CANARY not in record.getMessage()
        assert record.exc_info is None or CANARY not in str(record.exc_info[1])


@pytest.mark.parametrize(
    "body",
    [
        {"question": CANARY * 300},  # 422 too long
        {"question": CANARY, "history": [{"role": "system", "content": CANARY}]},
        {"question": CANARY, CANARY: CANARY},  # unknown field
    ],
)
def test_marker_never_logged_for_invalid_requests(
    logs: pytest.LogCaptureFixture, body: Any
) -> None:
    assert client_for([]).post("/api/chat", json=body).status_code == 422
    assert CANARY not in logs.text


def test_marker_never_logged_for_size_media_and_rate_errors(
    logs: pytest.LogCaptureFixture,
) -> None:
    client = client_for([reply("Yes [1].")], limit=3)
    big = ('{"question": "' + CANARY * 4000 + '"}').encode()
    assert (
        client.post(
            "/api/chat", content=big, headers={"Content-Type": "application/json"}
        ).status_code
        == 413
    )
    assert (
        client.post(
            "/api/chat", content=CANARY.encode(), headers={"Content-Type": "text/plain"}
        ).status_code
        == 415
    )
    client.post("/api/chat", json=BODY)
    assert client.post("/api/chat", json=BODY).status_code == 429
    assert CANARY not in logs.text


# --- What is logged ------------------------------------------------------------


def test_answered_request_logs_metadata(logs: pytest.LogCaptureFixture) -> None:
    response = client_for([reply("Do this [1].")]).post("/api/chat", json=BODY)
    (line,) = chat_lines(logs)
    request_id = response.headers["X-Request-ID"]
    assert line.startswith(
        f"request_id={request_id} endpoint=POST /api/chat status=answered http=200 "
    )
    for part in (
        "chunks_retrieved=1",
        "chunks_used=1",
        "doc_ids=kb-1",
        "prompt_tokens=321",
        "output_tokens=45",
        "thinking_tokens=67",
    ):
        assert part in line
    assert "latency_ms=" in line


def test_not_found_without_gemini_logs_no_tokens(
    logs: pytest.LogCaptureFixture,
) -> None:
    client_for([], FakeStore(similarity=0.1)).post("/api/chat", json=BODY)
    (line,) = chat_lines(logs)
    assert "status=not_found" in line
    assert "chunks_retrieved=1 chunks_used=0 doc_ids=-" in line
    assert "tokens" not in line
    # Search hits and scores are for the evaluation only, never the log (T-057).
    assert " retrieved=" not in line and "similarity" not in line
    assert "0.1" not in line  # the fake search score


@pytest.mark.parametrize(
    ("results", "store", "expected"),
    [
        ([api_error(429, retry_after="60s")], None, ("http=503", "code=service_busy")),
        ([], FakeStore(error=RuntimeError("x")), ("http=500", "code=internal_error")),
    ],
)
def test_errors_log_status_and_code(
    logs: pytest.LogCaptureFixture,
    results: list[Any],
    store: FakeStore | None,
    expected: tuple[str, str],
) -> None:
    client_for(results, store).post("/api/chat", json=BODY)
    (line,) = chat_lines(logs)
    assert "status=error" in line
    assert all(part in line for part in expected)


def test_unexpected_error_logs_only_its_type(logs: pytest.LogCaptureFixture) -> None:
    client_for([], FakeStore(error=RuntimeError(CANARY))).post("/api/chat", json=BODY)
    messages = [r.getMessage() for r in logs.records if r.name == "app.core.errors"]
    assert len(messages) == 1
    assert messages[0].startswith("unhandled error type=RuntimeError request_id=")


def test_unexpected_error_type_names_its_library(
    logs: pytest.LogCaptureFixture,
) -> None:
    error = httpx2.RemoteProtocolError(CANARY)
    client_for([], FakeStore(error=error)).post("/api/chat", json=BODY)
    messages = [r.getMessage() for r in logs.records if r.name == "app.core.errors"]
    assert messages[0].startswith(
        "unhandled error type=httpx2.RemoteProtocolError request_id="
    )
    assert CANARY not in logs.text


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (ValueError("x"), "ValueError"),
        (httpx2.ReadTimeout("x"), "httpx2.ReadTimeout"),
        (httpx.ReadTimeout("x"), "httpx.ReadTimeout"),
        (None, "unknown"),
    ],
)
def test_error_type(error: BaseException | None, expected: str) -> None:
    assert error_type(error) == expected


def test_client_address_is_never_logged(logs: pytest.LogCaptureFixture) -> None:
    client = client_for([reply("Yes [1].")])
    test_client = TestClient(client.app, client=("198.51.100.23", 4000))
    test_client.post("/api/chat", json=BODY)
    assert "198.51.100.23" not in logs.text


# --- Guards on uvicorn's logs --------------------------------------------------


def test_crash_report_filter_keeps_only_the_type() -> None:
    try:
        raise ValueError(f"input was {CANARY}")
    except ValueError:
        import sys

        record = logging.LogRecord(
            "uvicorn.error",
            logging.ERROR,
            __file__,
            1,
            "Exception in ASGI application",
            None,
            sys.exc_info(),
        )
    assert CrashReportFilter().filter(record) is True
    assert record.getMessage() == "unhandled error type=ValueError"
    assert record.exc_info is None
    formatted = logging.Formatter().format(record)
    assert CANARY not in formatted


def test_configure_logging_guards_uvicorn_loggers() -> None:
    access = logging.getLogger("uvicorn.access")
    error_logger = logging.getLogger("uvicorn.error")
    app_logger = logging.getLogger("app")
    saved = (access.disabled, list(error_logger.filters), list(app_logger.handlers))
    try:
        configure_logging()
        configure_logging()  # safe to call twice
        assert access.disabled
        assert sum(isinstance(f, CrashReportFilter) for f in error_logger.filters) == 1
        assert len(app_logger.handlers) == len(saved[2]) + 1
    finally:
        access.disabled = saved[0]
        error_logger.filters = saved[1]
        app_logger.handlers = saved[2]
