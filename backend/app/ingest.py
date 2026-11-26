"""Command: embed the reviewed chunks and store them in ChromaDB (T-032).

Run from backend/ after `python -m app.chunk`:
    uv run python -m app.ingest --dry-run     # what would change; no Gemini calls
    uv run python -m app.ingest               # embed and store (calls Gemini)
    uv run python -m app.ingest --rebuild     # delete the collection, then ingest
    uv run python -m app.ingest --search "How do I order a diploma?"

Ingesting and searching call the Gemini API (free tier, RULES R12) and need
``GEMINI_API_KEY`` in the repository's ``.env``. Every document must still match an
approved PII review (DESIGN §8); otherwise nothing is ingested.
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import Settings, get_settings
from app.providers.chroma_store import ChromaStore, CollectionSettings, VectorStoreError
from app.providers.gemini_embeddings import EmbeddingError, GeminiEmbedder
from app.services.chunker import ACCESS_LEVEL, CHUNKING_VERSION, Chunk
from app.services.ingest import (
    IngestError,
    IngestReport,
    group_by_document,
    ingest,
    load_chunks,
    plan,
)
from app.services.pii_check import (
    APPROVED,
    REVIEW_FILE_NAME,
    load_reviews,
    review_status,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CHUNKS_FILE = REPO_ROOT / "data" / "processed" / "kb" / "chunks.jsonl"
DEFAULT_REVIEW_FILE = REPO_ROOT / "data" / REVIEW_FILE_NAME
SNIPPET_CHARS = 160


def check_reviews(documents: dict[str, list[Chunk]], review_file: Path) -> list[str]:
    """Stop unless every document has an approved review for its current text.
    Returns the documents marked ``permitted`` (for the report, DESIGN §8)."""
    reviews = load_reviews(review_file)
    permitted: list[str] = []
    not_approved: list[str] = []
    for doc_id, chunks in sorted(documents.items()):
        status = review_status(doc_id, chunks[0].content_hash, reviews)
        if status not in APPROVED:
            not_approved.append(f"{doc_id} ({status})")
        elif status == "permitted":
            permitted.append(doc_id)
    if not_approved:
        raise IngestError(
            "not approved in the PII review: "
            + ", ".join(not_approved)
            + "; run `python -m app.pii_check`, then `python -m app.chunk`"
        )
    return permitted


def open_store(settings: Settings) -> ChromaStore:
    return ChromaStore.open(
        settings.chroma_path,
        settings.chroma_collection,
        CollectionSettings(
            embedding_model=settings.gemini_embedding_model,
            embedding_dim=settings.gemini_embedding_dim,
            chunking_version=CHUNKING_VERSION,
        ),
    )


def print_report(report: IngestReport, *, permitted: int, dry_run: bool) -> None:
    prefix = "Would be " if dry_run else ""
    print(f"{prefix}added: {len(report.added)}")
    print(f"{prefix}updated: {len(report.updated)}")
    print(f"{prefix}skipped (unchanged): {len(report.skipped)}")
    print(f"{prefix}removed: {len(report.removed)}")
    print(f"Chunks {'to embed' if dry_run else 'embedded'}: {report.chunks_embedded}")
    print(f"Documents with permitted official contacts: {permitted}")
    for label, doc_ids in (("Removed", report.removed), ("Updated", report.updated)):
        if doc_ids:
            print(f"{label}: {', '.join(doc_ids)}")


def run_search(settings: Settings, query: str, top_k: int) -> None:
    store = open_store(settings)
    vector = GeminiEmbedder.from_settings(settings).embed_query(query)
    hits = store.search(vector, top_k=top_k, access_level=ACCESS_LEVEL)
    if not hits:
        print("No results (is the collection empty? run ingestion first)")
    for rank, hit in enumerate(hits, 1):
        chunk = hit.chunk
        body = chunk.text.split("\n\n", 1)[-1].replace("\n", " ")
        print(f"[{rank}] similarity {hit.similarity:.3f}  {chunk.chunk_id}")
        print(f"    {chunk.heading}")
        print(f"    {chunk.source_url}")
        print(f"    {body[:SNIPPET_CHARS]}{'…' if len(body) > SNIPPET_CHARS else ''}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_FILE)
    parser.add_argument("--review-file", type=Path, default=DEFAULT_REVIEW_FILE)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="no Gemini calls")
    mode.add_argument("--rebuild", action="store_true", help="delete, then ingest")
    mode.add_argument("--search", metavar="QUESTION")
    parser.add_argument("--top-k", type=int, default=None)
    args = parser.parse_args(argv)
    settings = get_settings()

    try:
        if args.search is not None:
            run_search(settings, args.search, args.top_k or settings.rag_top_k)
            return 0

        documents = group_by_document(load_chunks(args.chunks, CHUNKING_VERSION))
        permitted = check_reviews(documents, args.review_file)
        if args.rebuild:
            ChromaStore.delete_collection(
                settings.chroma_path, settings.chroma_collection
            )
            print(f"Deleted collection {settings.chroma_collection!r}")
        store = open_store(settings)
        if args.dry_run:
            report = plan(documents, store.document_hashes())
        else:
            embedder = GeminiEmbedder.from_settings(settings)
            report = ingest(
                documents,
                store,
                embedder,
                now=datetime.now(UTC),
                batch_size=settings.gemini_embedding_batch_size,
            )
    except (IngestError, VectorStoreError, EmbeddingError) as error:
        print(f"Error: {error}", file=sys.stderr)
        if isinstance(error, EmbeddingError) and args.search is None:
            print("Documents finished before the error are kept; run again to resume.")
        return 1

    print(f"Documents in chunks file: {len(documents)}")
    print_report(report, permitted=len(permitted), dry_run=args.dry_run)
    print(f"Collection: {settings.chroma_collection!r} at {settings.chroma_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
