"""Command: split the reviewed articles into chunks (T-027, DESIGN §2).

Run from backend/ after `python -m app.pii_check`:
    uv run python -m app.chunk

Only documents the owner marked ``clean`` or ``permitted`` in the PII review are
chunked (DESIGN §8). Every source is read (``data/processed/kb`` and
``data/processed/programs``, T-067) and the output is **one** combined
``data/processed/chunks.jsonl`` (git-ignored), one chunk per line: ingestion
makes the store match that file, so it must hold every source.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from app.services.chunker import CHUNKING_VERSION, Chunk, chunk_document
from app.services.kb_cleaner import content_hash
from app.services.pii_check import (
    APPROVED,
    REVIEW_FILE_NAME,
    load_reviews,
    review_status,
)
from app.services.processed import (
    CHUNKS_FILE,
    SOURCE_DIRS,
    document_text,
    load_document_rows,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REVIEW_FILE = REPO_ROOT / "data" / REVIEW_FILE_NAME
CHUNKS_NAME = "chunks.jsonl"


def chunk_all(
    processed_dirs: Sequence[Path], review_file: Path
) -> tuple[list[Chunk], dict[str, list[str]]]:
    """Chunk every approved document of every source. Returns the chunks and the
    skipped doc IDs by review status (``pending``, ``excluded``)."""
    reviews = load_reviews(review_file)
    chunks: list[Chunk] = []
    skipped: dict[str, list[str]] = {}
    for folder, row in load_document_rows(processed_dirs):
        text = document_text(folder, row)
        text_hash = content_hash(text)
        status = review_status(row["doc_id"], text_hash, reviews)
        if status not in APPROVED:
            skipped.setdefault(status, []).append(row["doc_id"])
            continue
        chunks.extend(
            chunk_document(
                doc_id=row["doc_id"],
                text=text,
                title=row["title"],
                source_url=row["source_url"],
                category=row["category"],
                content_hash=text_hash,
            )
        )
    return chunks, skipped


def save_chunks(path: Path, chunks: list[Chunk]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as file:
        for chunk in chunks:
            file.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--processed",
        type=Path,
        action="append",
        help="a cleaned-documents folder (repeatable; default: every source)",
    )
    parser.add_argument("--review-file", type=Path, default=DEFAULT_REVIEW_FILE)
    parser.add_argument("--out", type=Path, default=CHUNKS_FILE)
    args = parser.parse_args(argv)

    chunks, skipped = chunk_all(args.processed or SOURCE_DIRS, args.review_file)
    save_chunks(args.out, chunks)

    documents = len({chunk.doc_id for chunk in chunks})
    print(f"Documents chunked: {documents}")
    for status, doc_ids in sorted(skipped.items()):
        print(f"Skipped ({status}): {len(doc_ids)}")
    print(f"Chunks: {len(chunks)} (chunking_version {CHUNKING_VERSION})")
    if chunks:
        sizes = [len(chunk.text) for chunk in chunks]
        print(
            f"Chunk size (characters): smallest {min(sizes)}, "
            f"middle {int(statistics.median(sizes))}, largest {max(sizes)}"
        )
    if skipped.get("pending"):
        print("Pending documents need the PII review first: python -m app.pii_check")
    print(f"Output: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
