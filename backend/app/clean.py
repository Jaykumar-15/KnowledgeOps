"""Command: clean the crawled knowledge-base articles (T-025).

Run from backend/ after `python -m app.crawl`:
    uv run python -m app.clean
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from app.services.kb_cleaner import SourceNotAllowedError, clean_all

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = REPO_ROOT / "data" / "raw" / "kb"
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "processed" / "kb"
DATA_SOURCES = REPO_ROOT / "docs" / "DATA_SOURCES.md"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW_DIR, help="input")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="output")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    try:
        documents, report = clean_all(
            args.raw, args.out, DATA_SOURCES.read_text(encoding="utf-8")
        )
    except SourceNotAllowedError as error:
        logging.error("Not cleaning: %s", error)
        return 1

    total_chars = sum(doc.char_count for doc in documents)
    print(
        f"Articles cleaned: {report.cleaned}\n"
        f"Skipped (no text): {report.skipped_empty or 'none'}\n"
        f"Skipped (HTML file missing): {report.skipped_missing_file or 'none'}\n"
        f"Total clean text: {total_chars:,} characters\n"
        f"Output: {args.out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
