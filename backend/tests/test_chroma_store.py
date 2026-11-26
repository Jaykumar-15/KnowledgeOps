"""Tests for the ChromaDB vector store provider (T-029). Fake collection: offline."""

from __future__ import annotations

import math
from typing import Any, cast

import pytest
from chromadb.api.models.Collection import Collection

from app.providers.chroma_store import (
    ChromaStore,
    CollectionMismatchError,
    CollectionSettings,
    StoredChunk,
    VectorStoreError,
    check_collection_settings,
)

SETTINGS = CollectionSettings(
    embedding_model="sample-embedding-model", embedding_dim=3, chunking_version=1
)
CHUNK_TEXT = "Sample chunk text that must never appear in errors."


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
        text=CHUNK_TEXT,
    )


class FakeCollection:
    """In-memory stand-in for the parts of a Chroma collection the store uses."""

    def __init__(self) -> None:
        self.records: dict[str, tuple[list[float], str, dict[str, Any]]] = {}

    def count(self) -> int:
        return len(self.records)

    def add(
        self,
        *,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> None:
        for i, chunk_id in enumerate(ids):
            assert chunk_id not in self.records
            self.records[chunk_id] = (embeddings[i], documents[i], metadatas[i])

    def get(self, *, include: list[str]) -> dict[str, Any]:
        assert include == ["metadatas"]
        return {
            "ids": list(self.records),
            "metadatas": [meta for _, _, meta in self.records.values()],
        }

    def delete(self, *, where: dict[str, Any]) -> None:
        doc_ids = set(where["doc_id"]["$in"])
        for chunk_id in [
            k for k, v in self.records.items() if v[2]["doc_id"] in doc_ids
        ]:
            del self.records[chunk_id]

    def query(
        self,
        *,
        query_embeddings: list[list[float]],
        n_results: int,
        where: dict[str, Any],
        include: list[str],
    ) -> dict[str, Any]:
        query = query_embeddings[0]
        rows = []
        for chunk_id, (vector, text, meta) in self.records.items():
            if meta["access_level"] != where["access_level"]:
                continue
            cosine = sum(a * b for a, b in zip(query, vector, strict=True)) / (
                math.hypot(*query) * math.hypot(*vector)
            )
            rows.append((1.0 - cosine, chunk_id, text, meta))
        rows.sort()
        rows = rows[:n_results]
        return {
            "ids": [[r[1] for r in rows]],
            "documents": [[r[2] for r in rows]],
            "metadatas": [[r[3] for r in rows]],
            "distances": [[r[0] for r in rows]],
        }


def make_store() -> tuple[ChromaStore, FakeCollection]:
    fake = FakeCollection()
    return ChromaStore(cast(Collection, fake), SETTINGS), fake


# --- Safety check -----------------------------------------------------------------


def test_matching_settings_pass() -> None:
    check_collection_settings(SETTINGS.model_dump(), SETTINGS)


@pytest.mark.parametrize(
    "key, value",
    [
        ("embedding_model", "other-model"),
        ("embedding_dim", 768),
        ("chunking_version", 2),
    ],
)
def test_different_settings_are_refused(key: str, value: object) -> None:
    stored = {**SETTINGS.model_dump(), key: value}
    with pytest.raises(CollectionMismatchError, match=key):
        check_collection_settings(stored, SETTINGS)


def test_missing_settings_are_refused() -> None:
    with pytest.raises(CollectionMismatchError):
        check_collection_settings(None, SETTINGS)


# --- Writing ------------------------------------------------------------------------


def test_replace_document_stores_chunks_and_metadata() -> None:
    store, fake = make_store()
    store.replace_document(
        "kb-1", [chunk("kb-1", 0), chunk("kb-1", 1)], [[1, 0, 0]] * 2
    )

    assert store.count() == 2
    vector, text, meta = fake.records["kb-1-0"]
    assert text == CHUNK_TEXT
    assert "text" not in meta  # text is stored as the document, not as metadata
    assert meta["source_url"] == "https://example.test/kb-1"
    assert store.document_hashes() == {"kb-1": "hash-kb-1"}


def test_replace_document_removes_old_chunks() -> None:
    store, fake = make_store()
    store.replace_document(
        "kb-1", [chunk("kb-1", i) for i in range(3)], [[1, 0, 0]] * 3
    )
    store.replace_document("kb-1", [chunk("kb-1", 0)], [[0, 1, 0]])

    assert sorted(fake.records) == ["kb-1-0"]  # no stale kb-1-1, kb-1-2
    assert fake.records["kb-1-0"][0] == [0, 1, 0]


def test_delete_documents_leaves_others() -> None:
    store, _ = make_store()
    store.replace_document("kb-1", [chunk("kb-1", 0)], [[1, 0, 0]])
    store.replace_document("kb-2", [chunk("kb-2", 0)], [[0, 1, 0]])
    store.delete_documents(["kb-1"])

    assert store.document_hashes() == {"kb-2": "hash-kb-2"}
    store.delete_documents([])  # no-op
    assert store.count() == 1


@pytest.mark.parametrize(
    "chunks, vectors, message",
    [
        ([chunk("kb-1", 0)], [], "1 chunks but 0 vectors"),
        ([chunk("kb-2", 0)], [[1, 0, 0]], "does not belong"),
        ([chunk("kb-1", 0)], [[1, 0]], "expected 3 dimensions"),
        ([chunk("kb-1", 0), chunk("kb-1", 0)], [[1, 0, 0]] * 2, "duplicate"),
    ],
)
def test_replace_document_rejects_bad_input(
    chunks: list[StoredChunk], vectors: list[list[float]], message: str
) -> None:
    store, fake = make_store()
    with pytest.raises(VectorStoreError, match=message) as error:
        store.replace_document("kb-1", chunks, vectors)
    assert CHUNK_TEXT not in str(error.value)
    assert fake.records == {}


def test_replace_document_rejects_other_chunking_version() -> None:
    store, _ = make_store()
    old = chunk("kb-1", 0).model_copy(update={"chunking_version": 2})
    with pytest.raises(VectorStoreError, match="chunking version"):
        store.replace_document("kb-1", [old], [[1, 0, 0]])


# --- Search -------------------------------------------------------------------------


def test_search_returns_most_similar_first_with_similarity() -> None:
    store, _ = make_store()
    store.replace_document("kb-1", [chunk("kb-1", 0)], [[1, 0, 0]])
    store.replace_document("kb-2", [chunk("kb-2", 0)], [[0, 1, 0]])

    hits = store.search([1, 0.1, 0], top_k=5, access_level="public")

    assert [hit.chunk.chunk_id for hit in hits] == ["kb-1-0", "kb-2-0"]
    assert hits[0].similarity == pytest.approx(0.995, abs=0.001)
    assert hits[0].chunk.text == CHUNK_TEXT
    assert hits[0].similarity > hits[1].similarity


def test_search_filters_by_access_level_and_top_k() -> None:
    store, _ = make_store()
    store.replace_document("kb-1", [chunk("kb-1", 0)], [[1, 0, 0]])
    store.replace_document(
        "kb-2", [chunk("kb-2", 0, access_level="restricted")], [[1, 0, 0]]
    )
    store.replace_document("kb-3", [chunk("kb-3", 0)], [[0, 1, 0]])

    hits = store.search([1, 0, 0], top_k=1, access_level="public")

    assert [hit.chunk.chunk_id for hit in hits] == ["kb-1-0"]


def test_search_rejects_wrong_dimension() -> None:
    store, _ = make_store()
    with pytest.raises(VectorStoreError, match="expected 3 dimensions"):
        store.search([1, 0], top_k=5, access_level="public")


def test_search_reports_invalid_metadata_without_text() -> None:
    store, fake = make_store()
    store.replace_document("kb-1", [chunk("kb-1", 0)], [[1, 0, 0]])
    del fake.records["kb-1-0"][2]["title"]

    with pytest.raises(VectorStoreError, match="metadata is invalid") as error:
        store.search([1, 0, 0], top_k=5, access_level="public")
    assert CHUNK_TEXT not in str(error.value)
