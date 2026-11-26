"""Live Gemini embedding test (T-028). Real API call: costs money.

Run only with the owner's approval, from backend/:
    uv run pytest -m live
Needs GEMINI_API_KEY in the repository's .env file. Sends two short made-up texts.
"""

from __future__ import annotations

import math

import pytest

from app.core.config import Settings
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
