"""Ingestion: embed reviewed chunks and store them (T-032, ARCHITECTURE §3).

Reads ``chunks.jsonl`` (written by ``app.chunk`` from PII-reviewed documents) and
brings the vector store in line with it, one document at a time:

- **skipped:** the stored ``content_hash`` is unchanged, so nothing is embedded;
- **added:** a new document is embedded and stored;
- **updated:** a changed document is re-embedded and its chunks are replaced;
- **removed:** a stored document no longer in the file is deleted.

Each document is stored as soon as it is embedded, so a run that stops halfway
(for example, at the free-tier quota) can simply be run again: finished documents
are skipped. The chunking version is checked for the whole collection by the store's
safety check (DESIGN §3).

Errors never contain chunk text (RULES R5).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import fields
from datetime import datetime
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from app.providers.chroma_store import StoredChunk
from app.services.chunker import Chunk


class IngestError(Exception):
    """The chunks can't be ingested. The message never contains chunk text."""


class DocumentEmbedder(Protocol):
    def embed_documents(self, items: Sequence[tuple[str, str]]) -> list[list[float]]:
        """One vector per ``(title, text)`` pair, in order."""
        ...


class DocumentStore(Protocol):
    def document_hashes(self) -> dict[str, str]: ...

    def replace_document(
        self,
        doc_id: str,
        chunks: Sequence[StoredChunk],
        vectors: Sequence[Sequence[float]],
    ) -> None: ...

    def delete_documents(self, doc_ids: Sequence[str]) -> None: ...


class IngestReport(BaseModel):
    added: list[str] = []
    updated: list[str] = []
    skipped: list[str] = []
    removed: list[str] = []
    chunks_embedded: int = 0


_CHUNK_FIELDS = {field.name for field in fields(Chunk)}


def load_chunks(path: Path, chunking_version: int) -> list[Chunk]:
    """Read ``chunks.jsonl``; stop on a malformed line or a wrong chunking version."""
    if not path.exists():
        raise IngestError(f"{path} not found: run `python -m app.chunk` first")
    chunks: list[Chunk] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if set(row) != _CHUNK_FIELDS:
                raise ValueError("unexpected fields")
            chunk = Chunk(**row)
        except (ValueError, TypeError) as error:
            raise IngestError(
                f"{path.name} line {number}: not a valid chunk ({type(error).__name__})"
            ) from error
        if chunk.chunking_version != chunking_version:
            raise IngestError(
                f"{path.name} line {number}: chunking_version "
                f"{chunk.chunking_version}, expected {chunking_version}: "
                "re-run `python -m app.chunk`"
            )
        chunks.append(chunk)
    return chunks


def group_by_document(chunks: Sequence[Chunk]) -> dict[str, list[Chunk]]:
    """Chunks per ``doc_id``, in chunk order. Stops on duplicate chunk IDs or a
    document whose chunks disagree on ``content_hash``."""
    seen: set[str] = set()
    documents: dict[str, list[Chunk]] = {}
    for chunk in chunks:
        if chunk.chunk_id in seen:
            raise IngestError(f"duplicate chunk ID {chunk.chunk_id}")
        seen.add(chunk.chunk_id)
        documents.setdefault(chunk.doc_id, []).append(chunk)
    for doc_id, doc_chunks in documents.items():
        if len({chunk.content_hash for chunk in doc_chunks}) != 1:
            raise IngestError(f"{doc_id}: chunks have different content hashes")
        doc_chunks.sort(key=lambda chunk: chunk.chunk_index)
    return documents


def plan(documents: dict[str, list[Chunk]], stored: dict[str, str]) -> IngestReport:
    """What a run would do, without embedding or storing anything."""
    report = IngestReport()
    for doc_id in sorted(documents):
        stored_hash = stored.get(doc_id)
        if stored_hash is None:
            report.added.append(doc_id)
        elif stored_hash != documents[doc_id][0].content_hash:
            report.updated.append(doc_id)
        else:
            report.skipped.append(doc_id)
    report.removed = sorted(set(stored) - set(documents))
    report.chunks_embedded = sum(
        len(documents[doc_id]) for doc_id in report.added + report.updated
    )
    return report


def _groups(
    doc_ids: Sequence[str], documents: dict[str, list[Chunk]], batch_size: int
) -> list[list[str]]:
    """Whole documents packed into groups of about ``batch_size`` chunks, so small
    documents share one embedding request (a long document gets a group of its
    own and the embedder splits it into batches)."""
    groups: list[list[str]] = []
    current: list[str] = []
    size = 0
    for doc_id in doc_ids:
        count = len(documents[doc_id])
        if current and size + count > batch_size:
            groups.append(current)
            current, size = [], 0
        current.append(doc_id)
        size += count
    if current:
        groups.append(current)
    return groups


def ingest(
    documents: dict[str, list[Chunk]],
    store: DocumentStore,
    embedder: DocumentEmbedder,
    *,
    now: datetime,
    batch_size: int,
) -> IngestReport:
    """Bring the store in line with ``documents``. Returns what was done.

    Each group of documents is stored right after it is embedded, so a stopped
    run keeps the finished groups and can be resumed.
    """
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    report = plan(documents, store.document_hashes())
    ingested_at = now.isoformat(timespec="seconds")
    for group in _groups(report.added + report.updated, documents, batch_size):
        group_chunks = [chunk for doc_id in group for chunk in documents[doc_id]]
        vectors = embedder.embed_documents(
            [(chunk.title, chunk.text) for chunk in group_chunks]
        )
        if len(vectors) != len(group_chunks):
            raise IngestError(
                f"expected {len(group_chunks)} vectors, got {len(vectors)}"
            )
        position = 0
        for doc_id in group:
            doc_chunks = documents[doc_id]
            stored_chunks = [
                StoredChunk(
                    **{name: getattr(chunk, name) for name in _CHUNK_FIELDS},
                    ingested_at=ingested_at,
                )
                for chunk in doc_chunks
            ]
            doc_vectors = vectors[position : position + len(doc_chunks)]
            position += len(doc_chunks)
            store.replace_document(doc_id, stored_chunks, doc_vectors)
    store.delete_documents(report.removed)
    return report
