"""Tests for the knowledge-base cleaner (T-025). Offline, fictional fixtures only."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app.services.kb_cleaner import (
    SourceNotAllowedError,
    category_slug,
    check_source,
    clean_all,
    clean_article,
    html_to_markdown,
    slugify,
    source_status,
)
from app.services.kb_crawler import ManifestEntry, save_manifest

FIXTURES = Path(__file__).parent / "fixtures" / "kb"
URL = "https://kb.example.test/TDClient/1/Portal/KB/Article/201/Sample-Messy"
SOURCES_OK = (
    "| ID | Source | Category | Status |\n|---|---|---|---|\n"
    "| S-001 | Sample portal KB | Several | Collected |\n"
)


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def entry(article_id: int = 201, path: list[str] | None = None) -> ManifestEntry:
    return ManifestEntry(
        id=article_id,
        title="Sample: Messy article",
        url=URL,
        category_path=["Sample Technology"] if path is None else path,
        fetched_at="2026-11-24T00:00:00+00:00",
    )


@pytest.fixture
def messy() -> str:
    _, body = html_to_markdown(fixture("article_messy.html"), URL)
    return body


# --- HTML -> Markdown -----------------------------------------------------------


def test_title_comes_from_the_page() -> None:
    title, _ = html_to_markdown(fixture("article_messy.html"), URL)
    assert title == "Sample: Messy article"


@pytest.mark.parametrize(
    "junk",
    [
        "tracking",  # script
        "color",  # style
        "HTML comment",
        "Hidden text",
        "Also hidden",
        "Print Article",  # button
        "Sign In",  # navigation outside the body
        "footer",
        "Uploaded image",  # image alt text
        "shot.png",
        "**",  # bold markers
        "•",
        " ",
    ],
)
def test_junk_is_removed(messy: str, junk: str) -> None:
    assert junk not in messy


def test_structure_is_kept(messy: str) -> None:
    assert "Sample intro in bold." in messy
    assert "## Before You Begin" in messy  # body h1 moved down a level
    assert "### Steps" in messy
    assert "- First fake bullet." in messy
    assert "- Second fake bullet." in messy
    assert "1. Open the sample app." in messy
    assert "2. Tap Next." in messy


def test_links_are_absolute_and_page_anchors_dropped(messy: str) -> None:
    assert (
        "[related article](https://kb.example.test/TDClient/1/Portal/KB/Article/102/"
        "Sample-Connect-Wifi)" in messy
    )
    assert "back to top" in messy
    assert "#top" not in messy


def test_tables_keep_header_and_drop_empty_rows(messy: str) -> None:
    rows = [line for line in messy.splitlines() if line.startswith("|")]
    assert rows[0].replace(" ", "") == "|||"  # empty header row kept
    assert set(rows[1].replace(" ", "")) <= set("|-")  # separator
    assert "| Place | Hours |" in rows
    assert "| Sample Office; Room 1 | 9 to 5 |" in rows
    assert len(rows) == 4  # the image-only row was dropped


# --- One article ----------------------------------------------------------------


def test_clean_article_metadata() -> None:
    document = clean_article(fixture("article_messy.html"), entry())
    assert document is not None
    assert document.doc_id == "kb-201"
    assert document.category == "sample-technology"
    assert document.category_path == ["Sample Technology"]
    assert document.source_url == URL
    assert document.text.startswith("# Sample: Messy article\n\n")
    assert document.char_count == len(document.text)
    assert len(document.content_hash) == 64


def test_content_hash_changes_only_when_text_changes() -> None:
    html = fixture("article_messy.html")
    first = clean_article(html, entry())
    again = clean_article(html, entry())
    changed = clean_article(html.replace("9 to 5", "8 to 4"), entry())
    assert first is not None and again is not None and changed is not None
    assert first.content_hash == again.content_hash
    assert first.content_hash != changed.content_hash


def test_article_without_text_is_skipped() -> None:
    assert clean_article(fixture("article_empty.html"), entry()) is None


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (["Military / Veterans"], "military-veterans"),
        (
            ["Alumni Affairs and Career Services", "Jobs"],
            "alumni-affairs-and-career-services",
        ),
        ([], "uncategorized"),
    ],
)
def test_category_slug(path: list[str], expected: str) -> None:
    assert category_slug(path) == expected


def test_slugify_handles_accents_and_symbols() -> None:
    assert slugify("  Café & Résumé — Help!  ") == "cafe-resume-help"


# --- Source check ---------------------------------------------------------------


def test_source_status_reads_the_summary_table() -> None:
    assert source_status(SOURCES_OK, "S-001") == "Collected"
    assert source_status(SOURCES_OK, "S-009") is None


def test_check_source_refuses_missing_or_removed_sources() -> None:
    check_source(SOURCES_OK)  # does not raise
    with pytest.raises(SourceNotAllowedError):
        check_source(SOURCES_OK.replace("S-001", "S-002"))
    with pytest.raises(SourceNotAllowedError):
        check_source(SOURCES_OK.replace("Collected", "Removed"))


def test_real_register_allows_s001() -> None:
    register = Path(__file__).resolve().parents[2] / "docs" / "DATA_SOURCES.md"
    check_source(register.read_text(encoding="utf-8"))


# --- Whole folder ---------------------------------------------------------------


def test_clean_all_writes_markdown_and_documents_json(tmp_path: Path) -> None:
    raw, out = tmp_path / "raw", tmp_path / "out"
    raw.mkdir()
    shutil.copy(FIXTURES / "article_messy.html", raw / "201.html")
    shutil.copy(FIXTURES / "article_empty.html", raw / "202.html")
    save_manifest(
        raw,
        {
            201: entry(201),
            202: entry(202),
            203: entry(203, []),  # listed, but its HTML file is missing
        },
    )

    documents, report = clean_all(raw, out, SOURCES_OK)

    assert [d.doc_id for d in documents] == ["kb-201"]
    assert report.cleaned == 1
    assert report.skipped_empty == [202]
    assert report.skipped_missing_file == [203]
    assert (out / "201.md").read_text(encoding="utf-8") == documents[0].text
    rows = json.loads((out / "documents.json").read_text(encoding="utf-8"))
    assert rows[0]["doc_id"] == "kb-201"
    assert "text" not in rows[0]  # the text lives in the .md file


def test_clean_all_stops_when_the_source_is_removed(tmp_path: Path) -> None:
    with pytest.raises(SourceNotAllowedError):
        clean_all(
            tmp_path, tmp_path / "out", SOURCES_OK.replace("Collected", "Removed")
        )
