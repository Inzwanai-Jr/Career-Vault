"""Test configuration and fixtures."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from unittest.mock import MagicMock, patch

import pytest
from main import app
from models import (
    AtomEmbeddingTable,
    AtomTable,
    Certification,
    Education,
    GeneratedDocument,
    JobCard,
    ProfileFile,
    UserProfile,
    VerificationResult,
)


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
        mock_response.data = [MagicMock(embedding=[0.1] * dimensions) for _ in texts]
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
        self._profiles: dict[str, UserProfile] = {}
        self._educations: dict[str, Education] = {}
        self._certifications: dict[str, Certification] = {}
        self._profile_files: dict[str, ProfileFile] = {}
        self._job_cards: dict[str, JobCard] = {}
        self._verification_results: dict[str, VerificationResult] = {}
        self._generated_documents: dict[str, GeneratedDocument] = {}
        self._committed = False

    def _get_store(self, model):
        """Get the appropriate storage dict for a model."""
        if model == AtomTable:
            return self._atoms
        elif model == AtomEmbeddingTable:
            return self._embeddings
        elif model == UserProfile:
            return self._profiles
        elif model == Education:
            return self._educations
        elif model == Certification:
            return self._certifications
        elif model == ProfileFile:
            return self._profile_files
        elif model == JobCard:
            return self._job_cards
        elif model == VerificationResult:
            return self._verification_results
        elif model == GeneratedDocument:
            return self._generated_documents
        return {}

    def _get_table_name(self, model):
        """Get table name for a model."""
        if hasattr(model, "__tablename__"):
            return model.__tablename__
        return model.__name__.lower()

    async def execute(self, stmt, *args, **kwargs):
        """Mock execute for select statements and raw SQL."""
        stmt_str = str(stmt)

        # Handle raw SQL for cosine similarity
        if "cosine" in stmt_str.lower() or "<=>" in stmt_str or "similarity" in stmt_str.lower():
            # Return mock similarity result (1.0 for identical vectors)
            mock_result = MagicMock()
            mock_result.first.return_value = MagicMock(similarity=1.0)
            return mock_result

        # Handle ORM select statements - check for each table
        for model in [
            AtomTable,
            AtomEmbeddingTable,
            UserProfile,
            Education,
            Certification,
            ProfileFile,
            JobCard,
            VerificationResult,
            GeneratedDocument,
        ]:
            table_name = self._get_table_name(model)
            if table_name in stmt_str or model.__name__ in stmt_str:
                store = self._get_store(model)
                mock_result = MagicMock()
                mock_result.scalars.return_value.all.return_value = list(store.values())
                mock_result.scalars.return_value.first.return_value = (
                    next(iter(store.values())) if store else None
                )
                mock_result.scalars.return_value.scalar_one_or_none.return_value = (
                    next(iter(store.values())) if store else None
                )
                mock_result.first.return_value = next(iter(store.values())) if store else None
                mock_result.scalar_one_or_none.return_value = (
                    next(iter(store.values())) if store else None
                )
                return mock_result

        return MagicMock()

    async def get(self, model, ident):
        """Mock get by primary key."""
        store = self._get_store(model)
        return store.get(str(ident))

    def add(self, obj):
        """Mock add."""
        for model, store in [
            (AtomTable, self._atoms),
            (AtomEmbeddingTable, self._embeddings),
            (UserProfile, self._profiles),
            (Education, self._educations),
            (Certification, self._certifications),
            (ProfileFile, self._profile_files),
            (JobCard, self._job_cards),
            (VerificationResult, self._verification_results),
            (GeneratedDocument, self._generated_documents),
        ]:
            if isinstance(obj, model):
                key = str(obj.id) if hasattr(obj, "id") else str(obj.atom_id)
                store[key] = obj
                break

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
        for model, store in [
            (AtomTable, self._atoms),
            (AtomEmbeddingTable, self._embeddings),
            (UserProfile, self._profiles),
            (Education, self._educations),
            (Certification, self._certifications),
            (ProfileFile, self._profile_files),
            (JobCard, self._job_cards),
            (VerificationResult, self._verification_results),
            (GeneratedDocument, self._generated_documents),
        ]:
            if isinstance(obj, model):
                key = str(obj.id) if hasattr(obj, "id") else str(obj.atom_id)
                store.pop(key, None)
                break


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
