"""Command: split the reviewed articles into chunks (T-027, DESIGN §2).

Run from backend/ after `python -m app.pii_check`:
    uv run python -m app.chunk

Only documents the owner marked ``clean`` or ``permitted`` in the PII review are
chunked (DESIGN §8). Output: ``data/processed/kb/chunks.jsonl`` (git-ignored), one
chunk per line, for reading and for the embedding step (T-028).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from dataclasses import asdict
from pathlib import Path

from app.services.chunker import CHUNKING_VERSION, Chunk, chunk_document
from app.services.kb_cleaner import DOCUMENTS_NAME, content_hash
from app.services.pii_check import (
    APPROVED,
    REVIEW_FILE_NAME,
    load_reviews,
    review_status,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "kb"
DEFAULT_REVIEW_FILE = REPO_ROOT / "data" / REVIEW_FILE_NAME
CHUNKS_NAME = "chunks.jsonl"


def chunk_all(
    processed_dir: Path, review_file: Path
) -> tuple[list[Chunk], dict[str, list[str]]]:
    """Chunk every approved document. Returns the chunks and the skipped doc IDs
    by review status (``pending``, ``excluded``)."""
    rows = json.loads((processed_dir / DOCUMENTS_NAME).read_text(encoding="utf-8"))
    reviews = load_reviews(review_file)
    chunks: list[Chunk] = []
    skipped: dict[str, list[str]] = {}
    for row in rows:
        text = (processed_dir / f"{row['article_id']}.md").read_text(encoding="utf-8")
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
    parser.add_argument("--processed", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--review-file", type=Path, default=DEFAULT_REVIEW_FILE)
    args = parser.parse_args(argv)

    chunks, skipped = chunk_all(args.processed, args.review_file)
    save_chunks(args.processed / CHUNKS_NAME, chunks)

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
    print(f"Output: {args.processed / CHUNKS_NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
