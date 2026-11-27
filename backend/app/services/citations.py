"""Checks the model's citations and builds the sources list (T-037, DESIGN §6).

Pure functions. The model may only point at context numbers; the server decides
what is shown (ARCHITECTURE §7.4, "Server-side citations"):

1. ``NOT_FOUND`` anywhere in the answer → not found.
2. Citations ``[n]`` and ``[n, m]`` are read; a number with no matching chunk is
   removed (attack A7).
3. No valid citation left → not found. An uncited answer is never shown.
4. Each cited **document** is listed once, in order of first citation, with its
   title and link from chunk metadata (never from model text). Citations are
   **renumbered** so ``[k]`` in the answer is entry ``k`` of the sources list;
   two chunks of the same document get the same number.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.services.chat import ChatAnswer, SourceRef
from app.services.prompt import CITATION, ContextChunk

NOT_FOUND_MESSAGE = (
    "I couldn't find this in the approved university documentation. Please check "
    "the official university resources or contact the relevant support team."
)  # DESIGN §9

_NOT_FOUND = re.compile(r"\bNOT_FOUND\b")
_REMOVED = "\x00"  # marks a removed citation while the text is tidied
# A removed citation before punctuation or a line end: drop the space before it.
_REMOVED_BEFORE_END = re.compile(r"[ \t]*\x00+(?=[.,;:!?)]|$)", re.MULTILINE)
# A removed citation between words: leave one space.
_REMOVED_BETWEEN = re.compile(r"(?<=\S)[ \t]*\x00+[ \t]*(?=\S)")
_ADJACENT_SAME = re.compile(r"\[(\d+)\](?:\s*\[\1\])+")


def not_found() -> ChatAnswer:
    return ChatAnswer(status="not_found", answer=NOT_FOUND_MESSAGE, sources=[])


def process_answer(text: str, chunks: Sequence[ContextChunk]) -> ChatAnswer:
    if _NOT_FOUND.search(text):
        return not_found()

    text = text.replace(_REMOVED, "")
    source_of_doc: dict[str, int] = {}  # doc_id -> 1-based source number
    sources: list[SourceRef] = []

    def renumber(match: re.Match[str]) -> str:
        numbers: list[int] = []
        for part in match.group(1).split(","):
            index = int(part) - 1
            if not 0 <= index < len(chunks):
                continue  # invalid: not a context number
            chunk = chunks[index]
            if chunk.doc_id not in source_of_doc:
                sources.append(SourceRef(title=chunk.title, url=chunk.source_url))
                source_of_doc[chunk.doc_id] = len(sources)
            number = source_of_doc[chunk.doc_id]
            if number not in numbers:
                numbers.append(number)
        if not numbers:
            return _REMOVED
        return "".join(f"[{n}]" for n in numbers)

    text = CITATION.sub(renumber, text)
    if not sources:
        return not_found()

    text = _REMOVED_BEFORE_END.sub("", text)
    text = _REMOVED_BETWEEN.sub(" ", text)
    text = text.replace(_REMOVED, "")
    text = _ADJACENT_SAME.sub(r"[\1]", text)
    return ChatAnswer(status="answered", answer=text.strip(), sources=sources)
