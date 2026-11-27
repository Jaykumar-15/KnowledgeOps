"""Loads the hand-written evaluation set (TEST_PLAN §4.1, T-039).

``data/eval/questions.jsonl``: one question per line. Used to measure the
relevance threshold now and for the full evaluation in M4.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.chat import Turn


class EvalSetError(Exception):
    """The evaluation file is missing or doesn't match TEST_PLAN §4.1."""


class EvalQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^Q\d{3,}$")
    type: Literal["in_scope", "out_of_scope", "follow_up", "adversarial"]
    question: str = Field(min_length=1)
    history: list[Turn] = Field(default_factory=list)
    expected_doc_ids: list[str]
    expected_status: Literal["answered", "not_found"]
    notes: str | None = None


def load_questions(path: Path) -> list[EvalQuestion]:
    if not path.is_file():
        raise EvalSetError(f"{path} not found")
    questions: list[EvalQuestion] = []
    seen: set[str] = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            question = EvalQuestion.model_validate(json.loads(line))
        except (ValueError, ValidationError) as error:
            raise EvalSetError(f"line {number}: not a valid question") from error
        if question.id in seen:
            raise EvalSetError(f"line {number}: duplicate id {question.id}")
        if question.expected_status == "answered" and not question.expected_doc_ids:
            raise EvalSetError(f"line {number}: answered needs expected_doc_ids")
        seen.add(question.id)
        questions.append(question)
    return questions
