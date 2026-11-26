"""Chunker for cleaned knowledge-base articles (T-027, DESIGN §2, D-006).

Splits each article's Markdown into chunks that make sense on their own:

1. Each section under an H2 or H3 heading becomes one chunk (deeper headings stay
   inside their section).
2. A section longer than ``MAX_CHARS`` is split at paragraph or line boundaries,
   with ``OVERLAP_CHARS`` of the previous part repeated at the start of the next.
3. A section shorter than ``MIN_CHARS`` is merged into the next section of the same
   article (the last one into the previous section, if it fits).
4. Every chunk starts with its title path, for example
   ``Opening a U.S. Bank Account › Nearby Banks``.

Sizes are counted in characters of section content (about 4 characters per token).
Changing any rule or value here means increasing ``CHUNKING_VERSION``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

CHUNKING_VERSION = 1
TARGET_CHARS = 1600
MAX_CHARS = 3200
MIN_CHARS = 400
OVERLAP_CHARS = 240
ACCESS_LEVEL = "public"
PATH_SEPARATOR = " › "

_SECTION_HEADING = re.compile(r"^(#{2,3})[ \t]+(.+?)[ \t]*#*[ \t]*$")
_FENCE = re.compile(r"^[ \t]*(```|~~~)")


@dataclass(frozen=True)
class Chunk:
    """One chunk with all the metadata it is stored with (ARCHITECTURE §3)."""

    chunk_id: str  # "<doc_id>-<chunk_index>", e.g. "kb-6632-0"
    doc_id: str
    chunk_index: int
    title: str
    heading: str  # title path, e.g. "Title › Section"
    source_url: str
    category: str
    access_level: str
    content_hash: str  # of the whole cleaned document (change detection)
    chunking_version: int
    text: str  # heading line, blank line, then the content


@dataclass
class _Section:
    headings: list[str]  # H2/H3 path below the title; empty for the intro
    content: str


# --- Sections -------------------------------------------------------------------


def _split_title(text: str) -> tuple[str, str]:
    """Split ``# Title`` from the body (the cleaner always writes it first)."""
    first, _, rest = text.lstrip("\n").partition("\n")
    if first.startswith("# "):
        return first[2:].strip(), rest
    return "", text


def split_sections(body: str) -> list[_Section]:
    """Split at H2/H3 headings, ignoring "#" lines inside code blocks."""
    sections: list[_Section] = []
    path: list[str] = []
    lines: list[str] = []
    in_fence = False

    def close() -> None:
        content = "\n".join(lines).strip()
        if content or path:
            sections.append(_Section(list(path), content))

    for line in body.split("\n"):
        if _FENCE.match(line):
            in_fence = not in_fence
        match = None if in_fence else _SECTION_HEADING.match(line)
        if match is None:
            lines.append(line)
            continue
        close()
        lines = []
        level, heading = len(match.group(1)), match.group(2).strip()
        path = [heading] if level == 2 or not path else [path[0], heading]
    close()
    return [section for section in sections if section.content or section.headings]


def _merge_short(sections: list[_Section]) -> list[_Section]:
    """Merge sections under ``MIN_CHARS`` into the next (or the last into the
    previous). The merged-in heading is kept as a line of text."""

    def as_text(section: _Section) -> str:
        heading = f"### {section.headings[-1]}\n\n" if section.headings else ""
        return (heading + section.content).strip()

    merged: list[_Section] = []
    carry: _Section | None = None
    for section in sections:
        if carry is not None:
            section = _Section(
                carry.headings, f"{carry.content}\n\n{as_text(section)}".strip()
            )
            carry = None
        if len(section.content) < MIN_CHARS:
            carry = section
        else:
            merged.append(section)
    if carry is not None:
        if merged and len(merged[-1].content) + len(carry.content) <= MAX_CHARS:
            last = merged[-1]
            merged[-1] = _Section(
                last.headings, f"{last.content}\n\n{as_text(carry)}".strip()
            )
        elif carry.content:
            merged.append(carry)
    return merged


# --- Long sections --------------------------------------------------------------


def _blocks(content: str) -> list[str]:
    """Paragraphs; a paragraph over ``MAX_CHARS`` is cut into lines, and a line
    over ``MAX_CHARS`` into pieces."""
    blocks: list[str] = []
    for paragraph in re.split(r"\n\s*\n", content):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if len(paragraph) <= MAX_CHARS:
            blocks.append(paragraph)
            continue
        for line in paragraph.split("\n"):
            while len(line) > MAX_CHARS:
                cut = line.rfind(" ", 0, MAX_CHARS)
                cut = cut if cut > 0 else MAX_CHARS
                blocks.append(line[:cut].strip())
                line = line[cut:]
            if line.strip():
                blocks.append(line.strip())
    return blocks


def _overlap(text: str) -> str:
    """The last ``OVERLAP_CHARS`` of a part, starting at a word."""
    if len(text) <= OVERLAP_CHARS:
        return text
    tail = text[-OVERLAP_CHARS:]
    space = tail.find(" ")
    return tail[space + 1 :] if 0 <= space < len(tail) - 1 else tail


def split_long(content: str) -> list[str]:
    """Split content over ``MAX_CHARS`` into parts near ``TARGET_CHARS``."""
    if len(content) <= MAX_CHARS:
        return [content]
    parts: list[str] = []
    current: list[str] = []
    size = 0
    for block in _blocks(content):
        if current and size + len(block) > TARGET_CHARS:
            part = "\n\n".join(current)
            parts.append(part)
            tail = _overlap(part)
            current, size = [f"… {tail}"], len(tail) + 2
        current.append(block)
        size += len(block) + 2
    parts.append("\n\n".join(current))
    return parts


# --- Document -> chunks ---------------------------------------------------------


def chunk_document(
    *,
    doc_id: str,
    text: str,
    title: str,
    source_url: str,
    category: str,
    content_hash: str,
) -> list[Chunk]:
    page_title, body = _split_title(text)
    title = title or page_title
    chunks: list[Chunk] = []
    for section in _merge_short(split_sections(body)):
        heading = PATH_SEPARATOR.join([title, *section.headings])
        for part in split_long(section.content):
            index = len(chunks)
            chunks.append(
                Chunk(
                    chunk_id=f"{doc_id}-{index}",
                    doc_id=doc_id,
                    chunk_index=index,
                    title=title,
                    heading=heading,
                    source_url=source_url,
                    category=category,
                    access_level=ACCESS_LEVEL,
                    content_hash=content_hash,
                    chunking_version=CHUNKING_VERSION,
                    text=f"{heading}\n\n{part}",
                )
            )
    return chunks
