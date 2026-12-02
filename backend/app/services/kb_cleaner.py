"""Cleaner for crawled knowledge-base articles (T-025, DESIGN §1).

Turns each raw article page from the crawler (``data/raw/kb/``) into clean
Markdown text with its metadata, ready for the PII check (T-026) and chunking
(T-027). Only the article body is kept: navigation, scripts, styles, hidden
elements, comments, images, and buttons are removed. Images are dropped entirely:
on this portal their alt text is generic ("Uploaded image", "Step 1 Screenshot").
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Comment, Tag
from markdownify import MarkdownConverter

from app.services.kb_crawler import ManifestEntry, load_manifest

logger = logging.getLogger(__name__)

SOURCE_ID = "S-001"
DOC_ID_PREFIX = "kb"
UNCATEGORIZED = "uncategorized"
DOCUMENTS_NAME = "documents.json"

# Where the article text sits on a TeamDynamix article page.
BODY_SELECTORS = ("#ctl00_ctl00_cpContent_cpContent_divBody", "#divBody")
TITLE_SELECTORS = ("#divMainContent h1", "h1")

REMOVE_TAGS = (
    "script",
    "style",
    "noscript",
    "iframe",
    "img",
    "picture",
    "object",
    "embed",
    "form",
    "input",
    "button",
    "select",
    "textarea",
    "svg",
    "canvas",
    "video",
    "audio",
)
# Formatting tags whose text is kept but whose formatting is dropped. Authors bold
# almost everything, which would only add noise.
UNWRAP_TAGS = ("b", "strong", "i", "em", "u", "span", "font", "mark", "small")
_HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)
_BULLET_LINE = re.compile(r"^[ \t]*[•●▪◦‣∙·][ \t]*", re.M)
_INVISIBLE = dict.fromkeys(map(ord, "​‌‍⁠﻿"))


class SourceNotAllowedError(Exception):
    """The source is not listed in DATA_SOURCES.md, or it is marked Removed."""


@dataclass
class CleanDocument:
    """One cleaned article. ``text`` is saved separately as ``<article_id>.md``."""

    doc_id: str
    article_id: int
    title: str
    source_url: str
    category: str
    category_path: list[str]
    content_hash: str
    char_count: int
    text: str = field(repr=False)


@dataclass
class CleanReport:
    cleaned: int = 0
    skipped_missing_file: list[int] = field(default_factory=list)
    skipped_empty: list[int] = field(default_factory=list)


# --- Source check (DESIGN §1, DATA_SOURCES.md) ----------------------------------


def source_status(data_sources_md: str, source_id: str) -> str | None:
    """Read a source's status from the summary table of DATA_SOURCES.md."""
    for line in data_sources_md.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and cells[0] == source_id:
            return cells[-1]
    return None


def check_source(data_sources_md: str, source_id: str = SOURCE_ID) -> None:
    status = source_status(data_sources_md, source_id)
    if status is None:
        raise SourceNotAllowedError(f"{source_id} is not listed in DATA_SOURCES.md")
    if status.lower() == "removed":
        raise SourceNotAllowedError(f"{source_id} is marked Removed in DATA_SOURCES.md")


# --- Small helpers --------------------------------------------------------------


