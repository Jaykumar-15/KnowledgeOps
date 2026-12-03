"""Builds the FastAPI app (ARCHITECTURE §5, API_SPEC §1).

``create_app`` takes the settings, so tests can build an app without the real
``.env``. ``app.main`` builds the app the server runs.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health
from app.api.chat import chat_router
from app.api.rate_limit import RateLimiter, SharedQuota
from app.core.config import Settings
from app.core.errors import add_error_handlers
from app.core.request_id import REQUEST_ID_HEADER, RequestIdMiddleware
from app.services.chat import ChatService


def create_app(
    settings: Settings,
    chat_service: ChatService | None = None,
    rate_limiter: RateLimiter | None = None,
    shared_quota: SharedQuota | None = None,
) -> FastAPI:
    # The interactive docs and OpenAPI schema are off: /docs loads scripts from a
    # CDN (RULES §6, Third parties), and the API contract lives in API_SPEC.md.
    app = FastAPI(
        title="KnowledgeOps API", docs_url=None, redoc_url=None, openapi_url=None
    )
    app.include_router(health.router, prefix="/api")
    # POST /api/chat exists only with a chat service (app.main builds the real one;
    # tests pass fakes). The limits are made from settings unless given.
    if chat_service is not None:
        app.include_router(
            chat_router(chat_service, settings, rate_limiter, shared_quota),
            prefix="/api",
        )
    add_error_handlers(app)

    # Added first, so it runs inside the request-ID middleware: CORS responses,
    # including preflight answers, get an X-Request-ID too.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
        expose_headers=[REQUEST_ID_HEADER, "Retry-After"],
    )
    app.add_middleware(RequestIdMiddleware)
    return app
