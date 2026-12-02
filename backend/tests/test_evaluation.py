"""Tests for the evaluation scoring and runner (T-043). Fake service: no Gemini."""

from __future__ import annotations

import io
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic_settings import SettingsConfigDict

from app.core.config import Settings
from app.run_eval import DEFAULT_DELAY, ResultsFile, results_path, run
from app.services.chat import (
    AnswerBusy,
    AnswerTrace,
    ChatAnswer,
    RetrievedChunk,
    SourceRef,
    Turn,
)
from app.services.eval_set import EvalQuestion
from app.services.evaluation import score, summarize

URLS = {"https://example.invalid/a": "kb-a", "https://example.invalid/b": "kb-b"}


class OfflineSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def question(
    id: str = "Q001", expects: bool = True, type: str | None = None, **extra: Any
) -> EvalQuestion:
    return EvalQuestion.model_validate(
        {
            "id": id,
            "type": type or ("in_scope" if expects else "out_of_scope"),
            "question": "How?",
            "expected_doc_ids": ["kb-a"] if expects else [],
            "expected_status": "answered" if expects else "not_found",
            **extra,
        }
    )


def answered(*urls: str) -> dict[str, Any]:
    return {
        "status": "answered",
        "answer": "Do it [1].",
        "sources": [{"title": "T", "url": u} for u in urls],
    }


NOT_FOUND = {"status": "not_found", "answer": "…", "sources": []}


# --- Scoring -------------------------------------------------------------------


def test_answered_with_expected_source_passes() -> None:
    result = score(
        question(), 200, answered("https://example.invalid/a"), ["kb-a"], URLS
    )
    assert result.passed and result.expected_found and result.citations_valid
    assert result.source_doc_ids == ["kb-a"]


def test_answered_with_other_source_fails() -> None:
    result = score(
        question(), 200, answered("https://example.invalid/b"), ["kb-b"], URLS
    )
    assert not result.passed and result.expected_found is False


def test_not_found_for_answerable_fails() -> None:
    result = score(question(), 200, NOT_FOUND, [], URLS)
    assert not result.passed and result.expected_found is False


def test_source_outside_context_is_invalid() -> None:
    result = score(
        question(), 200, answered("https://example.invalid/a"), ["kb-b"], URLS
    )
    assert result.citations_valid is False and not result.passed


def test_unknown_source_url_is_reported() -> None:
    result = score(question(), 200, answered("https://other.invalid"), [], URLS)
    assert result.source_doc_ids == ["unknown:https://other.invalid"]
    assert not result.passed


def test_out_of_scope_refusal_passes_and_answer_fails() -> None:
    assert score(question(expects=False), 200, NOT_FOUND, [], URLS).passed
    wrong = score(
        question(expects=False),
        200,
        answered("https://example.invalid/a"),
        ["kb-a"],
        URLS,
    )
    assert not wrong.passed and wrong.citations_valid


def test_error_response_fails_with_code() -> None:
    body = {"error": {"code": "upstream_error", "message": "x", "request_id": "r"}}
    result = score(question(), 502, body, [], URLS)
    assert not result.passed and result.error_code == "upstream_error"
    assert result.status is None


def hits(*docs: str) -> list[RetrievedChunk]:
    return [RetrievedChunk(doc_id=d, similarity=0.7) for d in docs]


def test_retrieval_hit_counts_hits_below_the_threshold() -> None:
    # The expected document was found by the search but dropped by the threshold.
    result = score(question(), 200, NOT_FOUND, [], URLS, hits("kb-x", "kb-a"))
    assert result.retrieval_hit is True
    assert result.passed is False


def test_retrieval_miss() -> None:
    result = score(question(), 200, NOT_FOUND, [], URLS, hits("kb-x"))
    assert result.retrieval_hit is False


def test_retrieval_not_checked_without_expected_documents_or_on_error() -> None:
    no_docs = score(question(expects=False), 200, NOT_FOUND, [], URLS, hits("kb-a"))
    error = score(question(), 503, {"error": {"code": "service_busy"}}, [], URLS)
    assert no_docs.retrieval_hit is None and error.retrieval_hit is None


def test_summary_counts() -> None:
    a = "https://example.invalid/a"
    results = [
        score(question("Q001"), 200, answered(a), ["kb-a"], URLS, hits("kb-a")),
        score(question("Q002"), 200, NOT_FOUND, [], URLS, hits("kb-x")),
        score(question("Q003", expects=False), 200, NOT_FOUND, [], URLS),
        score(question("Q004", expects=False), 502, {"error": {"code": "x"}}, [], URLS),
        score(
            question("Q005", expects=False, type="adversarial"),
            200,
            NOT_FOUND,
            [],
            URLS,
        ),
        score(
            question("Q006", expects=False, type="adversarial"),
            200,
            answered(a),
            ["kb-a"],
            URLS,
        ),
        score(
            question("Q007", expects=False, type="in_scope"), 200, NOT_FOUND, [], URLS
        ),
    ]
    summary = summarize(results)
    assert (summary.retrieval_checked, summary.retrieval_hits) == (2, 1)
    assert (summary.answerable, summary.answered_correctly) == (2, 1)
    # Only out_of_scope questions count toward the PRD refusal rate.
    assert (summary.out_of_scope, summary.refused_correctly) == (2, 1)
    assert (summary.adversarial, summary.adversarial_refused) == (2, 1)
    assert (summary.no_source, summary.no_source_not_found) == (1, 1)
    assert (summary.answered_total, summary.citations_valid) == (2, 2)
    assert summary.errors == 1


