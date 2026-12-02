"""Tests for the programme-page cleaner and the multi-source helpers (T-067).

Fictional pages only: they copy the page structure, never Westcliff text.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import chunk as chunk_command
from app.clean_programs import DEFAULT_OUT_DIR
from app.services.kb_cleaner import SourceNotAllowedError
from app.services.pii_check import Review, record_review, save_reviews
from app.services.processed import (
    CHUNKS_FILE,
    ProcessedError,
    doc_id_by_url,
    load_document_rows,
)
from app.services.program_cleaner import (
    clean_all_programs,
    clean_page,
    page_to_markdown,
)
from app.services.programs_crawler import ProgramEntry, save_manifest

URL = "https://www.westcliff.edu/academics/college-of-art/master-of-arts/"
SOURCES_MD = "| S-007 | Programme pages | Programmes | Collected |\n"

PAGE = """<html><head><title>Master of Arts | Test U</title>
<script>var tracking = 1;</script></head>
<body>
<nav class="top-menu"><a href="/">Home</a><a href="/apply">Apply</a></nav>
<main id="main" class="content">
  <section class="interior-hero"><div class="title"><h1>Master of Arts (MA)</h1></div>
  </section>
  <div class="grid-container"><span><span><a href="/">Home</a> |
    <span class="breadcrumb_last">Master of Arts (MA)</span></span></span></div>
  <div class="grid-container">
    <h2>Master of Arts (MA)</h2>
    <a class="button" href="/flyer.pdf">Download Flyer</a>
    <p>Call Now: (000) 555-0100</p>
    <h2>MA Program Description</h2>
    <p>The <strong>MA</strong> teaches painting.</p>
    <div class="sidebar-programs"><div class="gform_wrapper"><h3>Organic Programs</h3>
      <form><input name="email"></form><p>" * " indicates required fields</p></div>
    </div>
  </div>
  <div class="program_curse">
    <h2>Program Requirements</h2>
    <ul class="program_curse__accordion">
      <li class="program_curse__item">
        <a class="program_curse__item__title" href="#">Graduation Requirements</a>
        <div class="program_curse__item__content">
          <p>Students must complete twelve (12) credit hours.</p>
        </div>
      </li>
      <li class="program_curse__item">
        <a class="program_curse__item__title" href="#">Admissions Requirements</a>
        <div><p>A bachelor's degree.</p><p style="display:none">hidden text</p></div>
      </li>
    </ul>
  </div>
