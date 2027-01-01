# KnowledgeOps API image for Railway (T-076, D-047, D-051). Build from the repo root:
#   docker buildx build --platform linux/amd64 -f backend/Dockerfile -t knowledgeops-api .
# The root .dockerignore lets in only the backend code, the lock files, and the
# ingested vector store (chroma_db, git-ignored, R4): never .env, data/, or tests.
# No settings or secrets are baked in; they come from the host's environment.
# Base images are pinned by digest (multi-platform index); the comment gives the tag.

FROM ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 AS uv

# --- Build: install the locked dependencies into a virtual environment ---------
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=/usr/local/bin/python3.12
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --locked --no-dev

# --- Run: the venv, the code, and the vector store, as a non-root user ---------
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
ENV PATH=/app/backend/.venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY --from=build /app/backend/.venv ./.venv
COPY backend/app ./app
# ChromaDB writes to its SQLite file, so the store belongs to the app user. The
# server refuses to start if the store is empty or doesn't match the settings
# (DESIGN §3).
COPY --chown=app:app chroma_db /app/chroma_db
USER app
EXPOSE 8000
# One worker: the rate limits are in memory (DEVELOPMENT §3, T-074). Railway sets PORT.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"${PORT:-8000}\" --workers 1 --no-proxy-headers"]