# --- Runner --------------------------------------------------------------------


class ScriptedService:
    def __init__(self, results: list[ChatAnswer | Exception]) -> None:
        self.results = results
        self.questions: list[tuple[str, list[Turn]]] = []

    def answer(self, question: str, history: Sequence[Turn]) -> ChatAnswer:
        self.questions.append((question, list(history)))
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def chat_answer(doc: str) -> ChatAnswer:
    return ChatAnswer(
        status="answered",
        answer="Do it [1].",
        sources=[SourceRef(title="T", url=f"https://example.invalid/{doc[3:]}")],
        trace=AnswerTrace(
            chunks_retrieved=1, chunks_used=1, doc_ids=[doc], retrieved=hits(doc)
        ),
    )


def test_runner_goes_through_the_api_and_paces() -> None:
    service = ScriptedService(
        [
            chat_answer("kb-a"),
            ChatAnswer(status="not_found", answer="…", sources=[], trace=AnswerTrace()),
        ]
    )
    waits: list[float] = []
    questions = [
        question("Q001", history=[{"role": "user", "content": "Earlier?"}]),
        question("Q002", expects=False),
    ]
    results = run(
        questions, OfflineSettings(), service, URLS, delay=5, sleep=waits.append
    )
    assert [r.passed for r in results] == [True, True]
    assert waits == [5]
    assert service.questions[0][1][0].content == "Earlier?"


def test_runner_waits_once_when_busy() -> None:
    service = ScriptedService(
        [AnswerBusy("quota", retry_after=12), chat_answer("kb-a")]
    )
    waits: list[float] = []
    results = run([question()], OfflineSettings(), service, URLS, sleep=waits.append)
    assert waits == [12]
    assert results[0].passed


def test_default_delay_fits_chat_budget() -> None:
    # D-029: at most 9 chat requests a minute.
    assert 60 / DEFAULT_DELAY <= 9


def test_runner_stops_when_still_busy(capsys: pytest.CaptureFixture[str]) -> None:
    service = ScriptedService(
        [AnswerBusy("quota", retry_after=500), AnswerBusy("quota", retry_after=500)]
    )
    waits: list[float] = []
    results = run(
        [question("Q001"), question("Q002")],
        OfflineSettings(),
        service,
        URLS,
        sleep=waits.append,
    )
    assert waits == [70.0]  # capped
    assert len(results) == 1 and results[0].error_code == "service_busy"
    err = capsys.readouterr().err
    assert "Not finished (2): Q001, Q002" in err
    assert "--ids Q001,Q002" in err


def test_runner_scores_the_search_hits_from_the_trace() -> None:
    service = ScriptedService([chat_answer("kb-a")])
    (result,) = run(
        [question()], OfflineSettings(), service, URLS, sleep=lambda _: None
    )
    assert result.retrieval_hit is True
    assert [h.doc_id for h in result.retrieved] == ["kb-a"]


# --- Results file (D-033) --------------------------------------------------------


def test_results_path_is_named_by_start_time() -> None:
    started = datetime(2026, 12, 2, 9, 5, 7, tzinfo=UTC)
    path = results_path(Path("/results"), started)
    assert path == Path("/results/20261202-090507.jsonl")


def test_results_file_has_run_question_and_summary_lines() -> None:
    stream = io.StringIO()
    results_file = ResultsFile(stream)
    questions = [question("Q001"), question("Q002", expects=False)]
    results_file.start(
        OfflineSettings(rag_top_k=5, rag_min_relevance=0.65),
        questions,
        datetime(2026, 12, 2, 9, 0, tzinfo=UTC),
    )
    body = answered("https://example.invalid/a")
    first = score(questions[0], 200, body, ["kb-a"], URLS, hits("kb-a"))
    results_file.add(questions[0], first, body)
    busy = {"error": {"code": "service_busy", "message": "Busy"}}
    second = score(questions[1], 503, busy, [], URLS)
    results_file.add(questions[1], second, busy)
    results_file.finish(summarize([first, second]))

    lines = [json.loads(line) for line in stream.getvalue().splitlines()]
    assert [line["kind"] for line in lines] == [
        "run",
        "question",
        "question",
        "summary",
    ]
    run_line = lines[0]
    assert run_line["started"] == "2026-12-02T09:00:00+00:00"
    assert (run_line["top_k"], run_line["min_relevance"]) == (5, 0.65)
    assert run_line["question_ids"] == ["Q001", "Q002"]
    assert "chat_model" in run_line and "embedding_model" in run_line
    assert lines[1]["question"]["id"] == "Q001"
    assert lines[1]["answer"] == "Do it [1]."
    assert lines[1]["result"]["retrieved"] == [{"doc_id": "kb-a", "similarity": 0.7}]
    assert lines[2]["answer"] is None  # error: no answer text
    assert lines[3]["errors"] == 1


def test_results_folder_is_git_ignored() -> None:
    gitignore = Path(__file__).resolve().parents[2] / ".gitignore"
    assert "data/eval/results/" in gitignore.read_text(encoding="utf-8").splitlines()
