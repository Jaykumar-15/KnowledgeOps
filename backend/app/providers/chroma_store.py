"""ChromaDB vector store provider (T-029, D-002, DESIGN §3–§4).

The only module that imports ``chromadb`` (RULES §5). It stores chunk vectors with
their metadata (ARCHITECTURE §3) and runs similarity searches.

- **Cosine distance:** the collection is created with
  ``configuration={"hnsw": {"space": "cosine"}}``; similarity = 1 − distance. The
  distance function can't be changed after creation.
- **Safety check:** the collection metadata records the embedding model, dimension,
  and chunking version. If they differ from the current configuration, opening the
  store fails, so vectors from different setups are never mixed (DESIGN §3).
- **No embedding function:** vectors always come from the Gemini provider, so the
  collection is opened with ``embedding_function=None`` (Chroma would otherwise use
  its own default model).

Errors never contain chunk text or question text (RULES R5).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

import chromadb
from chromadb.api.models.Collection import Collection
from chromadb.api.types import Where
from chromadb.errors import ChromaError
from pydantic import BaseModel, ValidationError

# Keys stored in the collection metadata for the safety check.
_SAFETY_KEYS = ("embedding_model", "embedding_dim", "chunking_version")


class VectorStoreError(Exception):
    """A vector store operation failed. The message never contains text content."""


class CollectionMismatchError(VectorStoreError):
    """The stored collection was built with a different configuration."""


class CollectionSettings(BaseModel):
    """What the stored vectors were made with (DESIGN §3, collection safety check)."""

    embedding_model: str
    embedding_dim: int
    chunking_version: int


class StoredChunk(BaseModel):
    """One chunk as stored in the vector store (ARCHITECTURE §3 metadata schema)."""

    chunk_id: str
    doc_id: str
    chunk_index: int
    title: str
    heading: str
    source_url: str
    category: str
    access_level: str
    content_hash: str
    chunking_version: int
    ingested_at: str  # ISO 8601
    text: str


class SearchHit(BaseModel):
    chunk: StoredChunk
    similarity: float  # cosine similarity: 1 - cosine distance


def check_collection_settings(
    stored: Mapping[str, object] | None, expected: CollectionSettings
) -> None:
    """Raise ``CollectionMismatchError`` if the stored settings differ."""
    stored = stored or {}
    wanted = expected.model_dump()
    different = [key for key in _SAFETY_KEYS if stored.get(key) != wanted[key]]
    if different:
        details = ", ".join(
            f"{key}: stored {stored.get(key)!r}, configured {wanted[key]!r}"
            for key in different
        )
        raise CollectionMismatchError(
            f"vector store collection does not match the configuration ({details}); "
            "re-run ingestion to rebuild it"
        )


def _as_embeddings(vectors: Sequence[Sequence[float]]) -> list[Sequence[float]]:
    # chromadb's type hints want list[Sequence[float]], not list[list[float]].
    return [list(vector) for vector in vectors]


class ChromaStore:
    def __init__(self, collection: Collection, settings: CollectionSettings) -> None:
        self._collection = collection
        self.settings = settings

    @classmethod
    def open(cls, path: Path, name: str, settings: CollectionSettings) -> ChromaStore:
        """Open (or create) the collection and run the safety check."""
        try:
            client = chromadb.PersistentClient(path=str(path))
            collection = client.get_or_create_collection(
                name,
                configuration={"hnsw": {"space": "cosine"}},
                metadata=settings.model_dump(),  # ignored if it already exists
                embedding_function=None,
            )
        except ChromaError as error:
            raise VectorStoreError(
                f"could not open vector store collection {name!r}: "
                f"{type(error).__name__}"
            ) from error
        check_collection_settings(collection.metadata, settings)
        return cls(collection, settings)

    @staticmethod
    def delete_collection(path: Path, name: str) -> None:
        """Delete the whole collection (used to rebuild after a mismatch)."""
        client = chromadb.PersistentClient(path=str(path))
        if name in {c.name for c in client.list_collections()}:
            client.delete_collection(name)

    def count(self) -> int:
        return self._collection.count()

    def document_hashes(self) -> dict[str, str]:
        """``doc_id`` → ``content_hash`` for every stored document."""
        result = self._collection.get(include=["metadatas"])
        hashes: dict[str, str] = {}
        for metadata in result["metadatas"] or []:
            hashes[str(metadata["doc_id"])] = str(metadata["content_hash"])
        return hashes

    def replace_document(
        self,
        doc_id: str,
        chunks: Sequence[StoredChunk],
        vectors: Sequence[Sequence[float]],
    ) -> None:
        """Replace all chunks of one document (old chunks are removed first)."""
        if len(chunks) != len(vectors):
            raise VectorStoreError(
                f"{doc_id}: {len(chunks)} chunks but {len(vectors)} vectors"
            )
        for chunk, vector in zip(chunks, vectors, strict=True):
            if chunk.doc_id != doc_id:
                raise VectorStoreError(f"{chunk.chunk_id} does not belong to {doc_id}")
            if chunk.chunking_version != self.settings.chunking_version:
                raise VectorStoreError(f"{chunk.chunk_id}: wrong chunking version")
            if len(vector) != self.settings.embedding_dim:
                raise VectorStoreError(
                    f"{chunk.chunk_id}: expected {self.settings.embedding_dim} "
                    f"dimensions, got {len(vector)}"
                )
        if len({chunk.chunk_id for chunk in chunks}) != len(chunks):
            raise VectorStoreError(f"{doc_id}: duplicate chunk IDs")
        self.delete_documents([doc_id])
        if not chunks:
            return
        self._collection.add(
            ids=[chunk.chunk_id for chunk in chunks],
            embeddings=_as_embeddings(vectors),
            documents=[chunk.text for chunk in chunks],
            metadatas=[chunk.model_dump(exclude={"text"}) for chunk in chunks],
        )

    def delete_documents(self, doc_ids: Sequence[str]) -> None:
        if doc_ids:
            values: list[str | int | float | bool] = list(doc_ids)
            in_ids: dict[Literal["$in", "$nin"], list[str | int | float | bool]] = {
                "$in": values
            }
            where: Where = {"doc_id": in_ids}
            self._collection.delete(where=where)

    def search(
        self, vector: Sequence[float], *, top_k: int, access_level: str
    ) -> list[SearchHit]:
        """Most similar chunks first, only those with the given ``access_level``."""
        if len(vector) != self.settings.embedding_dim:
            raise VectorStoreError(
                f"query vector: expected {self.settings.embedding_dim} dimensions, "
                f"got {len(vector)}"
            )
        result = self._collection.query(
            query_embeddings=_as_embeddings([vector]),
            n_results=top_k,
            where={"access_level": access_level},
            include=["documents", "metadatas", "distances"],
        )
        ids = result["ids"][0]
        documents = (result["documents"] or [[]])[0]
        metadatas = (result["metadatas"] or [[]])[0]
        distances = (result["distances"] or [[]])[0]
        return [
            SearchHit(chunk=_stored_chunk(chunk_id, text, metadata), similarity=1 - d)
            for chunk_id, text, metadata, d in zip(
                ids, documents, metadatas, distances, strict=True
            )
        ]

    def document_chunks(
        self, doc_ids: Sequence[str], *, access_level: str
    ) -> list[StoredChunk]:
        """Every chunk of these documents with the given ``access_level``, in
        document and chunk order (whole documents in the context, D-039)."""
        if not doc_ids:
            return []
        values: list[str | int | float | bool] = list(doc_ids)
        in_ids: dict[Literal["$in", "$nin"], list[str | int | float | bool]] = {
            "$in": values
        }
        where: Where = {"$and": [{"doc_id": in_ids}, {"access_level": access_level}]}
        result = self._collection.get(where=where, include=["documents", "metadatas"])
        chunks = [
            _stored_chunk(chunk_id, text, metadata)
            for chunk_id, text, metadata in zip(
                result["ids"],
                result["documents"] or [],
                result["metadatas"] or [],
                strict=True,
            )
        ]
        return sorted(chunks, key=lambda chunk: (chunk.doc_id, chunk.chunk_index))


def _stored_chunk(chunk_id: str, text: str, metadata: Mapping[str, Any]) -> StoredChunk:
    try:
        return StoredChunk.model_validate({**metadata, "text": text})
    except ValidationError as error:
        raise VectorStoreError(
            f"{chunk_id}: stored metadata is invalid ({error.error_count()} errors)"
        ) from error
