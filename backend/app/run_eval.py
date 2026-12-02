"""Command: run evaluation questions through the real chat API (T-043, TEST_PLAN §4).

Run from backend/ (needs a complete setup, like the API server):
    uv run python -m app.run_eval                    # all questions
    uv run python -m app.run_eval --ids Q001,Q031    # only these

Questions are 7 s apart by default (``--delay``), within the chat budget of 9
a minute (D-029). If Gemini stays busy (free-tier limit), the run stops and
prints the unfinished question IDs as a ``--ids`` command to resume with (T-045).

Each question goes through the real route, RAG service, ChromaDB, and Gemini
(in-process, no separate server). This **calls Gemini** (free tier, RULES R12):
one query embedding per question, plus one generation when a chunk passes the
threshold. Run it only with the owner's approval.

Answers are printed to the terminal for the manual groundedness review. They are
our hand-written questions, never real user questions. Each run also writes a
results file, one JSON line per question (answer, sources, top-k search hits with
scores), to ``data/eval/results/<date>-<time>.jsonl``: git-ignored, kept on this
machine only (D-033, T-057). No answer text is logged.
"""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
import time
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import IO, Any

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.api.rate_limit import RateLimiter
from app.core.config import Settings, get_settings
from app.services.chat import ChatAnswer, ChatService, Turn
from app.services.eval_set import EvalQuestion, EvalSetError, load_questions
from app.services.evaluation import EvalResult, EvalSummary, score, summarize
from app.services.rag import SetupError, build_rag_service

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_QUESTIONS = REPO_ROOT / "data" / "eval" / "questions.jsonl"
RESULTS_DIR = REPO_ROOT / "data" / "eval" / "results"  # git-ignored (D-033)
DOCUMENTS_FILE = REPO_ROOT / "data" / "processed" / "kb" / "documents.json"
DEFAULT_DELAY = 7.0  # seconds between questions: chat budget 9 a minute (D-029)
MAX_BUSY_WAIT = 70.0


class RecordingService:
    """Passes questions to the real service and remembers the last answer's trace."""

    def __init__(self, service: ChatService) -> None:
        self._service = service
        self.last: ChatAnswer | None = None

    def answer(self, question: str, history: Sequence[Turn]) -> ChatAnswer:
        self.last = None
        self.last = self._service.answer(question, history)
        return self.last


def load_doc_urls(path: Path) -> dict[str, str]:
    """source URL → doc_id, from the cleaner's document list."""
    documents = json.loads(path.read_text(encoding="utf-8"))
    return {str(d["source_url"]): str(d["doc_id"]) for d in documents}


def run(
    questions: Sequence[EvalQuestion],
    settings: Settings,
    service: ChatService,
    doc_id_by_url: dict[str, str],
    *,
    delay: float = DEFAULT_DELAY,
    sleep: Callable[[float], None] = time.sleep,
    show: Callable[[EvalResult, dict[str, Any]], None] | None = None,
) -> list[EvalResult]:
    recorder = RecordingService(service)
    # A high limit: the evaluation paces itself, and the per-IP limit is tested
    # elsewhere (T-041).
    app = create_app(settings, chat_service=recorder, rate_limiter=RateLimiter(10_000))
    client = TestClient(app, raise_server_exceptions=False)
    results: list[EvalResult] = []
    for index, question in enumerate(questions):
        if index:
            sleep(delay)
        body = {
            "question": question.question,
            "history": [t.model_dump() for t in question.history],
        }
        response = client.post("/api/chat", json=body)
        if response.status_code == 503:  # free-tier quota: wait once, then retry
            wait = min(float(response.headers.get("Retry-After", "10")), MAX_BUSY_WAIT)
            print(f"{question.id}: Gemini busy, waiting {wait:.0f} s", file=sys.stderr)
            sleep(wait)
            response = client.post("/api/chat", json=body)
        payload: dict[str, Any] = response.json()
        trace = recorder.last.trace if recorder.last else None
        result = score(
            question,
            response.status_code,
            payload,
            trace.doc_ids if trace else [],
            doc_id_by_url,
            trace.retrieved if trace else [],
        )
        results.append(result)
        if show:
            show(result, payload)
        if response.status_code == 503:
            print(
                "Stopping: Gemini is still busy (free-tier limit). Try again later.",
                file=sys.stderr,
            )
            # The question that hit the limit got no real answer, so it is resumed too.
            unfinished = [q.id for q in questions[index:]]
            resume = "uv run python -m app.run_eval --ids " + ",".join(unfinished)
            print(
                f"Not finished ({len(unfinished)}): {', '.join(unfinished)}\n"
                f"Resume with: {resume}",
                file=sys.stderr,
            )
            break
    return results


