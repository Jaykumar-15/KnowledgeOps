"""Command: PII check of the cleaned articles (T-026, DESIGN §8).

Run from backend/ after `python -m app.clean`:
    uv run python -m app.pii_check                     # summary of all documents
    uv run python -m app.pii_check --show kb-1190      # findings with line numbers
    uv run python -m app.pii_check --approve-clean     # mark no-finding docs clean
    uv run python -m app.pii_check --decide kb-1190 permitted
    uv run python -m app.pii_check --decide kb-1190 excluded \
        --reason "private contact details"

Flagged text is printed to this terminal only. It is never written to a file.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.services.kb_cleaner import content_hash
from app.services.pii_check import (
    DECISIONS,
    PENDING,
    REVIEW_FILE_NAME,
    Finding,
    load_reviews,
    record_review,
    review_status,
    save_reviews,
    scan_text,
)
from app.services.processed import (
    SOURCE_DIRS,
    document_text,
    load_document_rows,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REVIEW_FILE = REPO_ROOT / "data" / REVIEW_FILE_NAME


@dataclass
class ScannedDoc:
    doc_id: str
    title: str
    text: str
    findings: list[Finding]
    status: str


def load_documents(
    processed_dirs: Sequence[Path], review_file: Path
) -> list[ScannedDoc]:
    """Every cleaned document of every source (S-001, S-007)."""
    reviews = load_reviews(review_file)
    docs: list[ScannedDoc] = []
    for folder, row in load_document_rows(processed_dirs):
        text = document_text(folder, row)
        docs.append(
            ScannedDoc(
                doc_id=row["doc_id"],
                title=row["title"],
                text=text,
                findings=scan_text(text),
                status=review_status(row["doc_id"], content_hash(text), reviews),
            )
        )
    return docs


def print_summary(docs: list[ScannedDoc]) -> None:
    counts: dict[str, int] = {}
    for doc in docs:
        counts[doc.status] = counts.get(doc.status, 0) + 1
    print(f"Documents: {len(docs)}")
    for status in (*DECISIONS, PENDING):
        print(f"  {status}: {counts.get(status, 0)}")
    pending = [doc for doc in docs if doc.status == PENDING]
    flagged = [doc for doc in pending if doc.findings]
    if flagged:
        print("\nPending, with findings (review each with --show <doc_id>):")
        for doc in flagged:
            kinds = sorted({finding.kind for finding in doc.findings})
            print(
                f"  {doc.doc_id}: {len(doc.findings)} ({', '.join(kinds)}) "
                f"- {doc.title}"
            )
    no_findings = len(pending) - len(flagged)
    if no_findings:
        print(f"\nPending, no findings: {no_findings} (mark with --approve-clean)")


def print_findings(doc: ScannedDoc) -> None:
    print(f"{doc.doc_id}: {doc.title}  [status: {doc.status}]")
    if not doc.findings:
        print("  No findings.")
        return
    lines = doc.text.splitlines()
    for finding in doc.findings:
        print(f"  line {finding.line} {finding.kind}: {finding.text}")
        print(f"      {lines[finding.line - 1].strip()[:200]}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--processed",
        type=Path,
        action="append",
        help="a cleaned-documents folder (repeatable; default: every source)",
    )
    parser.add_argument("--review-file", type=Path, default=DEFAULT_REVIEW_FILE)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--show", metavar="DOC_ID")
    action.add_argument("--approve-clean", action="store_true")
    action.add_argument("--decide", nargs=2, metavar=("DOC_ID", "DECISION"))
    parser.add_argument("--reason", default="", help="reason category, never PII")
    args = parser.parse_args(argv)

    docs = load_documents(args.processed or SOURCE_DIRS, args.review_file)
    by_id = {doc.doc_id: doc for doc in docs}
    today = date.today().isoformat()

    if args.show:
        if args.show not in by_id:
            print(f"Unknown document: {args.show}", file=sys.stderr)
            return 1
        print_findings(by_id[args.show])
        return 0

    if args.approve_clean or args.decide:
        reviews = load_reviews(args.review_file)
        if args.decide:
            doc_id, decision = args.decide
            if doc_id not in by_id:
                print(f"Unknown document: {doc_id}", file=sys.stderr)
                return 1
            if decision not in DECISIONS:
                print(
                    f"Decision must be one of {', '.join(DECISIONS)}", file=sys.stderr
                )
                return 1
            record_review(
                reviews, doc_id, by_id[doc_id].text, decision, today, args.reason
            )
            print(f"{doc_id}: {decision}")
        else:
            marked = 0
            for doc in docs:
                if doc.status == PENDING and not doc.findings:
                    record_review(reviews, doc.doc_id, doc.text, "clean", today)
                    marked += 1
            print(f"Marked clean: {marked}")
        save_reviews(args.review_file, reviews)
        docs = load_documents(args.processed or SOURCE_DIRS, args.review_file)

    print_summary(docs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
