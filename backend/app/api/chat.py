"""``POST /api/chat`` (API_SPEC §3): checks the request, then asks the chat service.

The body is read and parsed here, not by FastAPI, so that:
- reading stops as soon as the body passes 32 KB (``413``);
- FastAPI's default validation error, which echoes the input, never runs;
- every error is the API_SPEC §4 format with field and reason only.

Lengths are counted in Unicode code points (Python ``len``). The frontend must count
the same way (API_SPEC §3.1).
"""

from __future__ import annotations

import ipaddress
import json
import logging
import time

from fastapi import APIRouter, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.api.chat_models import ChatRequest, ChatResponse, Source
from app.api.rate_limit import RateLimiter, SharedQuota
from app.core.config import Settings
from app.core.errors import (
    VALIDATION_MESSAGE,
    ErrorDetail,
    RequestRejected,
    details_from_pydantic,
)
from app.core.request_id import request_id_of
from app.services.chat import (
    AnswerBusy,
    AnswerFailed,
    AnswerTimeout,
    AnswerTrace,
    ChatAnswer,
    ChatService,
    Turn,
)

MAX_BODY_BYTES = 32 * 1024  # API_SPEC §3.1

# One metadata line per chat request (ARCHITECTURE §7.5). Never the question,
# history, prompt, answer, chunk text, API key, or client address (RULES R5).
logger = logging.getLogger("app.chat")


def _invalid(details: list[ErrorDetail]) -> RequestRejected:
    return RequestRejected(422, "validation_error", VALIDATION_MESSAGE, details)


def _too_large() -> RequestRejected:
    return RequestRejected(413, "request_too_large", "The request is too large.")


async def read_json_body(request: Request) -> object:
    """Check the media type and size, then parse the JSON body."""
    media_type = request.headers.get("content-type", "").split(";")[0].strip()
    if media_type.lower() != "application/json":
        raise RequestRejected(
            415, "unsupported_media_type", "The request must be JSON."
        )

    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        raise _too_large()
    body = bytearray()
    async for part in request.stream():
        body.extend(part)
        if len(body) > MAX_BODY_BYTES:
            raise _too_large()

    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        # Malformed JSON, invalid UTF-8, or nesting too deep (API_SPEC §4).
        raise _invalid([ErrorDetail(field="body", reason="invalid_type")]) from None


def check_limits(request: ChatRequest, settings: Settings) -> list[ErrorDetail]:
    """The API_SPEC §3.1 rules that depend on settings. All problems are reported."""
    details: list[ErrorDetail] = []
    question = request.question.strip()
    if not question:
        details.append(ErrorDetail(field="question", reason="empty"))
    elif len(question) > settings.chat_max_question_chars:
        details.append(ErrorDetail(field="question", reason="too_long"))

    for i, turn in enumerate(request.history):
        if not turn.content.strip():
            details.append(ErrorDetail(field=f"history[{i}].content", reason="empty"))
    if len(request.history) > settings.chat_max_history_turns:
        details.append(ErrorDetail(field="history", reason="too_many_turns"))
    if sum(len(t.content) for t in request.history) > settings.chat_max_history_chars:
        details.append(ErrorDetail(field="history", reason="history_too_long"))
    return details


async def parse_chat_request(request: Request, settings: Settings) -> ChatRequest:
    data = await read_json_body(request)
    try:
        chat_request = ChatRequest.model_validate(data)
    except ValidationError as error:
        # include_input=False: the submitted values never reach the error.
        raise _invalid(
            details_from_pydantic(error.errors(include_input=False))
        ) from None
    details = check_limits(chat_request, settings)
    if details:
        raise _invalid(details)
    return chat_request


def client_address(request: Request, trusted_proxy_hops: int) -> str:
    """The address the rate limit counts (API_SPEC §5, D-045).

    Behind ``trusted_proxy_hops`` proxies that each append to X-Forwarded-For, the
    client is that many entries from the **end** (all copies of the header
    combined). Entries before it are whatever the client sent, so they are never
    used. If the header is missing, too short, or the entry isn't an IP address,
    the direct connection's address is used: those requests share one limit.
    """
    direct = request.client.host if request.client else "unknown"
    if trusted_proxy_hops == 0:
        return direct
    entries = [
        entry.strip()
        for value in request.headers.getlist("x-forwarded-for")
        for entry in value.split(",")
    ]
    if len(entries) < trusted_proxy_hops:
        return direct
    candidate = entries[-trusted_proxy_hops]
    if candidate.count(":") == 1:  # IPv4 with a port
        candidate = candidate.split(":", 1)[0]
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return direct


