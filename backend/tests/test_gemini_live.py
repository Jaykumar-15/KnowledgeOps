"""Live Gemini tests (T-028, T-036). Real API calls (free tier, RULES R12).

Run only with the owner's approval, from backend/:
    uv run pytest -m live
Needs GEMINI_API_KEY in the repository's .env file. Sends only short made-up texts.
"""

from __future__ import annotations

import math

import pytest

from app.core.config import Settings
from app.providers.gemini_chat import GeminiChat
from app.providers.gemini_embeddings import GeminiEmbedder

pytestmark = pytest.mark.live


def test_two_texts_give_two_separate_embeddings() -> None:
    settings = Settings()
    embedder = GeminiEmbedder.from_settings(settings)

    vectors = embedder.embed_documents(
        [("Sample", "How to reset a password."), ("Sample", "Where to park a car.")]
    )

    assert len(vectors) == 2  # not one combined embedding
    assert all(len(v) == settings.gemini_embedding_dim for v in vectors)
    assert vectors[0] != vectors[1]
    assert math.isclose(math.hypot(*vectors[0]), 1.0, rel_tol=1e-2)  # normalized


def test_chat_answers_from_the_given_context() -> None:
    chat = GeminiChat.from_settings(Settings())

    result = chat.generate(
        "Answer only from <context>. Cite the document number, for example [1].",
        "<context>\n[1] Sample guide\nThe sample library opens at 9:00.\n</context>"
        "\n\n<question>\nWhen does the sample library open?\n</question>",
    )

    assert "9" in result.text
    assert "[1]" in result.text
    assert result.output_tokens is not None
