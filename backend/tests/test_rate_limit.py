"""Tests for the chat rate limit (T-041, API_SPEC §5, attack A9). Fake clock."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict

from app.api import rate_limit
from app.api.app import create_app
from app.api.rate_limit import RateLimiter, SharedQuota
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


# --- Client address behind a proxy (T-074, D-045) ----------------------------------

KOYEB_EDGE = "10.0.0.5"  # the direct connection on Koyeb is its edge proxy


def behind_proxy(
    limit: int = 1, hops: int = 1
) -> tuple[TestClient, CountingService, RateLimiter]:
    limiter = RateLimiter(limit, clock=Clock())
    service = CountingService()
    app = create_app(
        OfflineSettings(trusted_proxy_hops=hops),
        chat_service=service,
        rate_limiter=limiter,
    )
    return TestClient(app, client=(KOYEB_EDGE, 50000)), service, limiter


def ask_from(client: TestClient, forwarded: str | list[str] | None) -> int:
    headers: list[tuple[str, str]] = []
    if isinstance(forwarded, str):
        headers.append(("X-Forwarded-For", forwarded))
    elif forwarded:
        headers.extend(("X-Forwarded-For", value) for value in forwarded)
    response = client.post("/api/chat", json={"question": "Hello?"}, headers=headers)
    return response.status_code


def test_default_ignores_forwarded_header() -> None:
    assert Settings.model_fields["trusted_proxy_hops"].default == 0
    client, _, _, limiter = make(limit=1, host="203.0.113.9")
    client.post(
        "/api/chat", json={"question": "Hi?"}, headers={"X-Forwarded-For": "1.1.1.1"}
    )
    assert limiter.tracked_clients() == 1
    # A different fake address doesn't get a new limit: the header isn't trusted.
    response = client.post(
        "/api/chat", json={"question": "Hi?"}, headers={"X-Forwarded-For": "2.2.2.2"}
    )
    assert response.status_code == 429


def test_two_users_behind_the_proxy_are_counted_separately() -> None:
    client, _, limiter = behind_proxy(limit=1)
    assert ask_from(client, "198.51.100.1") == 200
    assert ask_from(client, "198.51.100.2") == 200
    assert ask_from(client, "198.51.100.1") == 429
    assert limiter.tracked_clients() == 2


def test_a_faked_first_entry_does_not_get_a_new_limit() -> None:
    # The client sends its own X-Forwarded-For; the edge appends the real address.
    client, _, _ = behind_proxy(limit=1)
    assert ask_from(client, "1.1.1.1, 198.51.100.7") == 200
    assert ask_from(client, "2.2.2.2, 198.51.100.7") == 429


def test_several_header_copies_are_combined_in_order() -> None:
    client, _, limiter = behind_proxy(limit=1)
    assert ask_from(client, ["9.9.9.9", "198.51.100.7"]) == 200
    assert ask_from(client, "198.51.100.7") == 429
    assert limiter.tracked_clients() == 1


def test_two_hops_take_the_second_entry_from_the_end() -> None:
    client, _, _ = behind_proxy(limit=1, hops=2)
    assert ask_from(client, "1.1.1.1, 198.51.100.7, 10.1.1.1") == 200
    assert ask_from(client, "2.2.2.2, 198.51.100.7, 10.2.2.2") == 429


def test_ipv4_with_a_port_counts_as_that_address() -> None:
    client, _, _ = behind_proxy(limit=1)
    assert ask_from(client, "198.51.100.7:51234") == 200
    assert ask_from(client, "198.51.100.7") == 429


@pytest.mark.parametrize(
    "forwarded", [None, "", "not-an-ip", "198.51.100.7, ", "<script>"]
)
def test_missing_or_bad_header_falls_back_to_the_connection(
    forwarded: str | None,
) -> None:
    # Such requests share the proxy's one limit instead of slipping past it.
    client, _, limiter = behind_proxy(limit=1)
    assert ask_from(client, forwarded) == 200
    assert ask_from(client, "garbage") == 429
    assert limiter.tracked_clients() == 1


def test_forwarded_address_is_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("DEBUG")
    client, _, _ = behind_proxy(limit=1)
    ask_from(client, "198.51.100.77")
    ask_from(client, "198.51.100.77")
    assert "198.51.100.77" not in caplog.text


# --- Shared quota for all clients (T-075, D-046) -------------------------------


def shared(
    per_minute: int = 9, per_day: int = 400, client_limit: int = 9
) -> tuple[TestClient, Clock, CountingService]:
    clock = Clock()
    service = CountingService()
    app = create_app(
        OfflineSettings(),
        chat_service=service,
        rate_limiter=RateLimiter(client_limit, clock=clock),
        shared_quota=SharedQuota(per_minute, per_day, clock=clock),
    )
    return TestClient(app), clock, service


def ask_as(client: TestClient, host: str, body: Any = None) -> Any:
    other = TestClient(client.app, client=(host, 50000))
    return ask(other, body)


def test_shared_limits_must_be_positive() -> None:
    with pytest.raises(ValueError):
        SharedQuota(0, 400)
    with pytest.raises(ValueError):
        SharedQuota(9, 0)


def test_shared_defaults_match_chat_budget() -> None:
    # D-029: 9 a minute and 400 a day for chat.
    assert Settings.model_fields["chat_shared_limit_per_minute"].default == 9
    assert Settings.model_fields["chat_shared_limit_per_day"].default == 400


def test_quota_minute_window() -> None:
    clock = Clock()
    quota = SharedQuota(2, 100, clock=clock)
    assert quota.check() is None
    clock.now += 30
    assert quota.check() is None
    assert quota.check() == 30
    clock.now += 30  # the first has expired
    assert quota.check() is None


def test_quota_day_window() -> None:
    clock = Clock()
    quota = SharedQuota(5, 3, clock=clock)
    for _ in range(3):
        assert quota.check() is None
        clock.now += 3600
    # 3 h after the first: it frees 21 h from now.
    assert quota.check() == 21 * 3600
    clock.now += 21 * 3600
    assert quota.check() is None


def test_quota_waits_for_the_longer_window() -> None:
    clock = Clock()
    quota = SharedQuota(1, 1, clock=clock)
    assert quota.check() is None
    assert quota.check() == 86400


def test_quota_refused_requests_are_not_recorded() -> None:
    clock = Clock()
    quota = SharedQuota(1, 2, clock=clock)
    assert quota.check() is None
    for _ in range(5):
        clock.now += 10
        assert quota.check() is not None
    clock.now += 10  # 60 s after the only accepted request
    assert quota.check() is None  # the day window still has room


def test_tenth_request_from_different_clients_is_busy() -> None:
    client, _, service = shared()
    for i in range(9):
        assert ask_as(client, f"198.51.100.{i + 1}").status_code == 200
    response = ask_as(client, "198.51.100.50", {"question": CANARY})
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "service_busy"
    assert error["message"] == (
        "The assistant is busy right now. Please try again shortly."
    )
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert response.headers["Retry-After"] == "60"
    assert CANARY not in response.text
    assert service.calls == 9


def test_shared_day_limit_across_clients() -> None:
    client, clock, service = shared(per_minute=100, per_day=3)
    for i in range(3):
        assert ask_as(client, f"198.51.100.{i + 1}").status_code == 200
    response = ask_as(client, "198.51.100.9")
    assert response.status_code == 503
    assert response.headers["Retry-After"] == "86400"
    clock.now += 86400
    assert ask_as(client, "198.51.100.9").status_code == 200
    assert service.calls == 4


def test_invalid_requests_do_not_use_the_shared_quota() -> None:
    client, _, service = shared(per_minute=1, client_limit=100)
    assert ask_as(client, "198.51.100.1", {"question": ""}).status_code == 422
    assert ask_as(client, "198.51.100.2", {"question": ""}).status_code == 422
    assert ask_as(client, "198.51.100.3").status_code == 200
    assert service.calls == 1


def test_per_client_limit_runs_before_the_shared_quota() -> None:
    # A client over its own limit gets 429 and doesn't use the shared budget.
    client, _, service = shared(per_minute=3, client_limit=1)
    assert ask_as(client, "198.51.100.1").status_code == 200
    assert ask_as(client, "198.51.100.1").status_code == 429
    assert ask_as(client, "198.51.100.1").status_code == 429
    assert ask_as(client, "198.51.100.2").status_code == 200
    assert ask_as(client, "198.51.100.3").status_code == 200
    assert ask_as(client, "198.51.100.4").status_code == 503
    assert service.calls == 3


def test_shared_limits_come_from_settings() -> None:
    service = CountingService()
    app = create_app(
        OfflineSettings(chat_shared_limit_per_minute=2), chat_service=service
    )
    client = TestClient(app)
    codes = [ask_as(client, f"198.51.100.{i + 1}").status_code for i in range(3)]
    assert codes == [200, 200, 503]


def test_shared_quota_never_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("DEBUG")
    client, _, _ = shared(per_minute=1)
    ask_as(client, "198.51.100.77", {"question": CANARY})
    ask_as(client, "198.51.100.78", {"question": CANARY})
    assert "198.51.100.77" not in caplog.text
    assert "198.51.100.78" not in caplog.text
    assert CANARY not in caplog.text