def check_rate_limit(
    request: Request, limiter: RateLimiter, trusted_proxy_hops: int = 0
) -> None:
    """API_SPEC §5. Runs first, before the body is read. The client's address is
    used only for counting, in memory; it is never logged."""
    wait = limiter.check(client_address(request, trusted_proxy_hops))
    if wait is not None:
        raise RequestRejected(
            429,
            "rate_limited",
            "Too many requests. Please wait a moment.",
            headers={"Retry-After": str(wait)},
        )


BUSY_MESSAGE = "The assistant is busy right now. Please try again shortly."


def check_shared_quota(quota: SharedQuota) -> None:
    """API_SPEC §5 (T-075). Runs after the body is validated, just before the
    service, so only requests that would call Gemini use the shared budget."""
    wait = quota.check()
    if wait is not None:
        raise RequestRejected(
            503, "service_busy", BUSY_MESSAGE, headers={"Retry-After": str(wait)}
        )


def chat_router(
    service: ChatService,
    settings: Settings,
    limiter: RateLimiter | None = None,
    quota: SharedQuota | None = None,
) -> APIRouter:
    router = APIRouter()
    limiter = limiter or RateLimiter(settings.chat_rate_limit_per_minute)
    quota = quota or SharedQuota(
        settings.chat_shared_limit_per_minute, settings.chat_shared_limit_per_day
    )

    @router.post("/chat")
    async def chat(request: Request) -> ChatResponse:
        started = time.perf_counter()
        try:
            check_rate_limit(request, limiter, settings.trusted_proxy_hops)
            result = await _answer(request)
        except RequestRejected as error:
            log_request(request, started, error.status_code, code=error.code)
            raise
        except Exception as error:
            log_request(request, started, 500, code="internal_error", kind=error)
            raise
        log_request(request, started, 200, result=result)
        return ChatResponse(
            status=result.status,
            answer=result.answer,
            sources=[Source(title=s.title, url=s.url) for s in result.sources],
            # The support link is offered only when nothing was found (DESIGN §9).
            support_url=settings.support_url if result.status == "not_found" else None,
            request_id=request_id_of(request),
        )

    async def _answer(request: Request) -> ChatAnswer:
        chat_request = await parse_chat_request(request, settings)
        history = [Turn(role=t.role, content=t.content) for t in chat_request.history]
        check_shared_quota(quota)
        # The service makes blocking calls (Gemini, ChromaDB): run it in a thread.
        try:
            return await run_in_threadpool(
                service.answer, chat_request.question.strip(), history
            )
        except AnswerBusy as error:
            raise RequestRejected(
                503,
                "service_busy",
                BUSY_MESSAGE,
                headers={"Retry-After": str(max(1, error.retry_after))},
            ) from None
        except AnswerTimeout:
            raise RequestRejected(
                504,
                "upstream_timeout",
                "The assistant took too long to answer. Please try again.",
            ) from None
        except AnswerFailed:
            raise RequestRejected(
                502,
                "upstream_error",
                "The assistant could not answer right now. Please try again.",
            ) from None

    return router


def log_request(
    request: Request,
    started: float,
    http_status: int,
    *,
    result: ChatAnswer | None = None,
    code: str | None = None,
    kind: Exception | None = None,
) -> None:
    """Write the metadata line. Only fixed field names, numbers, codes, and IDs."""
    fields: dict[str, object] = {
        "request_id": request_id_of(request),
        "endpoint": "POST /api/chat",
        "status": result.status if result else "error",
        "http": http_status,
        "latency_ms": round((time.perf_counter() - started) * 1000),
    }
    if code:
        fields["code"] = code
    if kind is not None:
        fields["type"] = type(kind).__name__
    trace = result.trace if result and result.trace else None
    if trace is not None:
        fields.update(_trace_fields(trace))
    logger.info(" ".join(f"{key}={value}" for key, value in fields.items()))


def _trace_fields(trace: AnswerTrace) -> dict[str, object]:
    fields: dict[str, object] = {
        "chunks_retrieved": trace.chunks_retrieved,
        "chunks_used": trace.chunks_used,
        "doc_ids": ",".join(trace.doc_ids) or "-",
    }
    for name in ("prompt_tokens", "output_tokens", "thinking_tokens"):
        value = getattr(trace, name)
        if value is not None:
            fields[name] = value
    return fields
