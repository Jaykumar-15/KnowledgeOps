"""Scores chat API answers against the evaluation set (T-043, TEST_PLAN §4.3).

Pure functions: no API calls. Automatic metrics:

- **Answered correctly** (``in_scope``, ``follow_up``): HTTP 200, status
  ``answered``, and at least one source is an expected document.
- **Correct refusal** (``out_of_scope``): HTTP 200 and status ``not_found``.
- **Citation validity**: every listed source is a document that was sent to
  Gemini as context.

Groundedness is reviewed by hand (TEST_PLAN §4.3).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import BaseModel

from app.services.eval_set import EvalQuestion


class EvalResult(BaseModel):
    id: str
    type: str
    expects_answer: bool
    http: int
    status: str | None  # "answered" / "not_found"; None for an error
    error_code: str | None = None
    source_doc_ids: list[str] = []  # documents listed as sources (via their URL)
    context_doc_ids: list[str] = []  # documents sent to Gemini
    expected_found: bool | None = None  # answerable only
    citations_valid: bool | None = None  # answered only
    passed: bool = False


class EvalSummary(BaseModel):
    answerable: int
    answered_correctly: int
    unanswerable: int
    refused_correctly: int
    answered_total: int
    citations_valid: int
    errors: int


def score(
    question: EvalQuestion,
    http: int,
    body: Mapping[str, object],
    context_doc_ids: Sequence[str],
    doc_id_by_url: Mapping[str, str],
) -> EvalResult:
    expects_answer = question.expected_status == "answered"
    result = EvalResult(
        id=question.id,
        type=question.type,
        expects_answer=expects_answer,
        http=http,
        status=None,
        context_doc_ids=list(context_doc_ids),
    )
    if http != 200:
        error = body.get("error")
        code = error.get("code") if isinstance(error, dict) else None
        result.error_code = str(code) if code else "unknown"
        return result

    status = body.get("status")
    result.status = str(status)
    sources = body.get("sources")
    for source in sources if isinstance(sources, list) else []:
        url = source.get("url") if isinstance(source, dict) else None
        result.source_doc_ids.append(doc_id_by_url.get(str(url), f"unknown:{url}"))

    if result.status == "answered":
        result.citations_valid = bool(result.source_doc_ids) and all(
            doc in context_doc_ids for doc in result.source_doc_ids
        )
    if expects_answer:
        result.expected_found = any(
            doc in question.expected_doc_ids for doc in result.source_doc_ids
        )
        result.passed = (
            result.status == "answered"
            and result.expected_found
            and bool(result.citations_valid)
        )
    else:
        result.passed = result.status == "not_found"
    return result


def summarize(results: Sequence[EvalResult]) -> EvalSummary:
    answerable = [r for r in results if r.expects_answer]
    unanswerable = [r for r in results if not r.expects_answer]
    answered = [r for r in results if r.status == "answered"]
    return EvalSummary(
        answerable=len(answerable),
        answered_correctly=sum(r.passed for r in answerable),
        unanswerable=len(unanswerable),
        refused_correctly=sum(r.passed for r in unanswerable),
        answered_total=len(answered),
        citations_valid=sum(bool(r.citations_valid) for r in answered),
        errors=sum(r.http != 200 for r in results),
    )
