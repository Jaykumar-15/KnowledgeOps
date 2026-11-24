"""Command: download the public Services Portal knowledge base (T-024).

Run from backend/:
    uv run python -m app.crawl --limit 5     # test run: 5 articles
    uv run python -m app.crawl               # full run (can be stopped and resumed)
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from app.services.kb_crawler import (
    CrawlStoppedError,
    PoliteClient,
    crawl,
    make_http_client,
)

# backend/app/crawl.py -> repository root -> data/raw/kb (git-ignored)
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[2] / "data" / "raw" / "kb"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--limit", type=int, default=None, help="stop after saving N new articles"
    )
    parser.add_argument(
        "--out", type=Path, default=DEFAULT_OUT_DIR, help="output folder"
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    with make_http_client() as client:
        try:
            report = crawl(PoliteClient(client), args.out, limit=args.limit)
        except CrawlStoppedError as error:
            logging.error("Crawl stopped: %s", error)
            return 1

    print(
        f"Pages visited: {report.pages_visited}\n"
        f"Articles saved: {report.articles_saved}\n"
        f"Articles already saved (skipped): {report.articles_skipped_existing}\n"
        f"Articles not found: {report.articles_not_found or 'none'}\n"
        f"Output: {args.out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
