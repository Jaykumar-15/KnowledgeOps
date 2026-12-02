"""Crawler for the public programme pages on westcliff.edu (S-007, T-060).

Reads the site's programme sitemap and downloads each programme page as raw
HTML into one folder, plus a ``manifest.json`` that lists each page. It only
downloads: cleaning and ingestion happen in a later task (T-067).

Politeness and scope (RULES R3, DECISIONS D-014), through ``PoliteClient``:
- reads ``robots.txt`` first and never requests a disallowed URL;
- waits at least ``Crawl-delay`` (and never less than 5 seconds) between requests;
- sends an honest User-Agent, never signs in, and never follows redirects;
- only downloads pages on the same host under ``/academics/`` that the sitemap
  lists. Links inside the pages are not followed.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from app.services.kb_crawler import CrawlStoppedError, PoliteClient

logger = logging.getLogger(__name__)

# Facts about source S-007, recorded in docs/DATA_SOURCES.md.
SITE_URL = "https://www.westcliff.edu"
SITEMAP_PATH = "/programs-sitemap.xml"
PROGRAM_PATH = "/academics/"
USER_AGENT = "KnowledgeOps-programs-crawler/0.1 (student project)"
MANIFEST_NAME = "manifest.json"

_LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.IGNORECASE)
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")


@dataclass
class ProgramEntry:
    """One line of ``manifest.json``."""

    slug: str
    title: str
    url: str
    college: str  # the path segment after /academics/, e.g. college-of-business
    fetched_at: str


@dataclass
class ProgramsReport:
    """Counts printed at the end of a run."""

    listed: int = 0  # programme URLs in the sitemap
    saved: int = 0
    skipped_existing: int = 0
    not_found: list[str] = field(default_factory=list)  # 404, redirect, or disallowed


def program_slug(url: str) -> tuple[str, str] | None:
    """``(college, slug)`` for a programme URL, else None.

    Only ``/academics/<college>/<slug>/`` pages on the site host qualify.
    """
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc != urlsplit(SITE_URL).netloc:
        return None
    if parts.query or parts.fragment or not parts.path.startswith(PROGRAM_PATH):
        return None
    segments = [s for s in parts.path[len(PROGRAM_PATH) :].split("/") if s]
    if len(segments) != 2 or not all(_SLUG.match(s) for s in segments):
        return None
    return segments[0], segments[1]


def parse_sitemap(xml: str) -> list[str]:
    """Programme page URLs from the sitemap, in order, without duplicates.

    The sitemap is untrusted input, so it is read with a plain pattern for
    ``<loc>`` elements (no XML entity expansion) and every URL is checked with
    ``program_slug``.
    """
    urls: list[str] = []
    seen: set[str] = set()
    for url in _LOC.findall(xml):
        if program_slug(url) is not None and url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


def page_title(html: str) -> str:
    """The page's first ``<h1>``, else its ``<title>``, else an empty string."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in (soup.find("h1"), soup.find("title")):
        if tag is not None:
            text = " ".join(tag.get_text(" ").split())
            if text:
                return text
    return ""


def load_manifest(out_dir: Path) -> dict[str, ProgramEntry]:
    path = out_dir / MANIFEST_NAME
    if not path.exists():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    return {str(row["slug"]): ProgramEntry(**row) for row in rows}


def save_manifest(out_dir: Path, entries: dict[str, ProgramEntry]) -> None:
    """Write the manifest atomically (a stopped run never leaves half a file)."""
    path = out_dir / MANIFEST_NAME
    tmp = path.with_suffix(".json.tmp")
    rows = [asdict(entries[key]) for key in sorted(entries)]
    tmp.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", "utf-8")
    tmp.replace(path)


def crawl_programs(
    polite: PoliteClient,
    out_dir: Path,
    site_url: str = SITE_URL,
    limit: int | None = None,
) -> ProgramsReport:
    """Read the programme sitemap and save each listed page once.

    Pages already saved (file and manifest entry) are skipped, so a stopped run
    can be resumed. ``limit`` stops after that many new pages.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest(out_dir)
    report = ProgramsReport()
    polite.load_robots()

    sitemap_url = f"{site_url.rstrip('/')}{SITEMAP_PATH}"
    response = polite.get(sitemap_url)
    if response is None:
        raise CrawlStoppedError(f"{sitemap_url} not available; not crawling")
    urls = parse_sitemap(response.text)
    report.listed = len(urls)
    logger.info("sitemap lists %d programme pages", len(urls))

    for url in urls:
        college, slug = program_slug(url) or ("", "")
        html_path = out_dir / f"{slug}.html"
        if html_path.exists() and slug in manifest:
            report.skipped_existing += 1
            continue
        if limit is not None and report.saved >= limit:
            break
        page = polite.get(url)
        if page is None:
            report.not_found.append(slug)
            logger.warning("programme page %s not found or not allowed", slug)
            continue
        html_path.write_text(page.text, encoding="utf-8")
        manifest[slug] = ProgramEntry(
            slug=slug,
            title=page_title(page.text),
            url=url,
            college=college,
            fetched_at=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        save_manifest(out_dir, manifest)
        report.saved += 1
        logger.info("saved programme page %s", slug)
    return report
