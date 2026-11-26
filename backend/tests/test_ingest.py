"""Tests for ingestion (T-032). Fake embedder and fake store: offline."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.ingest import check_reviews
from app.providers.chroma_store import StoredChunk
from app.providers.gemini_embeddings import EmbeddingError
from app.services.chunker import Chunk
from app.services.ingest import (
    IngestError,
    group_by_document,
    ingest,
    load_chunks,
    plan,
)

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)
CHUNK_TEXT = "Sample chunk text that must never appear in errors."


def chunk(doc_id: str, index: int, content_hash: str = "") -> Chunk:
    return Chunk(
        chunk_id=f"{doc_id}-{index}",
        doc_id=doc_id,
        chunk_index=index,
        title=f"Sample {doc_id}",
        heading=f"Sample {doc_id}",
        source_url=f"https://example.test/{doc_id}",
        category="sample",
        access_level="public",
        content_hash=content_hash or f"hash-{doc_id}",
        chunking_version=1,
        text=f"{CHUNK_TEXT} {doc_id} part {index}",
    )


class FakeEmbedder:
    def __init__(self, fail_on_call: int | None = None) -> None:
        self.calls: list[list[tuple[str, str]]] = []
        self.fail_on_call = fail_on_call

    def embed_documents(self, items: Sequence[tuple[str, str]]) -> list[list[float]]:
        self.calls.append(list(items))
        if self.fail_on_call == len(self.calls):
            raise EmbeddingError("Gemini embedding request failed: HTTP 429")
        return [[1.0, 0.0, 0.0] for _ in items]


class FakeStore:
    def __init__(self) -> None:
        self.docs: dict[str, list[StoredChunk]] = {}

    def document_hashes(self) -> dict[str, str]:
        return {doc_id: chunks[0].content_hash for doc_id, chunks in self.docs.items()}

    def replace_document(
        self,
        doc_id: str,
        chunks: Sequence[StoredChunk],
        vectors: Sequence[Sequence[float]],
    ) -> None:
        assert len(chunks) == len(vectors)
        self.docs[doc_id] = list(chunks)

    def delete_documents(self, doc_ids: Sequence[str]) -> None:
        for doc_id in doc_ids:
            self.docs.pop(doc_id, None)


def documents(*chunks: Chunk) -> dict[str, list[Chunk]]:
    return group_by_document(list(chunks))


# --- Loading and grouping -----------------------------------------------------------


def write_chunks(path: Path, chunks: list[Chunk]) -> Path:
    path.write_text(
        "".join(json.dumps(asdict(c)) + "\n" for c in chunks), encoding="utf-8"
    )
    return path


def test_load_chunks_reads_jsonl(tmp_path: Path) -> None:
    path = write_chunks(tmp_path / "chunks.jsonl", [chunk("kb-1", 0), chunk("kb-2", 0)])
    assert load_chunks(path, chunking_version=1) == [chunk("kb-1", 0), chunk("kb-2", 0)]


def test_load_chunks_missing_file(tmp_path: Path) -> None:
    with pytest.raises(IngestError, match="app.chunk"):
        load_chunks(tmp_path / "chunks.jsonl", chunking_version=1)


def test_load_chunks_rejects_old_chunking_version(tmp_path: Path) -> None:
    path = write_chunks(tmp_path / "chunks.jsonl", [chunk("kb-1", 0)])
    with pytest.raises(IngestError, match="line 1: chunking_version 1, expected 2"):
        load_chunks(path, chunking_version=2)


@pytest.mark.parametrize(
    "line",
    ["not json", json.dumps({"chunk_id": "kb-1-0"}), json.dumps([CHUNK_TEXT])],
)
def test_load_chunks_rejects_bad_lines_without_text(tmp_path: Path, line: str) -> None:
    path = tmp_path / "chunks.jsonl"
    path.write_text(line + "\n", encoding="utf-8")
    with pytest.raises(IngestError, match="line 1: not a valid chunk") as error:
        load_chunks(path, chunking_version=1)
    assert CHUNK_TEXT not in str(error.value)


def test_group_by_document_sorts_chunks() -> None:
    grouped = documents(chunk("kb-1", 1), chunk("kb-2", 0), chunk("kb-1", 0))
    assert [c.chunk_id for c in grouped["kb-1"]] == ["kb-1-0", "kb-1-1"]


def test_group_by_document_stops_on_duplicate_ids() -> None:
    with pytest.raises(IngestError, match="duplicate chunk ID kb-1-0"):
        documents(chunk("kb-1", 0), chunk("kb-1", 0))


def test_group_by_document_stops_on_mixed_hashes() -> None:
    with pytest.raises(IngestError, match="different content hashes"):
        documents(chunk("kb-1", 0), chunk("kb-1", 1, content_hash="other"))


# --- Ingestion ----------------------------------------------------------------------


def test_first_run_adds_everything() -> None:
    store, embedder = FakeStore(), FakeEmbedder()
    report = ingest(
        documents(chunk("kb-1", 0), chunk("kb-1", 1), chunk("kb-2", 0)),
        store,
        embedder,
        now=NOW,
        batch_size=20,
    )

    assert report.added == ["kb-1", "kb-2"]
    assert report.chunks_embedded == 3
    assert len(embedder.calls) == 1  # small documents share one request
    assert embedder.calls[0][0] == ("Sample kb-1", f"{CHUNK_TEXT} kb-1 part 0")
    stored = store.docs["kb-1"][0]
    assert stored.ingested_at == "2026-11-25T12:00:00+00:00"
    assert stored.source_url == "https://example.test/kb-1"


def test_second_run_skips_everything() -> None:
    store, docs = FakeStore(), documents(chunk("kb-1", 0), chunk("kb-2", 0))
    ingest(docs, store, FakeEmbedder(), now=NOW, batch_size=20)

    embedder = FakeEmbedder()
    report = ingest(docs, store, embedder, now=NOW, batch_size=20)

    assert report.skipped == ["kb-1", "kb-2"]
    assert report.added == report.updated == report.removed == []
    assert embedder.calls == []  # no Gemini calls


def test_changed_document_is_updated_and_missing_one_removed() -> None:
    store = FakeStore()
    ingest(
        documents(chunk("kb-1", 0), chunk("kb-2", 0)),
        store,
        FakeEmbedder(),
        now=NOW,
        batch_size=20,
    )

    changed = replace(chunk("kb-1", 0), content_hash="new-hash")
    report = ingest(
        documents(changed, chunk("kb-3", 0)),
        store,
        FakeEmbedder(),
        now=NOW,
        batch_size=20,
    )

    assert report.updated == ["kb-1"]
    assert report.added == ["kb-3"]
    assert report.removed == ["kb-2"]
    assert store.document_hashes() == {"kb-1": "new-hash", "kb-3": "hash-kb-3"}


def test_stopped_run_keeps_finished_documents_and_resumes() -> None:
    store, docs = FakeStore(), documents(chunk("kb-1", 0), chunk("kb-2", 0))
    with pytest.raises(EmbeddingError):
        ingest(docs, store, FakeEmbedder(fail_on_call=2), now=NOW, batch_size=1)
    assert list(store.docs) == ["kb-1"]

    report = ingest(docs, store, FakeEmbedder(), now=NOW, batch_size=20)
    assert report.skipped == ["kb-1"]
    assert report.added == ["kb-2"]


def test_plan_makes_no_calls_and_counts_chunks() -> None:
    report = plan(
        documents(chunk("kb-1", 0), chunk("kb-1", 1), chunk("kb-2", 0)),
        {"kb-2": "hash-kb-2", "kb-9": "hash-kb-9"},
    )
    assert report.added == ["kb-1"]
    assert report.skipped == ["kb-2"]
    assert report.removed == ["kb-9"]
    assert report.chunks_embedded == 2


# --- PII review gate (command) ------------------------------------------------------


def write_reviews(path: Path, decisions: dict[str, tuple[str, str]]) -> Path:
    rows = [
        {
            "doc_id": doc_id,
            "content_hash": content_hash,
            "decision": decision,
            "reviewed_on": "2026-11-25",
            "reason": "",
        }
        for doc_id, (content_hash, decision) in decisions.items()
    ]
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def test_check_reviews_returns_permitted(tmp_path: Path) -> None:
    review_file = write_reviews(
        tmp_path / "pii_review.json",
        {"kb-1": ("hash-kb-1", "clean"), "kb-2": ("hash-kb-2", "permitted")},
    )
    docs = documents(chunk("kb-1", 0), chunk("kb-2", 0))
    assert check_reviews(docs, review_file) == ["kb-2"]


def test_check_reviews_stops_on_unreviewed_or_changed(tmp_path: Path) -> None:
    review_file = write_reviews(
        tmp_path / "pii_review.json",
        {"kb-1": ("old-hash", "clean"), "kb-2": ("hash-kb-2", "excluded")},
    )
    docs = documents(chunk("kb-1", 0), chunk("kb-2", 0), chunk("kb-3", 0))
    with pytest.raises(IngestError) as error:
        check_reviews(docs, review_file)
    message = str(error.value)
    assert "kb-1 (pending)" in message
    assert "kb-2 (excluded)" in message
    assert "kb-3 (pending)" in message


def test_documents_are_grouped_into_batches_of_whole_documents() -> None:
    store, embedder = FakeStore(), FakeEmbedder()
    docs = documents(
        chunk("kb-1", 0), chunk("kb-1", 1), chunk("kb-2", 0), chunk("kb-3", 0)
    )
    report = ingest(docs, store, embedder, now=NOW, batch_size=3)

    assert [len(call) for call in embedder.calls] == [3, 1]  # kb-1 + kb-2, kb-3
    assert report.added == ["kb-1", "kb-2", "kb-3"]
    assert [c.chunk_id for c in store.docs["kb-2"]] == ["kb-2-0"]


def test_wrong_number_of_vectors_stops() -> None:
    class ShortEmbedder(FakeEmbedder):
        def embed_documents(
            self, items: Sequence[tuple[str, str]]
        ) -> list[list[float]]:
            return super().embed_documents(items)[1:]

    with pytest.raises(IngestError, match="expected 2 vectors, got 1"):
        ingest(
            documents(chunk("kb-1", 0), chunk("kb-2", 0)),
            FakeStore(),
            ShortEmbedder(),
            now=NOW,
            batch_size=20,
        )
