"""Server entry point: ``uv run uvicorn app.main:app`` (DEVELOPMENT §4)."""

from app.api.app import create_app
from app.core.config import get_settings

app = create_app(get_settings())
