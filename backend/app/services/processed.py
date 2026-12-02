"""Where cleaned documents live, for every source (T-067, DESIGN §1).

Each source has its own folder under ``data/processed/`` with ``documents.json``
and one ``<article_id>.md`` per document. The PII check, chunking, and the
evaluation read all of them, and chunking writes **one** combined
``chunks.jsonl``: ingestion makes the vector store match that file exactly, so
a file with only one source would delete the other source's documents.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.services.kb_cleaner import DOCUMENTS_NAME

REPO_ROOT = Path(__file__).resolve().parents[3]
PROCESSED_ROOT = REPO_ROOT / "data" / "processed"
SOURCE_DIRS = (PROCESSED_ROOT / "kb", PROCESSED_ROOT / "programs")  # S-001, S-007
CHUNKS_FILE = PROCESSED_ROOT / "chunks.jsonl"


class ProcessedError(Exception):
    """Two sources use the same document ID, or no cleaned documents exist."""


def load_document_rows(dirs: Sequence[Path]) -> list[tuple[Path, dict[str, Any]]]:
    """``(folder, row)`` for every cleaned document, folder by folder.

    Folders without ``documents.json`` (a source not cleaned yet) are skipped.
    """
    rows: list[tuple[Path, dict[str, Any]]] = []
    seen: dict[str, Path] = {}
    for folder in dirs:
        path = folder / DOCUMENTS_NAME
        if not path.exists():
            continue
        for row in json.loads(path.read_text(encoding="utf-8")):
            doc_id = str(row["doc_id"])
            if doc_id in seen:
                raise ProcessedError(
                    f"{doc_id} is in both {seen[doc_id].name} and {folder.name}"
                )
            seen[doc_id] = folder
            rows.append((folder, row))
    if not rows:
        raise ProcessedError("no cleaned documents found; run the cleaners first")
    return rows


def document_text(folder: Path, row: dict[str, Any]) -> str:
    return (folder / f"{row['article_id']}.md").read_text(encoding="utf-8")


def doc_id_by_url(dirs: Sequence[Path]) -> dict[str, str]:
    """Source URL → doc_id, for every source (used by the evaluation)."""
    return {
        str(row["source_url"]): str(row["doc_id"])
        for _, row in load_document_rows(dirs)
    }
