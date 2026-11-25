"""PII check for cleaned knowledge-base articles (T-026, DESIGN §8, RULES R4).

Two parts:

1. An automatic **pattern scan** that flags email addresses, phone numbers, long
   digit sequences, and dates next to "birth"/"DOB". It is a helper, not proof.
2. A **review record** (``data/pii_review.json``) with the owner's decision for each
   document: ``clean``, ``permitted`` (only R4-permitted professional contacts), or
   ``excluded``. A decision is tied to the document's ``content_hash``: when the text
   changes, the document needs a new review.

Only reviewed ``clean`` or ``permitted`` documents may go on to chunking (T-027).
The review record never stores the flagged text itself, only IDs, hashes, the
decision, the date, and an optional reason category.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal, cast, get_args

from app.services.kb_cleaner import content_hash

Decision = Literal["clean", "permitted", "excluded"]
DECISIONS: tuple[str, ...] = get_args(Decision)
APPROVED: frozenset[str] = frozenset({"clean", "permitted"})
PENDING = "pending"
REVIEW_FILE_NAME = "pii_review.json"

_EMAIL = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"
)
_PHONE = re.compile(
    r"(?<![\w-])(?:\+?1[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?![\w-])"
)
_LONG_DIGITS = re.compile(r"(?<![\w-])\d{7,}(?![\w-])")
_BIRTH_WORD = re.compile(r"\b(?:birth|born|dob|d\.o\.b\.?)\b", re.I)
_DATE = re.compile(
    r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b"
    r"|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+"
    r"\d{1,2},?\s+\d{4}\b",
    re.I,
)
# Web addresses often contain long numbers (article IDs, tracking codes); they are
# blanked out before the number scans so they are not flagged.
_URL = re.compile(r"https?://[^\s)\]>]+")


@dataclass(frozen=True)
class Finding:
    """One flagged match. ``text`` is shown to the owner but never saved."""

    kind: str  # "email", "phone", "long-number", "date-of-birth"
    line: int  # 1-based line number in the cleaned text
    text: str


@dataclass
class Review:
    """The owner's decision for one document version."""

    doc_id: str
    content_hash: str
    decision: Decision
    reviewed_on: str  # ISO date, e.g. "2026-11-24"
    reason: str = ""  # reason category only, e.g. "private contact details"


# --- Scan -----------------------------------------------------------------------


def _blank(match: re.Match[str]) -> str:
    return " " * len(match.group(0))


def scan_text(text: str) -> list[Finding]:
    """Flag possible personal information, line by line."""
    findings: list[Finding] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for match in _EMAIL.finditer(line):
            findings.append(Finding("email", number, match.group(0)))
        without_urls = _URL.sub(_blank, _EMAIL.sub(_blank, line))
        for match in _PHONE.finditer(without_urls):
            findings.append(Finding("phone", number, match.group(0).strip()))
        without_phones = _PHONE.sub(_blank, without_urls)
        for match in _LONG_DIGITS.finditer(without_phones):
            findings.append(Finding("long-number", number, match.group(0)))
        if _BIRTH_WORD.search(line):
            for match in _DATE.finditer(without_urls):
                findings.append(Finding("date-of-birth", number, match.group(0)))
    return findings


# --- Review record --------------------------------------------------------------


def load_reviews(path: Path) -> dict[str, Review]:
    if not path.exists():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    reviews: dict[str, Review] = {}
    for row in rows:
        if row.get("decision") not in DECISIONS:
            raise ValueError(f"unknown decision in {path.name}: {row.get('decision')}")
        reviews[row["doc_id"]] = Review(**row)
    return reviews


def _doc_sort_key(doc_id: str) -> tuple[str, int]:
    prefix, _, number = doc_id.rpartition("-")
    return (prefix, int(number)) if number.isdigit() else (doc_id, 0)


def save_reviews(path: Path, reviews: dict[str, Review]) -> None:
    """Write the record sorted by document, atomically."""
    rows = [asdict(reviews[key]) for key in sorted(reviews, key=_doc_sort_key)]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def review_status(doc_id: str, text_hash: str, reviews: dict[str, Review]) -> str:
    """The decision for this exact text, or ``pending`` if new or changed."""
    review = reviews.get(doc_id)
    if review is None or review.content_hash != text_hash:
        return PENDING
    return review.decision


def is_approved(doc_id: str, text: str, reviews: dict[str, Review]) -> bool:
    """True only for reviewed ``clean``/``permitted`` documents (used by T-027)."""
    return review_status(doc_id, content_hash(text), reviews) in APPROVED


def record_review(
    reviews: dict[str, Review],
    doc_id: str,
    text: str,
    decision: str,
    reviewed_on: str,
    reason: str = "",
) -> Review:
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {', '.join(DECISIONS)}")
    review = Review(
        doc_id=doc_id,
        content_hash=content_hash(text),
        decision=cast(Decision, decision),  # checked above
        reviewed_on=reviewed_on,
        reason=reason,
    )
    reviews[doc_id] = review
    return review
