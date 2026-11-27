"""Opens the vector store with the current settings (shared by the API server and
the ``ingest`` and ``measure_relevance`` commands).

The collection safety check (DESIGN §3) runs on open: a collection built with a
different embedding model, dimension, or chunking version raises
``CollectionMismatchError``.
"""

from __future__ import annotations

from app.core.config import Settings
from app.providers.chroma_store import ChromaStore, CollectionSettings
from app.services.chunker import CHUNKING_VERSION


def open_store(settings: Settings) -> ChromaStore:
    return ChromaStore.open(
        settings.chroma_path,
        settings.chroma_collection,
        CollectionSettings(
            embedding_model=settings.gemini_embedding_model,
            embedding_dim=settings.gemini_embedding_dim,
            chunking_version=CHUNKING_VERSION,
        ),
    )
