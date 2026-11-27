"""Builds the FastAPI app (ARCHITECTURE §5, API_SPEC §1).

``create_app`` takes the settings, so tests can build an app without the real
``.env``. ``app.main`` builds the app the server runs.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health
from app.core.config import Settings
from app.core.errors import add_error_handlers
from app.core.request_id import REQUEST_ID_HEADER, RequestIdMiddleware


def create_app(settings: Settings) -> FastAPI:
    # The interactive docs and OpenAPI schema are off: /docs loads scripts from a
    # CDN (RULES §6, Third parties), and the API contract lives in API_SPEC.md.
    app = FastAPI(
        title="KnowledgeOps API", docs_url=None, redoc_url=None, openapi_url=None
    )
    app.include_router(health.router, prefix="/api")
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
