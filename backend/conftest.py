"""Test configuration and fixtures."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from unittest.mock import MagicMock, patch

import pytest

from main import app
from models import AtomEmbeddingTable, AtomTable


class MockOpenAIClient:
    """Mock AsyncOpenAI client for testing."""

    def __init__(self):
        self.embeddings = MockEmbeddings()


class MockEmbeddings:
    """Mock embeddings API."""

    async def create(self, model: str, input, dimensions: int):
        """Mock embeddings.create to return fixed embeddings."""
        # Handle both single string and list of strings
        if isinstance(input, str):
            texts = [input]
        else:
            texts = input

        # Create mock response
        mock_response = MagicMock()
        mock_response.data = [
            MagicMock(embedding=[0.1] * dimensions)
            for _ in texts
        ]
        return mock_response


@pytest.fixture(autouse=True)
def mock_openai_client() -> AsyncGenerator[None, None]:
    """Mock get_openai_client to return a mock client."""
    mock_client = MockOpenAIClient()

    with patch("services.embedding.get_openai_client", return_value=mock_client):
        yield


@pytest.fixture(autouse=True)
def mock_embedding_storage() -> AsyncGenerator[None, None]:
    """Mock embedding storage format functions."""
    with patch("services.embedding.format_embedding_for_storage") as mock_format:
        mock_format.return_value = "[" + ",".join(["0.1"] * 1536) + "]"
        yield


class MockAsyncSession:
    """Mock AsyncSession for testing without a real database."""

    def __init__(self):
        self._atoms: dict[str, AtomTable] = {}
        self._embeddings: dict[str, AtomEmbeddingTable] = {}
        self._committed = False

    async def execute(self, stmt, *args, **kwargs):
        """Mock execute for select statements and raw SQL."""
        stmt_str = str(stmt)

        # Handle raw SQL for cosine similarity
        if "cosine" in stmt_str.lower() or "<=>" in stmt_str or "similarity" in stmt_str.lower():
            # Return mock similarity result (1.0 for identical vectors)
            mock_result = MagicMock()
            mock_result.first.return_value = MagicMock(similarity=1.0)
            return mock_result

        # Handle ORM select statements
        if "AtomTable" in stmt_str or "atoms" in stmt_str:
            # Return all atoms
            mock_result = MagicMock()
            mock_result.scalars.return_value.all.return_value = list(self._atoms.values())
            return mock_result
        elif "AtomEmbeddingTable" in stmt_str or "atom_embeddings" in stmt_str:
            # Return embedding for specific atom_id
            mock_result = MagicMock()
            # Check if there's an embedding for this atom
            # The query is: select(AtomEmbeddingTable).where(AtomEmbeddingTable.atom_id == atom.id)
            # We need to extract atom_id from the query, but for simplicity just check if we have any embeddings
            if self._embeddings:
                # Return the first embedding
                first_embedding = next(iter(self._embeddings.values()))
                mock_result.scalars.return_value.first.return_value = first_embedding
            else:
                mock_result.scalars.return_value.first.return_value = None
            mock_result.first.return_value = None
            return mock_result
        return MagicMock()

    async def get(self, model, ident):
        """Mock get by primary key."""
        if model == AtomTable:
            return self._atoms.get(str(ident))
        return None

    def add(self, obj):
        """Mock add."""
        if isinstance(obj, AtomTable):
            self._atoms[str(obj.id)] = obj
        elif isinstance(obj, AtomEmbeddingTable):
            self._embeddings[str(obj.atom_id)] = obj

    async def flush(self):
        """Mock flush."""

    async def refresh(self, obj):
        """Mock refresh."""

    async def commit(self):
        """Mock commit."""
        self._committed = True

    async def rollback(self):
        """Mock rollback."""

    async def close(self):
        """Mock close."""

    async def delete(self, obj):
        """Mock delete."""
        if isinstance(obj, AtomTable) and str(obj.id) in self._atoms:
            del self._atoms[str(obj.id)]


@pytest.fixture(autouse=True)
def mock_db_session() -> AsyncGenerator[None, None]:
    """Override FastAPI database dependency with mock session."""
    mock_session = MockAsyncSession()

    async def override_get_session():
        yield mock_session

    app.dependency_overrides = {}
    from database import get_session
    app.dependency_overrides[get_session] = override_get_session

    yield

    # Cleanup
    app.dependency_overrides = {}