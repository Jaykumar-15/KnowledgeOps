"""Tests for the chunker (T-027). Offline; all articles below are fictional."""

from __future__ import annotations

import json
from pathlib import Path

from app import chunk as command
from app.services.chunker import (
    ACCESS_LEVEL,
    CHUNKING_VERSION,
    MAX_CHARS,
    MIN_CHARS,
    OVERLAP_CHARS,
    Chunk,
    chunk_document,
    split_long,
    split_sections,
)
from app.services.kb_cleaner import content_hash
from app.services.pii_check import Review, record_review, save_reviews

URL = "https://kb.example.test/TDClient/1/Portal/KB/Article/301/Sample"


def para(word: str, chars: int) -> str:
    """A fake paragraph of about ``chars`` characters."""
    return " ".join([word] * (chars // (len(word) + 1)))


def chunks_of(text: str) -> list[Chunk]:
    return chunk_document(
        doc_id="kb-301",
        text=text,
        title="Sample Guide",
        source_url=URL,
        category="sample-technology",
        content_hash=content_hash(text),
    )


# --- Sections -------------------------------------------------------------------


def test_sections_split_at_h2_and_h3_only() -> None:
    body = (
        "Intro.\n\n## Setup\n\nA.\n\n### Phone\n\nB.\n\n"
        "#### Detail\n\nC.\n\n## Help\n\nD."
    )
    sections = split_sections(body)
    assert [s.headings for s in sections] == [
        [],
        ["Setup"],
        ["Setup", "Phone"],
        ["Help"],
    ]
    assert "#### Detail" in sections[2].content  # deeper headings stay inside


def test_hash_lines_in_code_blocks_are_not_headings() -> None:
    body = "```\n## not a heading\n```"
    assert [s.headings for s in split_sections(body)] == [[]]


# --- Whole document -------------------------------------------------------------


def test_one_chunk_per_section_with_title_path() -> None:
    text = (
        f"# Sample Guide\n\n{para('intro', 500)}\n\n"
        f"## Setup\n\n{para('setup', 500)}\n\n"
        f"### On a phone\n\n{para('phone', 500)}\n"
    )
    chunks = chunks_of(text)
    assert [c.heading for c in chunks] == [
        "Sample Guide",
        "Sample Guide › Setup",
        "Sample Guide › Setup › On a phone",
    ]
    assert chunks[1].text.startswith("Sample Guide › Setup\n\nsetup setup")
    assert "phone" not in chunks[1].text  # no overlap between whole sections


def test_metadata_on_every_chunk() -> None:
    text = f"# Sample Guide\n\n{para('word', 600)}\n"
    (chunk,) = chunks_of(text)
    assert chunk.chunk_id == "kb-301-0"
    assert chunk.chunk_index == 0
    assert chunk.doc_id == "kb-301"
    assert chunk.title == "Sample Guide"
    assert chunk.source_url == URL
    assert chunk.category == "sample-technology"
    assert chunk.access_level == ACCESS_LEVEL == "public"
    assert chunk.content_hash == content_hash(text)
    assert chunk.chunking_version == CHUNKING_VERSION


def test_short_section_is_merged_into_the_next() -> None:
    text = (
        "# Sample Guide\n\nShort intro.\n\n"
        f"## Setup\n\n{para('setup', 600)}\n\n## Help\n\n{para('help', 600)}\n"
    )
    chunks = chunks_of(text)
    assert len(chunks) == 2
    assert chunks[0].heading == "Sample Guide"
    assert "Short intro." in chunks[0].text
    assert "### Setup" in chunks[0].text  # the merged heading is kept as text


def test_short_last_section_joins_the_previous() -> None:
    text = (
        f"# Sample Guide\n\n## Setup\n\n{para('setup', 600)}\n\n## Help\n\nCall us.\n"
    )
    (chunk,) = chunks_of(text)
    assert chunk.heading == "Sample Guide › Setup"
    assert chunk.text.endswith("### Help\n\nCall us.")


def test_short_article_is_one_chunk() -> None:
    (chunk,) = chunks_of("# Sample Guide\n\nJust one line.\n")
    assert chunk.text == "Sample Guide\n\nJust one line."


def test_chunk_indexes_count_up() -> None:
    text = "# Sample Guide\n\n" + "\n\n".join(
        f"## Part {n}\n\n{para('word', 600)}" for n in range(4)
    )
    assert [c.chunk_index for c in chunks_of(text)] == [0, 1, 2, 3]


# --- Long sections --------------------------------------------------------------


def test_long_section_is_split_with_overlap() -> None:
    paragraphs = [para(f"p{n}", 700) for n in range(8)]  # ~5,600 characters
    parts = split_long("\n\n".join(paragraphs))
    assert len(parts) > 1
    for previous, part in zip(parts, parts[1:], strict=False):
        assert part.startswith("… ")
        overlap = part[2:].split("\n\n")[0]
        assert previous.endswith(overlap)
        assert len(overlap) <= OVERLAP_CHARS
    for part in parts:
        assert len(part) <= MAX_CHARS + OVERLAP_CHARS


def test_section_under_the_maximum_is_not_split() -> None:
    content = para("word", MAX_CHARS - 10)
    assert split_long(content) == [content]


def test_one_huge_paragraph_is_still_split() -> None:
    parts = split_long(para("word", MAX_CHARS * 3))
    assert len(parts) >= 3
    assert all(len(part) <= MAX_CHARS + OVERLAP_CHARS for part in parts)


def test_long_section_chunks_share_the_heading() -> None:
    body = "\n\n".join(para(f"p{n}", 700) for n in range(8))
    chunks = chunks_of(f"# Sample Guide\n\n## Steps\n\n{body}\n")
    assert len(chunks) > 1
    assert {c.heading for c in chunks} == {"Sample Guide › Steps"}
    assert all(len(c.text) >= MIN_CHARS for c in chunks)


# --- Command: only reviewed documents -------------------------------------------


def write_processed(folder: Path) -> dict[str, str]:
    texts = {
        "kb-1": f"# Clean one\n\n{para('one', 600)}\n",
        "kb-2": f"# Permitted two\n\n{para('two', 600)}\n",
        "kb-3": f"# Excluded three\n\n{para('three', 600)}\n",
        "kb-4": f"# Pending four\n\n{para('four', 600)}\n",
    }
    rows = []
    for doc_id, text in texts.items():
        article_id = int(doc_id.split("-")[1])
        (folder / f"{article_id}.md").write_text(text, encoding="utf-8")
        rows.append(
            {
                "doc_id": doc_id,
                "article_id": article_id,
                "title": text.splitlines()[0][2:],
                "source_url": URL,
                "category": "sample-technology",
            }
        )
    (folder / "documents.json").write_text(json.dumps(rows), encoding="utf-8")
    return texts


def test_command_chunks_only_clean_or_permitted(tmp_path: Path) -> None:
    texts = write_processed(tmp_path)
    reviews: dict[str, Review] = {}
    record_review(reviews, "kb-1", texts["kb-1"], "clean", "2026-11-25")
    record_review(reviews, "kb-2", texts["kb-2"], "permitted", "2026-11-25")
    record_review(reviews, "kb-3", texts["kb-3"], "excluded", "2026-11-25")
    record = tmp_path / "pii_review.json"
    save_reviews(record, reviews)

    assert (
        command.main(
            [
                "--processed",
                str(tmp_path),
                "--review-file",
                str(record),
                "--out",
                str(tmp_path / "chunks.jsonl"),
            ]
        )
        == 0
    )

    lines = (tmp_path / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
    assert sorted({json.loads(line)["doc_id"] for line in lines}) == ["kb-1", "kb-2"]


def test_changed_document_is_not_chunked_until_reviewed_again(tmp_path: Path) -> None:
    texts = write_processed(tmp_path)
    reviews: dict[str, Review] = {}
    record_review(reviews, "kb-1", texts["kb-1"] + "old", "clean", "2026-11-25")
    record = tmp_path / "pii_review.json"
    save_reviews(record, reviews)

    chunks, skipped = command.chunk_all([tmp_path], record)
    assert chunks == []
    assert skipped["pending"] == ["kb-1", "kb-2", "kb-3", "kb-4"]
