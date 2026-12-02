"""Gemini chat provider (T-036, DESIGN §5.3, D-004, D-024).

The only module that calls the Gemini generation API. It sends one system
instruction and one user message, with no tools and no sampling settings
(``temperature``, ``top_p`` and ``top_k`` are deprecated). It returns only the
visible answer text: "thought" parts are dropped.

Time limit: one call takes at most ``total_timeout`` seconds (30, API_SPEC §4),
retries included. Each HTTP request gets only the time that is left.

Free tier (RULES R12, D-020): on HTTP 429 the provider waits for Google's
``RetryInfo`` delay if it still fits in the time limit; otherwise it raises
``ChatBusy`` with a ``retry_after`` for the client.

Thinking: ``gemini-3.8-flash`` thinks by default, and thinking tokens count toward
``max_output_tokens``. An answer cut off by that limit is an error, never a
half-finished answer (D-024).

Errors never contain prompt, question, or answer text (RULES R5): only HTTP
statuses, exception type names, and Gemini's reason codes.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from typing import Literal

from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from app.core.config import Settings
from app.providers.gemini_retry import (
    RETRY_STATUS_CODES,
    TIMEOUT_ERRORS,
    TRANSPORT_ERRORS,
    retry_delay,
)

logger = logging.getLogger(__name__)

TOTAL_TIMEOUT_SECONDS = 30.0  # API_SPEC §4: 504 after 30 seconds
MAX_ATTEMPTS = 3
BACKOFF_SECONDS = 1.0  # waits 1, then 2 seconds between attempts
MIN_ATTEMPT_SECONDS = 5.0  # don't start an attempt with less time than this left
DEFAULT_BUSY_RETRY_AFTER = 10  # seconds, when Google gives no RetryInfo

ThinkingLevel = Literal["low", "medium", "high"]


class ChatProviderError(Exception):
    """Generation failed. The message never contains prompt or answer text."""


class ChatBusy(ChatProviderError):
    """Gemini's quota is used up for now (HTTP 429 after retries)."""

    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class ChatTimeout(ChatProviderError):
    """Gemini did not answer within the time limit."""


class ChatFailed(ChatProviderError):
    """Gemini returned an error, a blocked response, or an unusable answer."""


class Generation(BaseModel):
    text: str
    prompt_tokens: int | None = None
    output_tokens: int | None = None
    thinking_tokens: int | None = None


class GeminiChat:
    def __init__(
        self,
        client: genai.Client,
        *,
        model: str,
        max_output_tokens: int,
        thinking_level: ThinkingLevel,
        total_timeout: float = TOTAL_TIMEOUT_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self.model = model
        self.max_output_tokens = max_output_tokens
        self.thinking_level = thinking_level
        self.total_timeout = total_timeout
        self._sleep = sleep
        self._clock = clock

    @classmethod
    def from_settings(cls, settings: Settings) -> GeminiChat:
        key = settings.gemini_api_key.get_secret_value()
        if not key:
            raise ChatFailed("GEMINI_API_KEY is not set (see DEVELOPMENT §2)")
        # The key is passed explicitly so a stray GOOGLE_API_KEY can't override it
        # (D-003).
        return cls(
            genai.Client(api_key=key),
            model=settings.gemini_chat_model,
            max_output_tokens=settings.rag_max_output_tokens,
            thinking_level=settings.gemini_chat_thinking_level,
        )

    def generate(
        self, system_instruction: str, user_content: str, budget: float | None = None
    ) -> Generation:
        """One answer for one prompt, within the time limit.

        ``budget`` (seconds) replaces ``total_timeout``, so a caller can share one
        deadline between the query embedding and generation (D-024).
        """
        deadline = self._clock() + (self.total_timeout if budget is None else budget)
        contents = [types.Content(role="user", parts=[types.Part(text=user_content)])]
        for attempt in range(MAX_ATTEMPTS):
            remaining = deadline - self._clock()
            if remaining <= 0 or (remaining < MIN_ATTEMPT_SECONDS and attempt > 0):
                raise ChatTimeout("Gemini chat request: time limit reached")
            try:
                response = self._client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=self._config(system_instruction, remaining),
                )
                return self._check(response)
            except errors.APIError as error:
                problem = f"HTTP {error.code}"
                if error.code not in RETRY_STATUS_CODES:
                    raise ChatFailed(f"Gemini chat request failed: {problem}") from None
                asked = retry_delay(error) if error.code == 429 else None
            except TIMEOUT_ERRORS:
                raise ChatTimeout("Gemini chat request: timed out") from None
            except TRANSPORT_ERRORS as error:
                problem = f"connection error ({type(error).__name__})"
                asked = None

            wait = BACKOFF_SECONDS * 2**attempt
            if asked is not None:
                wait = max(wait, asked + 1.0)
            out_of_tries = attempt == MAX_ATTEMPTS - 1
            no_time = self._clock() + wait + MIN_ATTEMPT_SECONDS > deadline
            if out_of_tries or no_time:
                if problem == "HTTP 429":
                    retry_after = (
                        math.ceil(asked) if asked else DEFAULT_BUSY_RETRY_AFTER
                    )
                    raise ChatBusy("Gemini chat quota used up (HTTP 429)", retry_after)
                raise ChatFailed(f"Gemini chat request failed: {problem}")
            logger.warning("chat request: %s; retrying in %.0f s", problem, wait)
            self._sleep(wait)
        raise AssertionError("unreachable")  # pragma: no cover

    # --- Internals --------------------------------------------------------------

    def _config(
        self, system_instruction: str, remaining: float
    ) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            system_instruction=system_instruction,
            max_output_tokens=self.max_output_tokens,
            thinking_config=types.ThinkingConfig(
                thinking_level=types.ThinkingLevel(self.thinking_level.upper())
            ),
            candidate_count=1,
            # No tools: the model has no actions (ARCHITECTURE §7.4).
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            ),
            # This request gets only the time that is left (milliseconds).
            http_options=types.HttpOptions(timeout=max(1, int(remaining * 1000))),
        )

    def _check(self, response: types.GenerateContentResponse) -> Generation:
        feedback = response.prompt_feedback
        if feedback is not None and feedback.block_reason is not None:
            raise ChatFailed(
                f"Gemini blocked the prompt: {_name(feedback.block_reason)}"
            )
        if not response.candidates:
            raise ChatFailed("Gemini returned no answer")
        candidate = response.candidates[0]
        reason = candidate.finish_reason
        if reason == types.FinishReason.MAX_TOKENS:
            raise ChatFailed("Gemini answer cut off at the output token limit")
        if reason not in (None, types.FinishReason.STOP):
            raise ChatFailed(f"Gemini stopped the answer: {_name(reason)}")
        parts = candidate.content.parts if candidate.content else None
        text = "".join(p.text for p in parts or [] if p.text and not p.thought)
        if not text.strip():
            raise ChatFailed("Gemini returned an empty answer")
        usage = response.usage_metadata
        return Generation(
            text=text,
            prompt_tokens=usage.prompt_token_count if usage else None,
            output_tokens=usage.candidates_token_count if usage else None,
            thinking_tokens=usage.thoughts_token_count if usage else None,
        )


def _name(reason: object) -> str:
    """An enum's name only, e.g. ``SAFETY``."""
    return str(getattr(reason, "name", "UNKNOWN"))
