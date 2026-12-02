"""Tests for the Gemini chat provider (T-036). Fake client: no API calls."""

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
from app.providers.gemini_chat import (
    ChatBusy,
    ChatFailed,
    ChatTimeout,
    GeminiChat,
)

CANARY = "CANARY-7Q3"
SYSTEM = "System rules."
PROMPT = f"<question>{CANARY}</question>"


class OfflineSettings(Settings):
    """Settings that never read the real .env file."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def answer(
    *parts: types.Part,
    finish: types.FinishReason | None = types.FinishReason.STOP,
) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(role="model", parts=list(parts)),
                finish_reason=finish,
            )
        ],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=120, candidates_token_count=30, thoughts_token_count=50
        ),
    )


def text(value: str, thought: bool | None = None) -> types.Part:
    return types.Part(text=value, thought=thought)


OK = answer(text("Open the reset page. [1]"))


class FakeClock:
    """Time that moves only when the provider sleeps or a call takes time."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.waits: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


class FakeModels:
    def __init__(self, clock: FakeClock, results: list[Any]) -> None:
        self.clock = clock
        self.results = list(results)
        self.calls: list[dict[str, Any]] = []
        self.call_seconds = 0.0  # how long each call "takes"

    def generate_content(
        self, *, model: str, contents: Any, config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse:
        self.calls.append({"model": model, "contents": contents, "config": config})
        self.clock.now += self.call_seconds
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return cast(types.GenerateContentResponse, result)


class FakeClient:
    def __init__(self, models: FakeModels) -> None:
        self.models = models


def make(*results: Any) -> tuple[GeminiChat, FakeModels, FakeClock]:
    clock = FakeClock()
    models = FakeModels(clock, list(results))
    chat = GeminiChat(
        cast(genai.Client, FakeClient(models)),
        model="sample-chat-model",
        max_output_tokens=2048,
        thinking_level="low",
        sleep=clock.sleep,
        clock=lambda: clock.now,
    )
    return chat, models, clock


def api_error(code: int, retry_after: str | None = None) -> errors.APIError:
    body: dict[str, Any] = {"error": {"code": code, "message": f"fake {CANARY}"}}
    if retry_after is not None:
        body["error"]["details"] = [
            {
                "@type": "type.googleapis.com/google.rpc.RetryInfo",
                "retryDelay": retry_after,
            }
        ]
    return errors.APIError(code, body)


# --- Request -------------------------------------------------------------------


def test_request_settings() -> None:
    chat, models, _ = make(OK)
    chat.generate(SYSTEM, PROMPT)

    call = models.calls[0]
    assert call["model"] == "sample-chat-model"
    config: types.GenerateContentConfig = call["config"]
    assert config.system_instruction == SYSTEM  # separate from user content
    assert config.max_output_tokens == 2048
    assert config.thinking_config is not None
    assert config.thinking_config.thinking_level == types.ThinkingLevel.LOW
    assert config.candidate_count == 1
    assert config.tools is None
    assert config.automatic_function_calling is not None
    assert config.automatic_function_calling.disable is True
    # Deprecated sampling settings are never sent.
    assert config.temperature is None
    assert config.top_p is None
    assert config.top_k is None
    assert config.http_options is not None
    assert config.http_options.timeout == 30_000

    contents = call["contents"]
    assert len(contents) == 1 and contents[0].role == "user"
    assert contents[0].parts[0].text == PROMPT


def test_returns_answer_and_token_counts() -> None:
    chat, _, _ = make(OK)
    result = chat.generate(SYSTEM, PROMPT)
    assert result.text == "Open the reset page. [1]"
    assert (result.prompt_tokens, result.output_tokens, result.thinking_tokens) == (
        120,
        30,
        50,
    )


def test_thought_parts_are_dropped() -> None:
    chat, _, _ = make(
        answer(text("secret reasoning", thought=True), text("Answer"), text(" [1]"))
    )
    assert chat.generate(SYSTEM, PROMPT).text == "Answer [1]"


def test_from_settings_needs_a_key() -> None:
    with pytest.raises(ChatFailed, match="GEMINI_API_KEY"):
        GeminiChat.from_settings(OfflineSettings(gemini_api_key=SecretStr("")))


def test_from_settings_uses_chat_settings() -> None:
    settings = OfflineSettings(
        gemini_api_key=SecretStr("fake-key"),
        gemini_chat_model="other-model",
        gemini_chat_thinking_level="high",
        rag_max_output_tokens=4096,
    )
    chat = GeminiChat.from_settings(settings)
    assert (chat.model, chat.thinking_level, chat.max_output_tokens) == (
        "other-model",
        "high",
        4096,
    )


def test_minimal_thinking_is_not_a_valid_setting() -> None:
    with pytest.raises(ValueError, match="gemini_chat_thinking_level"):
        OfflineSettings(gemini_chat_thinking_level="minimal")  # type: ignore[arg-type]


# --- Unusable answers ----------------------------------------------------------


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (
            types.GenerateContentResponse(
                prompt_feedback=types.GenerateContentResponsePromptFeedback(
                    block_reason=types.BlockedReason.SAFETY
                )
            ),
            "blocked the prompt: SAFETY",
        ),
        (types.GenerateContentResponse(candidates=[]), "no answer"),
        (
            answer(text("Step 1. Step 2"), finish=types.FinishReason.MAX_TOKENS),
            "cut off",
        ),
        (
            answer(text("x"), finish=types.FinishReason.SAFETY),
            "stopped the answer: SAFETY",
        ),
        (
            answer(text("x"), finish=types.FinishReason.RECITATION),
            "stopped the answer: RECITATION",
        ),
        (answer(text("  \n")), "empty answer"),
        (answer(text("only thinking", thought=True)), "empty answer"),
        (answer(), "empty answer"),
    ],
)
def test_unusable_answers_fail(
    response: types.GenerateContentResponse, message: str
) -> None:
    chat, models, _ = make(response)
    with pytest.raises(ChatFailed, match=message):
        chat.generate(SYSTEM, PROMPT)
    assert len(models.calls) == 1  # not retried


