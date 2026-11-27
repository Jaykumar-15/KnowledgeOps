"""Startup checks for the real RAG service and settings parsing (T-040).

Offline: the checks that fail before the vector store is opened. The store checks
and a full request against a real ChromaDB are in test_rag_integration.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from app.core.config import Settings
from app.services.rag import SetupError, build_rag_service

FAKE_KEY = "fake-secret-key-CANARY"


class OfflineSettings(Settings):
    model_config = SettingsConfigDict(
        env_file=None, extra="ignore", env_ignore_empty=True
    )


def test_missing_threshold_refuses_to_start(tmp_path: Path) -> None:
    settings = OfflineSettings(
        gemini_api_key=SecretStr(FAKE_KEY), chroma_persist_dir=tmp_path
    )
    with pytest.raises(SetupError, match="RAG_MIN_RELEVANCE is not set") as caught:
        build_rag_service(settings)
    assert FAKE_KEY not in str(caught.value)
    assert not any(tmp_path.iterdir())  # the store was not opened


def test_missing_key_refuses_to_start(tmp_path: Path) -> None:
    settings = OfflineSettings(rag_min_relevance=0.65, chroma_persist_dir=tmp_path)
    with pytest.raises(SetupError, match="GEMINI_API_KEY is not set"):
        build_rag_service(settings)


@pytest.mark.parametrize("value", [-0.1, 1.01])
def test_threshold_must_be_between_0_and_1(value: float) -> None:
    with pytest.raises(ValueError, match="rag_min_relevance"):
        OfflineSettings(rag_min_relevance=value)


def test_empty_values_mean_not_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAG_MIN_RELEVANCE", "")
    monkeypatch.setenv("SUPPORT_URL", "")
    settings = OfflineSettings()
    assert settings.rag_min_relevance is None
    assert settings.support_url is None


def test_env_file_values_are_read(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text(
        "RAG_MIN_RELEVANCE=0.65\nSUPPORT_URL=\nGEMINI_API_KEY=\n", encoding="utf-8"
    )
    settings = Settings(_env_file=env)  # type: ignore[call-arg]
    assert settings.rag_min_relevance == 0.65
    assert settings.support_url is None
