"""Command: measure retrieval similarity to choose RAG_MIN_RELEVANCE (T-039).

Run from backend/ after ingestion:
    uv run python -m app.measure_relevance

Embeds each question in ``data/eval/questions.jsonl`` (one Gemini embedding call
each, free tier, RULES R12; no generation) and searches the stored collection the
way the chat API does. Prints one line per question and a summary. Writes nothing.
The questions are hand-written test questions, never real user questions.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.core.config import get_settings
from app.providers.chroma_store import VectorStoreError
from app.providers.gemini_embeddings import EmbeddingError, GeminiEmbedder
from app.services.eval_set import EvalSetError, load_questions
from app.services.relevance import Measurement, Summary, measure, summarize
from app.services.stores import open_store

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_QUESTIONS = REPO_ROOT / "data" / "eval" / "questions.jsonl"


def _num(value: float | None) -> str:
    return "  -  " if value is None else f"{value:.3f}"


def print_measurements(measurements: list[Measurement]) -> None:
    print(f"{'id':<5} {'type':<13} {'top':>6} {'top doc':<9} {'rank':>4} {'right':>6}")
    for m in measurements:
        rank = "-" if m.expected_rank is None else str(m.expected_rank)
        print(
            f"{m.id:<5} {m.type:<13} {_num(m.top_similarity):>6} "
            f"{m.top_doc_id or '-':<9} {rank:>4} {_num(m.expected_similarity):>6}"
        )


def print_summary(summary: Summary, top_k: int) -> None:
    print()
    print(
        f"Answerable: {summary.answerable}; right document in top {top_k}: "
        f"{summary.found_in_top_k}"
    )
    print(
        f"  right-document similarity: min {_num(summary.answerable_min)}, "
        f"median {_num(summary.answerable_median)}"
    )
    print(f"Out of scope: {summary.unanswerable}")
    print(
        f"  best similarity: max {_num(summary.unanswerable_max)}, "
        f"median {_num(summary.unanswerable_median)}"
    )
    print(f"Groups separated: {'yes' if summary.separated else 'no (they overlap)'}")
    print(f"Suggested RAG_MIN_RELEVANCE: {_num(summary.suggested)}")
    print(
        f"  at that value: {summary.unanswerable_passing} out-of-scope would reach "
        f"Gemini; {summary.answerable_dropped} answerable would be 'not found'"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--top-k", type=int, default=None)
    args = parser.parse_args(argv)
    settings = get_settings()
    top_k = args.top_k or settings.rag_top_k
    try:
        questions = load_questions(args.questions)
        store = open_store(settings)
        embedder = GeminiEmbedder.from_settings(settings)
        measurements = measure(questions, embedder, store, top_k)
    except (EvalSetError, VectorStoreError, EmbeddingError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print_measurements(measurements)
    print_summary(summarize(measurements), top_k)
    return 0


if __name__ == "__main__":
    sys.exit(main())
