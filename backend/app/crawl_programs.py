"""Command: download the public programme pages from westcliff.edu (T-060).

Run from backend/:
    uv run python -m app.crawl_programs --limit 2   # test run: 2 pages
    uv run python -m app.crawl_programs             # full run (resumable)
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from app.services.kb_crawler import CrawlStoppedError, PoliteClient, make_http_client
from app.services.programs_crawler import SITE_URL, USER_AGENT, crawl_programs

# backend/app/crawl_programs.py -> repository root -> data/raw/programs (git-ignored)
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[2] / "data" / "raw" / "programs"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--limit", type=int, default=None, help="stop after saving N new pages"
    )
    parser.add_argument(
        "--out", type=Path, default=DEFAULT_OUT_DIR, help="output folder"
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    with make_http_client(USER_AGENT) as client:
        polite = PoliteClient(client, base_url=SITE_URL, user_agent=USER_AGENT)
        try:
            report = crawl_programs(polite, args.out, limit=args.limit)
        except CrawlStoppedError as error:
            logging.error("Crawl stopped: %s", error)
            return 1

    print(
        f"Programme pages in the sitemap: {report.listed}\n"
        f"Pages saved: {report.saved}\n"
        f"Pages already saved (skipped): {report.skipped_existing}\n"
        f"Pages not found or not allowed: {', '.join(report.not_found) or 'none'}\n"
        f"Output: {args.out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