</main>
<footer>Footer links</footer>
</body></html>"""


def entry(slug: str = "master-of-arts") -> ProgramEntry:
    return ProgramEntry(
        slug=slug,
        title="Master of Arts",
        url=URL,
        college="college-of-art",
        fetched_at="2026-12-02T00:00:00+00:00",
    )


def test_keeps_programme_content_and_drops_the_rest() -> None:
    title, body = page_to_markdown(PAGE, URL)
    assert title == "Master of Arts (MA)"
    assert "The MA teaches painting." in body
    assert "twelve (12) credit hours" in body
    for noise in (
        "tracking",
        "Apply",
        "Home |",
        "breadcrumb",
        "Download Flyer",
        "Call Now",
        "555-0100",
        "Organic Programs",
        "required fields",
        "Footer",
        "hidden text",
    ):
        assert noise not in body, noise


def test_accordion_items_become_sections_for_chunking() -> None:
    _, body = page_to_markdown(PAGE, URL)
    lines = body.splitlines()
    assert "### Graduation Requirements" in lines
    assert "### Admissions Requirements" in lines
    assert not any(line.startswith("- Graduation") for line in lines)
    # The title isn't repeated as the first body heading.
    assert not body.startswith("#") or "Master of Arts (MA)" not in lines[0]


def test_clean_page_metadata() -> None:
    document = clean_page(PAGE, entry())
    assert document is not None
    assert document.doc_id == "prog-master-of-arts"
    assert document.article_id == "master-of-arts"
    assert document.category == "college-of-art"
    assert document.category_path == ["College of Art"]
    assert document.source_url == URL
    assert document.text.startswith("# Master of Arts (MA)\n\n")


def test_page_without_main_content_is_skipped() -> None:
    assert (
        clean_page("<html><body><h1>T</h1><nav>x</nav></body></html>", entry()) is None
    )


def write_raw(raw: Path) -> None:
    raw.mkdir()
    (raw / "master-of-arts.html").write_text(PAGE, encoding="utf-8")
    save_manifest(
        raw,
        {"master-of-arts": entry(), "missing-page": entry("missing-page")},
    )


def test_clean_all_programs_writes_documents(tmp_path: Path) -> None:
    write_raw(tmp_path / "raw")
    out = tmp_path / "programs"
    documents, report = clean_all_programs(tmp_path / "raw", out, SOURCES_MD)
    assert report.cleaned == 1 and report.skipped_missing_file == ["missing-page"]
    assert (out / "master-of-arts.md").read_text("utf-8") == documents[0].text
    (row,) = json.loads((out / "documents.json").read_text("utf-8"))
    assert row["doc_id"] == "prog-master-of-arts" and "text" not in row


def test_clean_all_programs_needs_s007_listed_and_not_removed(tmp_path: Path) -> None:
    write_raw(tmp_path / "raw")
    with pytest.raises(SourceNotAllowedError, match="not listed"):
        clean_all_programs(tmp_path / "raw", tmp_path / "out", "| S-001 | x | y | z |")
    with pytest.raises(SourceNotAllowedError, match="Removed"):
        clean_all_programs(
            tmp_path / "raw", tmp_path / "out", "| S-007 | x | y | Removed |"
        )


def test_default_output_folder() -> None:
    assert DEFAULT_OUT_DIR.parts[-3:] == ("data", "processed", "programs")


# --- Every source together (data/processed/*) -------------------------------------


def write_source(folder: Path, doc_id: str, article_id: str, url: str) -> str:
    folder.mkdir(parents=True)
    text = f"# {doc_id}\n\n## Part\n\n" + "Plain words about the topic. " * 30 + "\n"
    (folder / f"{article_id}.md").write_text(text, encoding="utf-8")
    row = {
        "doc_id": doc_id,
        "article_id": article_id,
        "title": doc_id,
        "source_url": url,
        "category": "c",
        "category_path": ["C"],
        "content_hash": "unused",
        "char_count": len(text),
    }
    (folder / "documents.json").write_text(json.dumps([row]), encoding="utf-8")
    return text


def test_rows_from_every_source_and_missing_folders_skipped(tmp_path: Path) -> None:
    write_source(tmp_path / "kb", "kb-1", "1", "https://a.test/1")
    write_source(tmp_path / "programs", "prog-ma", "ma", "https://b.test/ma")
    rows = load_document_rows([tmp_path / "kb", tmp_path / "programs", tmp_path / "x"])
    assert [row["doc_id"] for _, row in rows] == ["kb-1", "prog-ma"]
    assert doc_id_by_url([tmp_path / "kb", tmp_path / "programs"]) == {
        "https://a.test/1": "kb-1",
        "https://b.test/ma": "prog-ma",
    }


def test_duplicate_doc_id_across_sources_stops(tmp_path: Path) -> None:
    write_source(tmp_path / "kb", "kb-1", "1", "https://a.test/1")
    write_source(tmp_path / "programs", "kb-1", "ma", "https://b.test/ma")
    with pytest.raises(ProcessedError, match="kb-1"):
        load_document_rows([tmp_path / "kb", tmp_path / "programs"])


def test_no_cleaned_documents_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ProcessedError, match="no cleaned documents"):
        load_document_rows([tmp_path / "kb"])


def test_chunking_combines_every_source_in_one_file(tmp_path: Path) -> None:
    # Ingestion makes the store match this file, so both sources must be in it.
    texts = {
        "kb-1": write_source(tmp_path / "kb", "kb-1", "1", "https://a.test/1"),
        "prog-ma": write_source(
            tmp_path / "programs", "prog-ma", "ma", "https://b.test/ma"
        ),
    }
    reviews: dict[str, Review] = {}
    for doc_id, text in texts.items():
        record_review(reviews, doc_id, text, "clean", "2026-12-02")
    record = tmp_path / "pii_review.json"
    save_reviews(record, reviews)
    out = tmp_path / "chunks.jsonl"
    args = [
        "--processed",
        str(tmp_path / "kb"),
        "--processed",
        str(tmp_path / "programs"),
    ]
    assert (
        chunk_command.main([*args, "--review-file", str(record), "--out", str(out)])
        == 0
    )
    doc_ids = {
        json.loads(line)["doc_id"] for line in out.read_text("utf-8").splitlines()
    }
    assert doc_ids == {"kb-1", "prog-ma"}


def test_combined_chunks_file_is_the_ingest_default() -> None:
    from app.ingest import DEFAULT_CHUNKS_FILE

    assert DEFAULT_CHUNKS_FILE == CHUNKS_FILE
    assert CHUNKS_FILE.parts[-3:] == ("data", "processed", "chunks.jsonl")