# --- Retries and the time limit ------------------------------------------------


def test_server_error_is_retried() -> None:
    chat, models, clock = make(api_error(503), api_error(500), OK)
    assert chat.generate(SYSTEM, PROMPT).text.startswith("Open")
    assert len(models.calls) == 3
    assert clock.waits == [1.0, 2.0]


# google-genai raises httpx2 errors by default, httpx errors as a fallback (D-027).
CONNECTION_ERRORS = [
    httpx2.ConnectError("down"),
    httpx2.RemoteProtocolError("dropped"),
    httpx.ConnectError("down"),
    httpx.RemoteProtocolError("dropped"),
]
TIMEOUTS = [httpx2.ReadTimeout("slow"), httpx.ReadTimeout("slow")]


@pytest.mark.parametrize("error", CONNECTION_ERRORS)
def test_connection_error_is_retried(error: Exception) -> None:
    chat, models, _ = make(error, OK)
    chat.generate(SYSTEM, PROMPT)
    assert len(models.calls) == 2


@pytest.mark.parametrize("error", CONNECTION_ERRORS)
def test_repeated_connection_errors_fail_cleanly(error: Exception) -> None:
    chat, models, _ = make(error, error, error)
    with pytest.raises(ChatFailed, match=type(error).__name__):
        chat.generate(SYSTEM, PROMPT)
    assert len(models.calls) == 3


def test_each_retry_gets_only_the_time_left() -> None:
    chat, models, _ = make(api_error(503), OK)
    models.call_seconds = 4.0
    chat.generate(SYSTEM, PROMPT)
    timeouts = [c["config"].http_options.timeout for c in models.calls]
    assert timeouts == [30_000, 25_000]  # 30 − 4 (call) − 1 (wait)


