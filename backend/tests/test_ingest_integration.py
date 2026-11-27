"""Integration tests: ingestion into real ChromaDB in a temporary folder (T-032).

Run from backend/ with:
    uv run pytest -m integration
Gemini is faked; no network calls.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic_settings import SettingsConfigDict

import app.ingest as ingest_command
from app.core.config import Settings
from app.providers.chroma_store import ChromaStore, CollectionSettings
from app.services.chunker import Chunk
from app.services.ingest import group_by_document, ingest
from app.services.stores import open_store

pytestmark = pytest.mark.integration

SETTINGS = CollectionSettings(
    embedding_model="sample-embedding-model", embedding_dim=3, chunking_version=1
)


NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


def chunk(doc_id: str, index: int) -> Chunk:
    return Chunk(
        chunk_id=f"{doc_id}-{index}",
        doc_id=doc_id,
        chunk_index=index,
        title=f"Sample {doc_id}",
        heading=f"Sample {doc_id}",
        source_url=f"https://example.test/{doc_id}",
        category="sample",
        access_level="public",
        content_hash=f"hash-{doc_id}",
        chunking_version=1,
        text=f"Sample text for {doc_id}, part {index}.",
    )


class FakeEmbedder:
    def embed_documents(self, items: Sequence[tuple[str, str]]) -> list[list[float]]:
        return [[1.0, 0.0, 0.0] for _ in items]


class OfflineSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def test_ingest_cycle_with_real_store(tmp_path: Path) -> None:
    store = ChromaStore.open(tmp_path, "sample_collection", SETTINGS)
    first = group_by_document([chunk("kb-1", 0), chunk("kb-1", 1), chunk("kb-2", 0)])

    assert ingest(first, store, FakeEmbedder(), now=NOW, batch_size=20).added == [
        "kb-1",
        "kb-2",
    ]
    assert store.count() == 3

    again = ingest(first, store, FakeEmbedder(), now=NOW, batch_size=20)
    assert again.skipped == ["kb-1", "kb-2"]
    assert store.count() == 3  # no duplicates

    shorter = replace(chunk("kb-1", 0), content_hash="new-hash")
    report = ingest(
        group_by_document([shorter]), store, FakeEmbedder(), now=NOW, batch_size=20
    )
    assert report.updated == ["kb-1"]
    assert report.removed == ["kb-2"]
    assert store.count() == 1  # kb-1-1 and kb-2-0 are gone

    hits = store.search([1, 0, 0], top_k=5, access_level="public")
    assert [hit.chunk.chunk_id for hit in hits] == ["kb-1-0"]
    assert hits[0].chunk.ingested_at == "2026-11-25T12:00:00+00:00"


def test_command_dry_run_makes_no_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text(json.dumps(asdict(chunk("kb-1", 0))) + "\n", "utf-8")
    review_file = tmp_path / "pii_review.json"
    review_file.write_text(
        json.dumps(
            [
                {
                    "doc_id": "kb-1",
                    "content_hash": "hash-kb-1",
                    "decision": "permitted",
                    "reviewed_on": "2026-11-25",
                    "reason": "",
                }
            ]
        ),
        "utf-8",
    )
    settings = OfflineSettings(
        chroma_persist_dir=tmp_path / "chroma", gemini_embedding_dim=768
    )
    monkeypatch.setattr(ingest_command, "get_settings", lambda: settings)

    code = ingest_command.main(
        ["--dry-run", "--chunks", str(chunks_file), "--review-file", str(review_file)]
    )

    out = capsys.readouterr().out
    assert code == 0
    assert "Would be added: 1" in out
    assert "Chunks to embed: 1" in out
    assert "Documents with permitted official contacts: 1" in out
    assert open_store(settings).count() == 0
