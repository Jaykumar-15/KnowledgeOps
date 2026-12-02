"""Command: clean the crawled programme pages (S-007, T-067).

Run from backend/ after `python -m app.crawl_programs`:
    uv run python -m app.clean_programs

Offline. Checks that S-007 is listed in DATA_SOURCES.md and not Removed, then
writes ``data/processed/programs/`` (git-ignored): ``<slug>.md`` per page and
``documents.json``. Next: ``python -m app.pii_check`` (it reads every source).
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from app.services.kb_cleaner import SourceNotAllowedError
from app.services.processed import PROCESSED_ROOT, REPO_ROOT
from app.services.program_cleaner import clean_all_programs

DEFAULT_RAW_DIR = REPO_ROOT / "data" / "raw" / "programs"
DEFAULT_OUT_DIR = PROCESSED_ROOT / "programs"
DATA_SOURCES = REPO_ROOT / "docs" / "DATA_SOURCES.md"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW_DIR, help="input")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="output")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    try:
        documents, report = clean_all_programs(
            args.raw, args.out, DATA_SOURCES.read_text(encoding="utf-8")
        )
    except SourceNotAllowedError as error:
        logging.error("Not cleaning: %s", error)
        return 1

    total_chars = sum(doc.char_count for doc in documents)
    print(
        f"Pages cleaned: {report.cleaned}\n"
        f"Skipped (no text): {', '.join(report.skipped_empty) or 'none'}\n"
        f"Skipped (HTML file missing): "
        f"{', '.join(report.skipped_missing_file) or 'none'}\n"
        f"Total clean text: {total_chars:,} characters\n"
        f"Output: {args.out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