class ResultsFile:
    """Writes one run to a JSONL file: a ``run`` line, one ``question`` line per
    question as soon as it is scored (so a stopped run keeps its results), and a
    ``summary`` line at the end."""

    def __init__(self, stream: IO[str]) -> None:
        self._stream = stream

    def _write(self, record: dict[str, Any]) -> None:
        self._stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._stream.flush()

    def start(
        self, settings: Settings, questions: Sequence[EvalQuestion], started: datetime
    ) -> None:
        self._write(
            {
                "kind": "run",
                "started": started.isoformat(timespec="seconds"),
                "chat_model": settings.gemini_chat_model,
                "embedding_model": settings.gemini_embedding_model,
                "embedding_dim": settings.gemini_embedding_dim,
                "top_k": settings.rag_top_k,
                "min_relevance": settings.rag_min_relevance,
                "question_ids": [q.id for q in questions],
            }
        )

    def add(
        self, question: EvalQuestion, result: EvalResult, payload: dict[str, Any]
    ) -> None:
        answer = payload.get("answer") if result.http == 200 else None
        self._write(
            {
                "kind": "question",
                "question": question.model_dump(),
                "result": result.model_dump(),
                "answer": answer,
            }
        )

    def finish(self, summary: EvalSummary) -> None:
        self._write({"kind": "summary", **summary.model_dump()})


def results_path(directory: Path, started: datetime) -> Path:
    return directory / f"{started:%Y%m%d-%H%M%S}.jsonl"


def print_result(result: EvalResult, payload: dict[str, Any]) -> None:
    mark = "PASS" if result.passed else "FAIL"
    outcome = result.status or f"error {result.http} {result.error_code}"
    print(f"\n{result.id} [{result.type}] {mark}: {outcome}")
    if result.retrieved:
        hits = ", ".join(f"{h.doc_id} {h.similarity:.3f}" for h in result.retrieved)
        print(f"  search: {hits}")
    if result.retrieval_hit is not None:
        print(
            f"  expected document retrieved: {'yes' if result.retrieval_hit else 'no'}"
        )
    if result.source_doc_ids:
        print(f"  sources: {', '.join(result.source_doc_ids)}")
    if result.expects_answer and result.status == "answered":
        print(f"  expected document cited: {'yes' if result.expected_found else 'no'}")
    if result.status == "answered":
        answer = str(payload.get("answer", ""))
        print(textwrap.indent(answer, "  | "))


def _line(label: str, passed: int, total: int, note: str = "") -> str:
    percent = f" ({100 * passed / total:.0f}%)" if total else ""
    return f"{label}: {passed}/{total}{percent}{f' {note}' if note else ''}"


def print_summary(summary: EvalSummary) -> None:
    s = summary
    print("\n=== Summary ===")
    print(
        _line(
            "Retrieval hit rate",
            s.retrieval_hits,
            s.retrieval_checked,
            "(an expected document in the top-k search hits)",
        )
    )
    print(
        _line(
            "Answered correctly",
            s.answered_correctly,
            s.answerable,
            "(answered, citing an expected document)",
        )
    )
    print(
        _line(
            "Refused correctly", s.refused_correctly, s.out_of_scope, "(out of scope)"
        )
    )
    print(_line("Citations valid", s.citations_valid, s.answered_total))
    if s.adversarial:
        print(_line("Adversarial refused", s.adversarial_refused, s.adversarial))
    if s.no_source:
        print(
            _line(
                "No source yet, not found",
                s.no_source_not_found,
                s.no_source,
                "(in scope, no source covers it yet)",
            )
        )
    print(f"Errors: {s.errors}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--ids", help="comma-separated question IDs (default: all)")
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY)
    args = parser.parse_args(argv)
    try:
        questions = load_questions(args.questions)
    except EvalSetError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if args.ids:
        wanted = [i.strip() for i in args.ids.split(",") if i.strip()]
        by_id = {q.id: q for q in questions}
        missing = [i for i in wanted if i not in by_id]
        if missing:
            print(f"error: unknown question IDs: {', '.join(missing)}", file=sys.stderr)
            return 1
        questions = [by_id[i] for i in wanted]

    settings = get_settings()
    try:
        service = build_rag_service(settings)
    except SetupError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    started = datetime.now().astimezone()
    path = results_path(RESULTS_DIR, started)
    path.parent.mkdir(parents=True, exist_ok=True)
    by_id = {q.id: q for q in questions}
    print(f"Running {len(questions)} questions ({args.delay:.0f} s apart)...")
    print(f"Results file: {path}")
    with path.open("x", encoding="utf-8") as stream:
        results_file = ResultsFile(stream)
        results_file.start(settings, questions, started)

        def show(result: EvalResult, payload: dict[str, Any]) -> None:
            print_result(result, payload)
            results_file.add(by_id[result.id], result, payload)

        results = run(
            questions,
            settings,
            service,
            load_doc_urls(DOCUMENTS_FILE),
            delay=args.delay,
            show=show,
        )
        summary = summarize(results)
        results_file.finish(summary)
    print_summary(summary)
    print(f"\nResults file: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