@pytest.mark.parametrize("code", [400, 401, 403, 404])
def test_client_errors_fail_without_retry(code: int) -> None:
    chat, models, _ = make(api_error(code))
    with pytest.raises(ChatFailed, match=f"HTTP {code}"):
        chat.generate(SYSTEM, PROMPT)
    assert len(models.calls) == 1


def test_server_errors_fail_after_three_attempts() -> None:
    chat, models, _ = make(api_error(500), api_error(502), api_error(503))
    with pytest.raises(ChatFailed, match="HTTP 503"):
        chat.generate(SYSTEM, PROMPT)
    assert len(models.calls) == 3


@pytest.mark.parametrize("error", TIMEOUTS)
def test_timeout_is_not_retried(error: Exception) -> None:
    chat, models, _ = make(error)
    with pytest.raises(ChatTimeout):
        chat.generate(SYSTEM, PROMPT)
    assert len(models.calls) == 1


def test_short_quota_wait_is_retried() -> None:
    chat, models, clock = make(api_error(429, retry_after="3s"), OK)
    chat.generate(SYSTEM, PROMPT)
    assert clock.waits == [4.0]  # Google's delay + 1 s
    assert len(models.calls) == 2


def test_quota_wait_longer_than_time_limit_is_busy() -> None:
    chat, models, clock = make(api_error(429, retry_after="41.2s"))
    with pytest.raises(ChatBusy) as caught:
        chat.generate(SYSTEM, PROMPT)
    assert caught.value.retry_after == 42
    assert clock.waits == []  # gave up at once instead of waiting
    assert len(models.calls) == 1


def test_quota_without_retry_info_is_busy_after_attempts() -> None:
    chat, _, _ = make(api_error(429), api_error(429), api_error(429))
    with pytest.raises(ChatBusy) as caught:
        chat.generate(SYSTEM, PROMPT)
    assert caught.value.retry_after == 10


def test_total_time_never_exceeds_limit() -> None:
    chat, models, clock = make(api_error(503), api_error(503), OK)
    models.call_seconds = 12.0
    with pytest.raises(ChatFailed):
        chat.generate(SYSTEM, PROMPT)
    assert clock.now - 1000.0 <= 30.0
    assert len(models.calls) == 2  # a third try would not have had 5 s left


# --- Privacy -------------------------------------------------------------------


@pytest.mark.parametrize(
    "result",
    [
        api_error(400),
        api_error(429, retry_after="60s"),
        httpx2.ReadTimeout(CANARY),
        httpx.ReadTimeout(CANARY),
        answer(text(CANARY), finish=types.FinishReason.MAX_TOKENS),
        answer(text(CANARY), finish=types.FinishReason.SAFETY),
    ],
)
def test_errors_never_contain_text(
    result: Any, caplog: pytest.LogCaptureFixture
) -> None:
    chat, _, _ = make(result)
    with pytest.raises((ChatFailed, ChatBusy, ChatTimeout)) as caught:
        chat.generate(SYSTEM, PROMPT)
    assert CANARY not in str(caught.value)
    assert CANARY not in repr(caught.value)
    assert caught.value.__cause__ is None  # raised "from None"
    assert CANARY not in caplog.text


def test_retry_logs_never_contain_text(caplog: pytest.LogCaptureFixture) -> None:
    # Three attempts: two failures with the marker, then an answer.
    chat, _, _ = make(
        httpx2.RemoteProtocolError(CANARY), httpx.ConnectError(CANARY), OK
    )
    chat.generate(SYSTEM, PROMPT)
    assert "retrying" in caplog.text
    assert CANARY not in caplog.text


def test_budget_replaces_the_default_time_limit() -> None:
    chat, models, _ = make(OK)
    chat.generate(SYSTEM, PROMPT, budget=12.5)
    assert models.calls[0]["config"].http_options.timeout == 12_500


def test_no_budget_left_is_a_timeout_without_a_call() -> None:
    chat, models, _ = make(OK)
    with pytest.raises(ChatTimeout):
        chat.generate(SYSTEM, PROMPT, budget=0)
    assert models.calls == []
