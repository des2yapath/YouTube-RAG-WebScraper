"""Shared pytest fixtures and test configuration.

Environment variables are set *before* the app is imported so the cached
``Settings`` instance is hermetic: a temporary data directory, a tiny
deterministic hashing embedder, and the extractive answerer (no network, no
API keys).
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

_TMP_DATA_DIR = Path(tempfile.mkdtemp(prefix="ytrag-test-"))

os.environ["ENVIRONMENT"] = "test"
os.environ["EMBEDDING_PROVIDER"] = "hashing"
os.environ["LLM_PROVIDER"] = "extractive"
os.environ["EMBEDDING_DIM"] = "128"
os.environ["DATA_DIR"] = str(_TMP_DATA_DIR)


@pytest.fixture
def settings():
    from app.config import get_settings

    return get_settings()


@pytest.fixture
def embedder():
    from app.services.rag.embeddings import HashingEmbedder

    return HashingEmbedder(dim=128)


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
