"""Server entry point: ``uv run uvicorn app.main:app`` (DEVELOPMENT §3).

The server refuses to start with an incomplete setup (no relevance threshold, no
API key, an empty or mismatched collection) and prints one clear line instead of
a traceback (T-040).
"""

from fastapi import FastAPI
from pydantic import ValidationError

from app.api.app import create_app
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.services.rag import SetupError, build_rag_service


def build_app() -> FastAPI:
    configure_logging()
    try:
        settings = get_settings()
    except ValidationError as error:
        # Field names and messages only: setting values (the API key) never print.
        problems = "; ".join(
            f"{'.'.join(str(part) for part in item['loc']).upper()}: {item['msg']}"
            for item in error.errors(include_input=False, include_url=False)
        )
        raise SystemExit(f"KnowledgeOps API cannot start: {problems}") from None
    try:
        service = build_rag_service(settings)
    except SetupError as error:
        raise SystemExit(f"KnowledgeOps API cannot start: {error}") from None
    return create_app(settings, chat_service=service)


app = build_app()
