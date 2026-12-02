"""Cleaner for the crawled programme pages (S-007, T-067, DESIGN §1).

Turns each saved page into Markdown with only the programme content: the
description, learning outcomes, and the requirement sections (admission,
graduation, courses). Site menus, the page banner, breadcrumbs, the "request
information" form in the sidebar, and phone and flyer buttons are dropped.

Output matches the knowledge-base cleaner, so the PII check, chunking, and
ingestion treat both sources the same way: ``<slug>.md`` per page and
``documents.json``. ``article_id`` holds the page slug (the file name) and
``doc_id`` is ``prog-<slug>``.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup, Tag
from markdownify import MarkdownConverter

from app.services.kb_cleaner import (
    DOCUMENTS_NAME,
    check_source,
    content_hash,
    prepare_body,
    tidy_markdown,
)
from app.services.programs_crawler import ProgramEntry, load_manifest

logger = logging.getLogger(__name__)

SOURCE_ID = "S-007"
DOC_ID_PREFIX = "prog"
MAIN_SELECTOR = "main#main"
# Parts of the main area that are not programme content.
DROP_SELECTORS = (
    "section.interior-hero",  # banner with the title (kept from <h1>)
    ".sidebar-programs",  # "request information" form
    ".gform_wrapper",
    'a[href^="tel:"]',
)
# Buttons and call-to-action lines (with phone numbers) found next to the text.
_CALL_TO_ACTION = re.compile(
    r"^\s*(?:download (?:the )?flyer|(?:start today!?\s*)?call now\b.*|apply now"
    r"|request info(?:rmation)?)"
    r"\s*$",
    re.IGNORECASE,
)


@dataclass
class ProgramDocument:
    """One cleaned page. ``text`` is saved separately as ``<slug>.md``."""

    doc_id: str
    article_id: str  # the page slug, also the file name
    title: str
    source_url: str
    category: str  # the college slug, e.g. college-of-business
    category_path: list[str]
    content_hash: str
    char_count: int
    text: str = field(repr=False)


@dataclass
class ProgramCleanReport:
    cleaned: int = 0
    skipped_missing_file: list[str] = field(default_factory=list)
    skipped_empty: list[str] = field(default_factory=list)


def make_doc_id(slug: str) -> str:
    return f"{DOC_ID_PREFIX}-{slug}"


def _is_breadcrumb(tag: Tag) -> bool:
    return tag.select_one(".breadcrumb_last") is not None and not tag.find(
        ["h2", "h3", "p", "ul", "ol", "table"]
    )


def _accordion_to_sections(soup: BeautifulSoup, main: Tag) -> None:
    """Requirement accordions become ``<h2>`` sections, so chunks follow them.

    Each ``li.program_curse__item`` has a title link and a content block; the
    list itself is replaced by the title as a heading plus the content.
    """
    for item in main.select("li.program_curse__item"):
        title = item.select_one(".program_curse__item__title")
        heading = soup.new_tag("h2")
        heading.string = " ".join(title.get_text(" ").split()) if title else ""
        if title is not None:
            title.decompose()
        content = soup.new_tag("div")
        for child in list(item.children):
            content.append(child.extract())
        item.replace_with(heading, content)
    for accordion in main.select("ul.program_curse__accordion"):
        accordion.unwrap()


def _drop_non_content(main: Tag) -> None:
    for selector in DROP_SELECTORS:
        for tag in main.select(selector):
            tag.decompose()
    for container in main.find_all(recursive=False):
        if isinstance(container, Tag) and _is_breadcrumb(container):
            container.decompose()
    for tag in main.find_all(["a", "p", "div", "span", "li"]):
        if not isinstance(tag, Tag) or tag.decomposed:
            continue
        text = " ".join(tag.get_text(" ").split())
        if text and _CALL_TO_ACTION.match(text):
            tag.decompose()


def page_to_markdown(html: str, page_url: str) -> tuple[str, str]:
    """Return ``(title, body markdown)`` for one programme page."""
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.find("h1")
    title = " ".join(heading.get_text().split()) if isinstance(heading, Tag) else ""
    main = soup.select_one(MAIN_SELECTOR)
    if main is None:
        return title, ""
    _drop_non_content(main)
    _accordion_to_sections(soup, main)
    prepare_body(main, page_url)
    converter = MarkdownConverter(
        heading_style="ATX", bullets="-", table_infer_header=True, escape_misc=False
    )
    body = tidy_markdown(converter.convert_soup(main))
    # The page repeats its own title as the first body heading: keep one.
    if title:
        body = re.sub(
            rf"^#+[ \t]*{re.escape(title)}[ \t]*\n+", "", body, count=1, flags=re.M
        ).strip()
    return title, body


def clean_page(html: str, entry: ProgramEntry) -> ProgramDocument | None:
    """Clean one page. Returns None if it has no text."""
    title, body = page_to_markdown(html, entry.url)
    title = title or entry.title
    if not body:
        return None
    text = f"# {title}\n\n{body}\n"
    college = entry.college.replace("-", " ").title().replace(" Of ", " of ")
    return ProgramDocument(
        doc_id=make_doc_id(entry.slug),
        article_id=entry.slug,
        title=title,
        source_url=entry.url,
        category=entry.college,
        category_path=[college],
        content_hash=content_hash(text),
        char_count=len(text),
        text=text,
    )


def clean_all_programs(
    raw_dir: Path, out_dir: Path, data_sources_md: str
) -> tuple[list[ProgramDocument], ProgramCleanReport]:
    """Clean every page in the crawler's manifest into ``out_dir``."""
    check_source(data_sources_md, SOURCE_ID)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = ProgramCleanReport()
    documents: list[ProgramDocument] = []

    for slug, entry in sorted(load_manifest(raw_dir).items()):
        html_path = raw_dir / f"{slug}.html"
        if not html_path.exists():
            report.skipped_missing_file.append(slug)
            continue
        document = clean_page(html_path.read_text(encoding="utf-8"), entry)
        if document is None:
            report.skipped_empty.append(slug)
            logger.warning("programme page %s has no text; skipped", slug)
            continue
        (out_dir / f"{slug}.md").write_text(document.text, encoding="utf-8")
        documents.append(document)
        report.cleaned += 1

    rows = [
        {key: value for key, value in asdict(doc).items() if key != "text"}
        for doc in documents
    ]
    tmp = out_dir / f"{DOCUMENTS_NAME}.tmp"
    tmp.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", "utf-8")
    tmp.replace(out_dir / DOCUMENTS_NAME)
    return documents, report
