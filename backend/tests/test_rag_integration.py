"""Integration tests: the chat route and startup checks with a real ChromaDB in a
temporary folder (T-040). Gemini is still faked: no network calls.

Run from backend/ with:
    uv run pytest -m integration
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from app.api.app import create_app
from app.core.config import Settings
from app.providers.chroma_store import ChromaStore, CollectionSettings, StoredChunk
from app.providers.gemini_chat import Generation
from app.services.chunker import CHUNKING_VERSION
from app.services.rag import RagService, SetupError, build_rag_service
from app.services.stores import open_store

pytestmark = pytest.mark.integration

DIM = 3


class OfflineSettings(Settings):
    model_config = SettingsConfigDict(
        env_file=None, extra="ignore", env_ignore_empty=True
    )


def settings_for(path: Path, **overrides: object) -> OfflineSettings:
    values: dict[str, object] = {
        "gemini_api_key": SecretStr("fake-key"),
        "gemini_embedding_model": "sample-embedding-model",
        "gemini_embedding_dim": 128,
        "rag_min_relevance": 0.65,
        "chroma_persist_dir": path,
        "chroma_collection": "sample_collection",
    }
    values.update(overrides)
    return OfflineSettings(**values)  # type: ignore[arg-type]


def stored(doc_id: str, access_level: str = "public") -> StoredChunk:
    return StoredChunk(
        chunk_id=f"{doc_id}-0",
        doc_id=doc_id,
        chunk_index=0,
        title=f"Guide {doc_id}",
        heading=f"Guide {doc_id}",
        source_url=f"https://example.invalid/{doc_id}",
        category="sample",
        access_level=access_level,
        content_hash="h",
        chunking_version=CHUNKING_VERSION,
        ingested_at="2026-11-27T00:00:00+00:00",
        text=f"Guide {doc_id}\n\nSample steps for {doc_id}.",
    )


# --- Startup checks ------------------------------------------------------------


def test_empty_collection_refuses_to_start(tmp_path: Path) -> None:
    with pytest.raises(SetupError, match="is empty; run"):
        build_rag_service(settings_for(tmp_path))


def test_mismatched_collection_refuses_to_start(tmp_path: Path) -> None:
    settings = settings_for(tmp_path)
    open_store(settings)  # created with dimension 128
    with pytest.raises(SetupError, match="DEVELOPMENT §6"):
        build_rag_service(settings_for(tmp_path, gemini_embedding_dim=256))


def test_complete_setup_builds_the_service(tmp_path: Path) -> None:
    settings = settings_for(tmp_path)
    store = open_store(settings)
    store.replace_document("kb-1", [stored("kb-1")], [[0.1] * 128])
    service = build_rag_service(settings)
    assert service.min_relevance == 0.65 and service.top_k == 5
    assert service.doc_max_chars == 8000 and service.context_max_chars == 24000


# --- A full request through the route ------------------------------------------


class FakeEmbedder:
    def embed_query(self, query: str, budget: float | None = None) -> list[float]:
        return [1.0, 0.0, 0.0]


class FakeGenerator:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def generate(
        self, system_instruction: str, user_content: str, budget: float | None = None
    ) -> Generation:
        self.prompts.append(user_content)
        return Generation(text="Follow the steps [1].")


def test_chat_route_with_real_store(tmp_path: Path) -> None:
    store = ChromaStore.open(
        tmp_path,
        "sample_collection",
        CollectionSettings(
            embedding_model="m", embedding_dim=DIM, chunking_version=CHUNKING_VERSION
        ),
    )
    store.replace_document("kb-1", [stored("kb-1")], [[1.0, 0.0, 0.0]])
    store.replace_document(
        "kb-2", [stored("kb-2", access_level="restricted")], [[1.0, 0.0, 0.0]]
    )
    store.replace_document("kb-3", [stored("kb-3")], [[0.0, 1.0, 0.0]])  # unrelated
    generator = FakeGenerator()
    service = RagService(
        embedder=FakeEmbedder(),
        store=store,
        generator=generator,
        top_k=5,
        min_relevance=0.65,
    )
    client = TestClient(create_app(settings_for(tmp_path), chat_service=service))

    response = client.post("/api/chat", json={"question": "How do I do it?"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "answered"
    assert body["answer"] == "Follow the steps [1]."
    assert body["sources"] == [
        {"title": "Guide kb-1", "url": "https://example.invalid/kb-1"}
    ]
    prompt = generator.prompts[0]
    assert "kb-2" not in prompt  # restricted: filtered inside the query
    assert "kb-3" not in prompt  # below the threshold


def test_chat_route_not_found_with_real_store(tmp_path: Path) -> None:
    store = ChromaStore.open(
        tmp_path,
        "sample_collection",
        CollectionSettings(
            embedding_model="m", embedding_dim=DIM, chunking_version=CHUNKING_VERSION
        ),
    )
    store.replace_document("kb-3", [stored("kb-3")], [[0.0, 1.0, 0.0]])
    generator = FakeGenerator()
    service = RagService(
        embedder=FakeEmbedder(),
        store=store,
        generator=generator,
        top_k=5,
        min_relevance=0.65,
    )
    url = "https://example.invalid/support"
    client = TestClient(
        create_app(settings_for(tmp_path, support_url=url), chat_service=service)
    )
    body = client.post("/api/chat", json={"question": "Weather?"}).json()
    assert body["status"] == "not_found"
    assert body["support_url"] == url
    assert generator.prompts == []
