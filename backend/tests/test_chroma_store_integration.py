"""Integration tests: real ChromaDB in a temporary folder (T-029, TEST_PLAN §2).

Run from backend/ with:
    uv run pytest -m integration
No network calls: vectors are made up, Gemini is not used.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.providers.chroma_store import (
    ChromaStore,
    CollectionMismatchError,
    CollectionSettings,
    StoredChunk,
)

pytestmark = pytest.mark.integration

NAME = "sample_collection"
SETTINGS = CollectionSettings(
    embedding_model="sample-embedding-model", embedding_dim=3, chunking_version=1
)


def chunk(doc_id: str, index: int, *, access_level: str = "public") -> StoredChunk:
    return StoredChunk(
        chunk_id=f"{doc_id}-{index}",
        doc_id=doc_id,
        chunk_index=index,
        title=f"Sample {doc_id}",
        heading=f"Sample {doc_id}",
        source_url=f"https://example.test/{doc_id}",
        category="sample",
        access_level=access_level,
        content_hash=f"hash-{doc_id}",
        chunking_version=1,
        ingested_at="2026-11-25T00:00:00+00:00",
        text=f"Sample text for {doc_id}, part {index}.",
    )


def test_store_round_trip_and_reopen(tmp_path: Path) -> None:
    store = ChromaStore.open(tmp_path, NAME, SETTINGS)
    store.replace_document(
        "kb-1", [chunk("kb-1", 0), chunk("kb-1", 1)], [[1, 0, 0]] * 2
    )
    store.replace_document("kb-2", [chunk("kb-2", 0)], [[0, 1, 0]])
    store.replace_document(
        "kb-3", [chunk("kb-3", 0, access_level="restricted")], [[1, 0, 0]]
    )

    reopened = ChromaStore.open(tmp_path, NAME, SETTINGS)  # data persists on disk
    assert reopened.count() == 4
    assert reopened.document_hashes() == {
        "kb-1": "hash-kb-1",
        "kb-2": "hash-kb-2",
        "kb-3": "hash-kb-3",
    }

    hits = reopened.search([1, 0.1, 0], top_k=5, access_level="public")
    assert [hit.chunk.doc_id for hit in hits] == ["kb-1", "kb-1", "kb-2"]
    assert hits[0].similarity == pytest.approx(0.995, abs=0.001)  # cosine
    assert hits[0].chunk.text.startswith("Sample text for kb-1")


def test_document_chunks_are_whole_documents_in_order(tmp_path: Path) -> None:
    store = ChromaStore.open(tmp_path, NAME, SETTINGS)
    store.replace_document(
        "kb-1", [chunk("kb-1", 2), chunk("kb-1", 0), chunk("kb-1", 1)], [[1, 0, 0]] * 3
    )
    store.replace_document("kb-2", [chunk("kb-2", 0)], [[0, 1, 0]])
    store.replace_document(
        "kb-3", [chunk("kb-3", 0, access_level="restricted")], [[1, 0, 0]]
    )
    chunks = store.document_chunks(["kb-1", "kb-3"], access_level="public")
    assert [c.chunk_id for c in chunks] == ["kb-1-0", "kb-1-1", "kb-1-2"]
    assert store.document_chunks([], access_level="public") == []


def test_replace_and_delete(tmp_path: Path) -> None:
    store = ChromaStore.open(tmp_path, NAME, SETTINGS)
    store.replace_document(
        "kb-1", [chunk("kb-1", i) for i in range(3)], [[1, 0, 0]] * 3
    )
    store.replace_document("kb-1", [chunk("kb-1", 0)], [[0, 0, 1]])
    assert store.count() == 1

    store.replace_document("kb-2", [chunk("kb-2", 0)], [[0, 1, 0]])
    store.delete_documents(["kb-1"])
    assert store.document_hashes() == {"kb-2": "hash-kb-2"}


def test_mismatched_collection_is_refused_until_rebuilt(tmp_path: Path) -> None:
    ChromaStore.open(tmp_path, NAME, SETTINGS)
    other = SETTINGS.model_copy(update={"embedding_dim": 4})

    with pytest.raises(CollectionMismatchError, match="embedding_dim"):
        ChromaStore.open(tmp_path, NAME, other)

    ChromaStore.delete_collection(tmp_path, NAME)
    rebuilt = ChromaStore.open(tmp_path, NAME, other)
    assert rebuilt.count() == 0
    ChromaStore.delete_collection(tmp_path, "missing_collection")  # no error
