"""Tests for the chat rate limit (T-041, API_SPEC §5, attack A9). Fake clock."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict

from app.api import rate_limit
from app.api.app import create_app
from app.api.rate_limit import RateLimiter
from app.core.config import Settings
from app.services.chat import ChatAnswer, SourceRef, Turn

CANARY = "CANARY-7Q3"


class OfflineSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class CountingService:
    def __init__(self) -> None:
        self.calls = 0

    def answer(self, question: str, history: Sequence[Turn]) -> ChatAnswer:
        self.calls += 1
        return ChatAnswer(
            status="answered",
            answer="Yes [1].",
            sources=[SourceRef(title="Guide", url=None)],
        )


def make(
    limit: int = 9, host: str = "203.0.113.7"
) -> tuple[TestClient, Clock, CountingService, RateLimiter]:
    clock = Clock()
    limiter = RateLimiter(limit, clock=clock)
    service = CountingService()
    app = create_app(OfflineSettings(), chat_service=service, rate_limiter=limiter)
    return TestClient(app, client=(host, 50000)), clock, service, limiter


def ask(client: TestClient, body: Any = None) -> Any:
    return client.post("/api/chat", json=body or {"question": "Hello?"})


# --- Limiter -------------------------------------------------------------------


def test_limit_must_be_positive() -> None:
    with pytest.raises(ValueError):
        RateLimiter(0)


def test_sliding_window() -> None:
    clock = Clock()
    limiter = RateLimiter(3, clock=clock)
    for _ in range(3):  # requests at 0 s, 20 s, 40 s
        assert limiter.check("a") is None
        clock.now += 20
    # Now 60 s: the first has just expired, so one more fits.
    assert limiter.check("a") is None
    assert limiter.check("a") == 20  # the 20 s request expires in 20 s
    clock.now += 5
    assert limiter.check("a") == 15


def test_refused_requests_are_not_recorded() -> None:
    clock = Clock()
    limiter = RateLimiter(1, clock=clock)
    assert limiter.check("a") is None
    for _ in range(5):
        clock.now += 10
        assert limiter.check("a") is not None
    clock.now += 10  # 60 s after the only accepted request
    assert limiter.check("a") is None


def test_wait_is_at_least_one_second() -> None:
    clock = Clock()
    limiter = RateLimiter(1, clock=clock)
    limiter.check("a")
    clock.now += 59.9
    assert limiter.check("a") == 1


def test_idle_clients_are_swept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rate_limit, "SWEEP_EVERY", 10)
    clock = Clock()
    limiter = RateLimiter(5, clock=clock)
    for i in range(9):
        limiter.check(f"client-{i}")
    assert limiter.tracked_clients() == 9
    clock.now += 61
    limiter.check("new")  # 10th check: sweep runs first
    assert limiter.tracked_clients() == 1


# --- Route (A9) ----------------------------------------------------------------


def test_default_limit_matches_chat_budget() -> None:
    # D-029: chat budget 9 a minute. Read the field default, so a local .env or
    # environment variable can't change the result.
    assert Settings.model_fields["chat_rate_limit_per_minute"].default == 9


def test_tenth_request_is_rate_limited() -> None:
    client, _, service, _ = make()
    for _ in range(9):
        assert ask(client).status_code == 200
    response = ask(client, {"question": CANARY})
    assert response.status_code == 429
    error = response.json()["error"]
    assert error["code"] == "rate_limited"
    assert error["message"] == "Too many requests. Please wait a moment."
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert response.headers["Retry-After"] == "60"
    assert CANARY not in response.text
    assert service.calls == 9  # the refused request never reached the service


def test_client_recovers_after_the_window() -> None:
    client, clock, _, _ = make(limit=2)
    ask(client)
    ask(client)
    assert ask(client).status_code == 429
    clock.now += 60
    assert ask(client).status_code == 200


def test_clients_are_counted_separately() -> None:
    first, _, _, limiter = make(limit=1, host="203.0.113.1")
    assert ask(first).status_code == 200
    assert ask(first).status_code == 429
    second = TestClient(first.app, client=("203.0.113.2", 50000))
    assert ask(second).status_code == 200
    assert limiter.tracked_clients() == 2


def test_invalid_requests_count() -> None:
    client, _, service, _ = make(limit=2)
    assert ask(client, {"question": ""}).status_code == 422
    client.post("/api/chat", content=b"x", headers={"Content-Type": "text/plain"})
    assert ask(client).status_code == 429
    assert service.calls == 0


def test_health_and_preflight_are_not_limited() -> None:
    client, _, _, _ = make(limit=1)
    ask(client)
    assert ask(client).status_code == 429
    for _ in range(5):
        assert client.get("/api/health").status_code == 200
        preflight = client.options(
            "/api/chat",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert preflight.status_code == 200


def test_retry_after_is_readable_by_the_frontend() -> None:
    client, _, _, _ = make(limit=1)
    ask(client)
    response = client.post(
        "/api/chat",
        json={"question": "Hi?"},
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 429
    assert "Retry-After" in response.headers["Access-Control-Expose-Headers"]


def test_limit_comes_from_settings() -> None:
    service = CountingService()
    app = create_app(
        OfflineSettings(chat_rate_limit_per_minute=3), chat_service=service
    )
    client = TestClient(app)
    assert [ask(client).status_code for _ in range(4)] == [200, 200, 200, 429]


def test_limiter_never_logs(caplog: pytest.LogCaptureFixture) -> None:
    client, _, _, _ = make(limit=1, host="198.51.100.77")
    ask(client)
    ask(client)
    assert "198.51.100.77" not in caplog.text
