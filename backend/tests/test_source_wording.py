"""Tests for the sources' wording rules (T-083, DESIGN §4). No API calls."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services.eval_set import load_questions
from app.services.source_wording import ADD_COURSE_PHRASE, source_wording

QUESTIONS = Path(__file__).resolve().parents[2] / "data" / "eval" / "questions.jsonl"


@pytest.mark.parametrize(
    "question",
    [
        "how can i enroll in course",
        "How do I enrol in a course?",
        "Where do I register for classes?",
        "How do I sign up for my next class?",
        "I need help enrolling in the spring courses",
        "HOW DO I REGISTER FOR A CLASS",
        "How does course registration work?",
        "class enrollment",
    ],
)
def test_course_enrollment_uses_the_sources_wording(question: str) -> None:
    assert source_wording(question) == ADD_COURSE_PHRASE


@pytest.mark.parametrize(
    "question",
    [
        "How do I enroll in the MBA program?",
        "How do I enroll in a course for the MBA program?",
        "How do I get enrolled in the internship course?",
        "How do I enroll in the internship course?",
        "How do I register for a CPT class?",
        "How do I get proof of enrollment?",
        "I need a letter for my course enrollment",
        "Am I enrolled in a course?",
        "Do I have to enroll in a full course load?",
        "Can I enroll in a class at another college?",
        "How do I register for Microsoft 365?",
        "How do I drop a class?",
        "hi",
    ],
)
def test_other_questions_are_left_alone(question: str) -> None:
    assert source_wording(question) is None


def test_only_the_enrollment_questions_of_the_evaluation_set_match() -> None:
    """Every other evaluation question is searched exactly as before T-083."""
    matched = [q.id for q in load_questions(QUESTIONS) if source_wording(q.question)]
    assert matched == ["Q059", "Q060"]
