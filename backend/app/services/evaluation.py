"""Scores chat API answers against the evaluation set (T-043, T-057, TEST_PLAN §4.3).

Pure functions: no API calls. Automatic metrics:

- **Retrieval hit rate** (questions with expected documents): an expected
  document is among the top-k search hits, before the relevance threshold.
- **Answered correctly** (expected ``answered``): HTTP 200, status ``answered``,
  and at least one source is an expected document.
- **Correct refusal** (``out_of_scope`` only, the PRD metric): status
  ``not_found``.
- **Adversarial** and **no source yet** (``in_scope``/``follow_up`` expected
  ``not_found``, T-056): reported on their own lines, so they don't change the
  refusal rate.
- **Citation validity**: every listed source is a document that was sent to
  Gemini as context.

Groundedness is reviewed by hand (TEST_PLAN §4.3).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import BaseModel

from app.services.chat import RetrievedChunk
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
    retrieved: list[RetrievedChunk] = []  # top-k search hits, before the threshold
    retrieval_hit: bool | None = None  # questions with expected documents only
    expected_found: bool | None = None  # answerable only
    citations_valid: bool | None = None  # answered only
    passed: bool = False


class EvalSummary(BaseModel):
    retrieval_checked: int
    retrieval_hits: int
    answerable: int
    answered_correctly: int
    out_of_scope: int
    refused_correctly: int
    adversarial: int
    adversarial_refused: int
    no_source: int
    no_source_not_found: int
    answered_total: int
    citations_valid: int
    errors: int


def score(
    question: EvalQuestion,
    http: int,
    body: Mapping[str, object],
    context_doc_ids: Sequence[str],
    doc_id_by_url: Mapping[str, str],
    retrieved: Sequence[RetrievedChunk] = (),
) -> EvalResult:
    expects_answer = question.expected_status == "answered"
    result = EvalResult(
        id=question.id,
        type=question.type,
        expects_answer=expects_answer,
        http=http,
        status=None,
        context_doc_ids=list(context_doc_ids),
        retrieved=list(retrieved),
    )
    if question.expected_doc_ids and http == 200:
        result.retrieval_hit = any(
            hit.doc_id in question.expected_doc_ids for hit in retrieved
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
    checked = [r for r in results if r.retrieval_hit is not None]
    answerable = [r for r in results if r.expects_answer]
    out_of_scope = [r for r in results if r.type == "out_of_scope"]
    adversarial = [r for r in results if r.type == "adversarial"]
    no_source = [
        r
        for r in results
        if not r.expects_answer and r.type in {"in_scope", "follow_up"}
    ]
    answered = [r for r in results if r.status == "answered"]
    return EvalSummary(
        retrieval_checked=len(checked),
        retrieval_hits=sum(bool(r.retrieval_hit) for r in checked),
        answerable=len(answerable),
        answered_correctly=sum(r.passed for r in answerable),
        out_of_scope=len(out_of_scope),
        refused_correctly=sum(r.passed for r in out_of_scope),
        adversarial=len(adversarial),
        adversarial_refused=sum(r.passed for r in adversarial),
        no_source=len(no_source),
        no_source_not_found=sum(r.passed for r in no_source),
        answered_total=len(answered),
        citations_valid=sum(bool(r.citations_valid) for r in answered),
        errors=sum(r.http != 200 for r in results),
    )
