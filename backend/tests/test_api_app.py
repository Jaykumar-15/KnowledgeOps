"""API tests for the app skeleton (T-034, TEST_PLAN §3.2, API_SPEC §1, §2, §4)."""

from __future__ import annotations

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from pydantic_settings import SettingsConfigDict

from app.api.app import create_app
from app.core.config import Settings

ORIGIN = "http://localhost:5173"


class TypedBody(BaseModel):
    name: str


class OfflineSettings(Settings):
    """Settings that never read the real .env file."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def make_app(**overrides: str) -> FastAPI:
    return create_app(OfflineSettings(**overrides))  # type: ignore[arg-type]


@pytest.fixture
def client() -> TestClient:
    return TestClient(make_app(cors_allowed_origins=ORIGIN))


def assert_error(body: object, code: str) -> str:
    assert isinstance(body, dict)
    assert set(body) == {"error"}
    error = body["error"]
    assert set(error) == {"code", "message", "request_id"}
    assert error["code"] == code
    assert isinstance(error["message"], str) and error["message"]
    request_id = error["request_id"]
    assert isinstance(request_id, str)
    return request_id


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_every_response_has_a_new_request_id(client: TestClient) -> None:
    first = client.get("/api/health").headers["X-Request-ID"]
    second = client.get("/api/health").headers["X-Request-ID"]
    assert uuid.UUID(first) and uuid.UUID(second)
    assert first != second


def test_client_request_id_is_ignored(client: TestClient) -> None:
    response = client.get("/api/health", headers={"X-Request-ID": "chosen-by-client"})
    assert response.headers["X-Request-ID"] != "chosen-by-client"
    assert response.headers.get_list("X-Request-ID") == [
        response.headers["X-Request-ID"]
    ]


def test_unknown_path_is_endpoint_not_found(client: TestClient) -> None:
    response = client.get("/api/nothing-here")
    assert response.status_code == 404
    request_id = assert_error(response.json(), "endpoint_not_found")
    assert request_id == response.headers["X-Request-ID"]


def test_wrong_method_is_method_not_allowed(client: TestClient) -> None:
    response = client.post("/api/health")
    assert response.status_code == 405
    request_id = assert_error(response.json(), "method_not_allowed")
    assert request_id == response.headers["X-Request-ID"]
    assert "GET" in response.headers["Allow"]


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_interactive_docs_are_off(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_unexpected_error_is_internal_error_without_details() -> None:
    app = make_app()

    @app.get("/api/boom")
    async def boom() -> None:
        raise RuntimeError("secret detail SECRET-MARKER")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/api/boom")
    assert response.status_code == 500
    request_id = assert_error(response.json(), "internal_error")
    assert request_id == response.headers["X-Request-ID"]
    assert "SECRET-MARKER" not in response.text


def test_cors_allows_configured_origin_without_credentials(
    client: TestClient,
) -> None:
    response = client.options(
        "/api/health",
        headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == ORIGIN
    assert "Access-Control-Allow-Credentials" not in response.headers
    allowed = response.headers["Access-Control-Allow-Methods"]
    assert {m.strip() for m in allowed.split(",")} == {"GET", "POST"}
    assert "X-Request-ID" in response.headers

    simple = client.get("/api/health", headers={"Origin": ORIGIN})
    assert simple.headers["Access-Control-Allow-Origin"] == ORIGIN
    assert "X-Request-ID" in simple.headers["Access-Control-Expose-Headers"]


def test_cors_rejects_other_origin(client: TestClient) -> None:
    preflight = client.options(
        "/api/health",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "Access-Control-Allow-Origin" not in preflight.headers
    simple = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in simple.headers


def test_cors_rejects_other_methods(client: TestClient) -> None:
    response = client.options(
        "/api/health",
        headers={"Origin": ORIGIN, "Access-Control-Request-Method": "DELETE"},
    )
    assert response.status_code == 400


def test_cors_origins_setting_is_comma_separated() -> None:
    settings = OfflineSettings(
        cors_allowed_origins=" http://a.example , http://b.example ,"
    )
    assert settings.cors_origins == ["http://a.example", "http://b.example"]


def test_fastapi_validation_errors_use_our_format_without_input() -> None:
    app = make_app()

    @app.post("/api/typed")
    async def typed(body: TypedBody) -> None:
        return None

    client = TestClient(app)
    response = client.post("/api/typed", json={"name": 5, "x": "SECRET-MARKER"})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"] == [{"field": "name", "reason": "invalid_type"}]
    assert "SECRET-MARKER" not in response.text