def slugify(text: str) -> str:
    """'Military / Veterans' -> 'military-veterans'."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def category_slug(category_path: list[str]) -> str:
    return slugify(category_path[0]) if category_path else UNCATEGORIZED


def make_doc_id(article_id: int) -> str:
    """Stable ID from the article number: it never changes when a title changes."""
    return f"{DOC_ID_PREFIX}-{article_id}"


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- HTML -> Markdown -----------------------------------------------------------


def _select_first(soup: BeautifulSoup, selectors: tuple[str, ...]) -> Tag | None:
    for selector in selectors:
        found = soup.select_one(selector)
        if found is not None:
            return found
    return None


def _is_hidden(tag: Tag) -> bool:
    style = tag.get("style")
    return (
        tag.has_attr("hidden")
        or tag.get("aria-hidden") == "true"
        or (isinstance(style, str) and _HIDDEN_STYLE.search(style) is not None)
    )


def prepare_body(body: Tag, page_url: str) -> None:
    """Remove everything that is not article text, in place."""
    for comment in body.find_all(string=lambda s: isinstance(s, Comment)):
        comment.extract()
    for tag in body.find_all(REMOVE_TAGS):
        tag.decompose()
    for tag in body.find_all(True):
        if isinstance(tag, Tag) and not tag.decomposed and _is_hidden(tag):
            tag.decompose()
    # A Markdown table cell is one line: keep line breaks inside cells as "; ".
    for cell in body.find_all(["td", "th"]):
        if not isinstance(cell, Tag):
            continue
        for line_break in cell.find_all("br"):
            line_break.replace_with("; ")
        for block in cell.find_all(["p", "div", "li"]):
            if isinstance(block, Tag):
                block.insert_after("; ")
                block.unwrap()
    for tag in body.find_all(UNWRAP_TAGS):
        if isinstance(tag, Tag):
            tag.unwrap()
    for link in body.find_all("a"):
        if not isinstance(link, Tag):
            continue
        href = link.get("href")
        if isinstance(href, str) and href.strip() and not href.startswith("#"):
            link["href"] = urljoin(page_url, href.strip())
        else:
            link.unwrap()  # anchors without a real target keep only their text
    # Body headings move one level down: the article title is the only "#".
    for level in range(5, 0, -1):
        for heading in body.find_all(f"h{level}"):
            if isinstance(heading, Tag):
                heading.name = f"h{level + 1}"


_EMPTY_ROW = re.compile(r"^\|(?:[ \t]*\|)+[ \t]*$")
_SEPARATOR_ROW = re.compile(r"^\|(?:[ \t]*:?-{3,}:?[ \t]*\|)+[ \t]*$")


def _drop_empty_table_rows(text: str) -> str:
    """Drop table rows left empty after images were removed (not header rows)."""
    lines = text.split("\n")
    kept = [
        line
        for i, line in enumerate(lines)
        if not _EMPTY_ROW.match(line)
        or (i + 1 < len(lines) and _SEPARATOR_ROW.match(lines[i + 1]))
    ]
    return "\n".join(kept)


def tidy_markdown(markdown: str) -> str:
    text = markdown.translate(_INVISIBLE).replace(" ", " ")
    text = _BULLET_LINE.sub("- ", text)
    # Tidy the "; " separators added inside table cells.
    text = re.sub(r"(?:\s*;\s*){2,}", "; ", text)
    text = re.sub(r"\|\s*;\s*", "| ", text)
    text = re.sub(r";\s*\|", " |", text)
    text = re.sub(r"[ \t]+;", ";", text)
    text = re.sub(r"(?<=\S)[ \t]{2,}", " ", text)  # double spaces inside a line
    text = _drop_empty_table_rows(text)
    lines = [line.rstrip() for line in text.splitlines()]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Lines with only "-" or "#" left over after removing images or empty headings.
    text = re.sub(r"^(?:-|#{1,6})[ \t]*$\n?", "", text, flags=re.M)
    return text.strip()


def html_to_markdown(html: str, page_url: str) -> tuple[str, str]:
    """Return ``(title, body markdown)`` for one article page."""
    soup = BeautifulSoup(html, "html.parser")
    heading = _select_first(soup, TITLE_SELECTORS)
    title = " ".join(heading.get_text().split()) if heading else ""
    body = _select_first(soup, BODY_SELECTORS)
    if body is None:
        return title, ""
    prepare_body(body, page_url)
    converter = MarkdownConverter(
        heading_style="ATX", bullets="-", table_infer_header=True, escape_misc=False
    )
    return title, tidy_markdown(converter.convert_soup(body))


def clean_article(html: str, entry: ManifestEntry) -> CleanDocument | None:
    """Clean one article. Returns None if it has no text."""
    title, body = html_to_markdown(html, entry.url)
    title = title or entry.title
    if not body:
        return None
    text = f"# {title}\n\n{body}\n"
    return CleanDocument(
        doc_id=make_doc_id(entry.id),
        article_id=entry.id,
        title=title,
        source_url=entry.url,
        category=category_slug(entry.category_path),
        category_path=entry.category_path,
        content_hash=content_hash(text),
        char_count=len(text),
        text=text,
    )


# --- Run over a folder ----------------------------------------------------------


def clean_all(
    raw_dir: Path, out_dir: Path, data_sources_md: str
) -> tuple[list[CleanDocument], CleanReport]:
    """Clean every article listed in the crawler's manifest.

    Writes ``<article_id>.md`` for each article and ``documents.json`` with the
    metadata of all cleaned articles.
    """
    check_source(data_sources_md)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = CleanReport()
    documents: list[CleanDocument] = []

    for article_id, entry in sorted(load_manifest(raw_dir).items()):
        html_path = raw_dir / f"{article_id}.html"
        if not html_path.exists():
            report.skipped_missing_file.append(article_id)
            continue
        document = clean_article(html_path.read_text(encoding="utf-8"), entry)
        if document is None:
            report.skipped_empty.append(article_id)
            logger.warning("article %s has no text; skipped", article_id)
            continue
        (out_dir / f"{article_id}.md").write_text(document.text, encoding="utf-8")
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
