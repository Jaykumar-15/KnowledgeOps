"""Tests for the PII check (T-026). Offline; all data below is fictional."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import pii_check as command
from app.services.kb_cleaner import content_hash
from app.services.pii_check import (
    PENDING,
    Review,
    is_approved,
    load_reviews,
    record_review,
    review_status,
    save_reviews,
    scan_text,
)


def kinds(text: str) -> list[str]:
    return [finding.kind for finding in scan_text(text)]


# --- Scan -----------------------------------------------------------------------


def test_email_is_flagged_with_its_line() -> None:
    findings = scan_text("# Title\n\nWrite to help@sample.example.test today.")
    assert [(f.kind, f.line, f.text) for f in findings] == [
        ("email", 3, "help@sample.example.test")
    ]


@pytest.mark.parametrize(
    "phone",
    [
        "(555) 010-0123",
        "555-010-0123",
        "555.010.0123",
        "+1 555 010 0123",
        "1-800-555-0199",
    ],
)
def test_phone_formats_are_flagged(phone: str) -> None:
    assert kinds(f"Call {phone} for help.") == ["phone"]


def test_long_number_is_flagged() -> None:
    assert kinds("Your ID is 12345678.") == ["long-number"]


def test_date_near_birth_is_flagged() -> None:
    assert kinds("Date of birth: 01/02/2000") == ["date-of-birth"]
    assert kinds("DOB March 3, 1999") == ["date-of-birth"]


@pytest.mark.parametrize(
    "harmless",
    [
        "Due 01/02/2026 for all students.",  # a date without "birth"
        "Article 1234 and room 101.",  # short numbers
        "See [guide](https://kb.example.test/Article/98765432/Guide).",  # URL
        "Version 2.3.4 of the app.",
    ],
)
def test_harmless_text_is_not_flagged(harmless: str) -> None:
    assert kinds(harmless) == []


def test_email_digits_are_not_also_flagged_as_numbers() -> None:
    assert kinds("user12345678@sample.example.test") == ["email"]


# --- Review record --------------------------------------------------------------


def test_review_status_follows_the_content_hash() -> None:
    reviews: dict[str, Review] = {}
    assert review_status("kb-1", content_hash("a"), reviews) == PENDING
    record_review(reviews, "kb-1", "a", "permitted", "2026-11-24")
    assert review_status("kb-1", content_hash("a"), reviews) == "permitted"
    assert review_status("kb-1", content_hash("changed"), reviews) == PENDING


def test_only_clean_or_permitted_is_approved() -> None:
    reviews: dict[str, Review] = {}
    record_review(reviews, "kb-1", "a", "clean", "2026-11-24")
    record_review(reviews, "kb-2", "b", "excluded", "2026-11-24", "private records")
    assert is_approved("kb-1", "a", reviews)
    assert not is_approved("kb-1", "a changed", reviews)  # needs a new review
    assert not is_approved("kb-2", "b", reviews)
    assert not is_approved("kb-3", "c", reviews)  # never reviewed


def test_unknown_decision_is_refused() -> None:
    with pytest.raises(ValueError):
        record_review({}, "kb-1", "a", "maybe", "2026-11-24")


def test_record_is_saved_sorted_and_without_text(tmp_path: Path) -> None:
    path = tmp_path / "pii_review.json"
    reviews: dict[str, Review] = {}
    flagged = "Call 555-010-0123"
    record_review(reviews, "kb-10", flagged, "permitted", "2026-11-24")
    record_review(reviews, "kb-9", "plain", "clean", "2026-11-24")
    save_reviews(path, reviews)

    saved = path.read_text(encoding="utf-8")
    assert "555-010-0123" not in saved
    assert [row["doc_id"] for row in json.loads(saved)] == ["kb-9", "kb-10"]
    assert load_reviews(path) == reviews


def test_missing_record_means_nothing_reviewed(tmp_path: Path) -> None:
    assert load_reviews(tmp_path / "none.json") == {}


# --- Command --------------------------------------------------------------------


def make_processed(folder: Path) -> None:
    texts = {
        1: "# Clean\n\nNothing personal here.\n",
        2: "# Contact\n\nEmail office@sample.example.test.\n",
    }
    rows = []
    for article_id, text in texts.items():
        (folder / f"{article_id}.md").write_text(text, encoding="utf-8")
        rows.append(
            {
                "doc_id": f"kb-{article_id}",
                "article_id": article_id,
                "title": text.splitlines()[0][2:],
            }
        )
    (folder / "documents.json").write_text(json.dumps(rows), encoding="utf-8")


def test_command_approve_clean_and_decide(tmp_path: Path) -> None:
    make_processed(tmp_path)
    record = tmp_path / "pii_review.json"
    base = ["--processed", str(tmp_path), "--review-file", str(record)]

    assert command.main([*base, "--approve-clean"]) == 0
    reviews = load_reviews(record)
    assert reviews["kb-1"].decision == "clean"
    assert "kb-2" not in reviews  # has findings: needs the owner's decision

    assert command.main([*base, "--decide", "kb-2", "permitted"]) == 0
    assert load_reviews(record)["kb-2"].decision == "permitted"
    assert "office@" not in record.read_text(encoding="utf-8")


def test_command_refuses_unknown_doc_or_decision(tmp_path: Path) -> None:
    make_processed(tmp_path)
    base = [
        "--processed",
        str(tmp_path),
        "--review-file",
        str(tmp_path / "pii_review.json"),
    ]
    assert command.main([*base, "--decide", "kb-99", "clean"]) == 1
    assert command.main([*base, "--decide", "kb-1", "maybe"]) == 1
    assert command.main([*base, "--show", "kb-99"]) == 1
