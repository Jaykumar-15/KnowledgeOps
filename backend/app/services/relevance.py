"""Measures retrieval similarity to choose ``RAG_MIN_RELEVANCE`` (T-039, DESIGN §4).

For each question it runs the real retrieval path (follow-up query, ``public``
filter, top-k) without generation, and records:

- the best similarity of any chunk (what the threshold is compared with);
- the rank and similarity of the first chunk from an expected document.

The summary compares in-scope questions (similarity of the right document) with
out-of-scope ones (best similarity of anything).
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence

from pydantic import BaseModel

from app.services.eval_set import EvalQuestion
from app.services.rag import ACCESS_LEVEL, ChunkSearch, QueryEmbedder, retrieval_query


class Measurement(BaseModel):
    id: str
    type: str
    expects_answer: bool
    top_similarity: float | None  # None: the search returned nothing
    top_doc_id: str | None
    expected_rank: int | None  # 1-based; None: no expected document in the top-k
    expected_similarity: float | None


class Summary(BaseModel):
    answerable: int
    found_in_top_k: int
    answerable_min: float | None  # lowest similarity of the right document
    answerable_median: float | None
    unanswerable: int
    unanswerable_max: float | None  # highest best similarity of any chunk
    unanswerable_median: float | None
    separated: bool
    suggested: float | None
    unanswerable_passing: int  # out-of-scope questions at or above ``suggested``
    answerable_dropped: int  # found in-scope questions below ``suggested``


def measure(
    questions: Sequence[EvalQuestion],
    embedder: QueryEmbedder,
    store: ChunkSearch,
    top_k: int,
) -> list[Measurement]:
    results: list[Measurement] = []
    for question in questions:
        vector = embedder.embed_query(
            retrieval_query(question.question, question.history)
        )
        hits = store.search(vector, top_k=top_k, access_level=ACCESS_LEVEL)
        expected = set(question.expected_doc_ids)
        rank = next(
            (i for i, hit in enumerate(hits, 1) if hit.chunk.doc_id in expected), None
        )
        results.append(
            Measurement(
                id=question.id,
                type=question.type,
                expects_answer=question.expected_status == "answered",
                top_similarity=hits[0].similarity if hits else None,
                top_doc_id=hits[0].chunk.doc_id if hits else None,
                expected_rank=rank,
                expected_similarity=hits[rank - 1].similarity if rank else None,
            )
        )
    return results


def summarize(measurements: Sequence[Measurement]) -> Summary:
    """Suggest a threshold: the midpoint if the groups are separated; otherwise
    just below the lowest in-scope similarity, keeping every found question."""
    answerable = [m for m in measurements if m.expects_answer]
    unanswerable = [m for m in measurements if not m.expects_answer]
    good = [
        m.expected_similarity for m in answerable if m.expected_similarity is not None
    ]
    bad = [m.top_similarity or 0.0 for m in unanswerable]

    low = min(good) if good else None
    high = max(bad) if bad else None
    separated = low is not None and high is not None and high < low
    suggested: float | None = None
    if low is not None and high is not None:
        if separated:
            suggested = round((low + high) / 2, 2)
        else:
            suggested = math.floor(low * 100) / 100
    elif low is not None:
        suggested = math.floor(low * 100) / 100

    return Summary(
        answerable=len(answerable),
        found_in_top_k=len(good),
        answerable_min=low,
        answerable_median=statistics.median(good) if good else None,
        unanswerable=len(unanswerable),
        unanswerable_max=high,
        unanswerable_median=statistics.median(bad) if bad else None,
        separated=separated,
        suggested=suggested,
        unanswerable_passing=(
            sum(b >= suggested for b in bad) if suggested is not None else 0
        ),
        answerable_dropped=(
            sum(g < suggested for g in good) if suggested is not None else 0
        ),
    )
