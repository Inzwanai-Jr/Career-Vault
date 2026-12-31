"""Test configuration and fixtures."""

from __future__ import annotations

import re
from collections.abc import AsyncGenerator
from unittest.mock import MagicMock, patch

import pytest
from main import app
from models import (
    AnalyticsEventTable,
    AtomEmbeddingTable,
    AtomTable,
    Certification,
    Education,
    EmailVerificationToken,
    GeneratedDocument,
    GuestSessionTable,
    JobCard,
    ProfileFile,
    SessionTable,
    UserProfile,
    UserTable,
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
        self._users: dict[str, UserTable] = {}
        self._sessions: dict[str, SessionTable] = {}
        self._profiles: dict[str, UserProfile] = {}
        self._educations: dict[str, Education] = {}
        self._certifications: dict[str, Certification] = {}
        self._profile_files: dict[str, ProfileFile] = {}
        self._job_cards: dict[str, JobCard] = {}
        self._verification_results: dict[str, VerificationResult] = {}
        self._generated_documents: dict[str, GeneratedDocument] = {}
        self._email_verification_tokens: dict[str, EmailVerificationToken] = {}
        self._guest_sessions: dict[str, GuestSessionTable] = {}
        self._analytics_events: dict[str, AnalyticsEventTable] = {}
        self._committed = False

    def _get_store(self, model):
        """Get the appropriate storage dict for a model."""
        if model == AtomTable:
            return self._atoms
        elif model == AtomEmbeddingTable:
            return self._embeddings
        elif model == UserTable:
            return self._users
        elif model == SessionTable:
            return self._sessions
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
        elif model == EmailVerificationToken:
            return self._email_verification_tokens
        elif model == GuestSessionTable:
            return self._guest_sessions
        elif model == AnalyticsEventTable:
            return self._analytics_events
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

        # Handle ORM UPDATE statements - return rowcount of matched rows
        if stmt_str.upper().startswith("UPDATE"):
            for model in [
                AtomTable,
                AtomEmbeddingTable,
                UserTable,
                SessionTable,
                UserProfile,
                Education,
                Certification,
                ProfileFile,
                JobCard,
                VerificationResult,
                GeneratedDocument,
                EmailVerificationToken,
                GuestSessionTable,
                AnalyticsEventTable,
            ]:
                table_name = self._get_table_name(model)
                if (
                    re.search(r"\b" + re.escape(table_name) + r"\b", stmt_str.lower())
                    or model.__name__ in stmt_str
                ):
                    store = self._get_store(model)
                    matching = self._filter_store(store, stmt)
                    mock_result = MagicMock()
                    mock_result.rowcount = len(matching)
                    # Apply the increment to GuestSessionTable.tailor_runs_count
                    if model is GuestSessionTable:
                        for row in matching:
                            row.tailor_runs_count = (row.tailor_runs_count or 0) + 1
                            store[str(row.id)] = row
                    return mock_result

        # Handle raw SQL text queries for dev metrics (scalar results)
        stmt_lower = stmt_str.lower()
        if "analytics_events" in stmt_lower:
            if "guest_session_created" in stmt_lower:
                # Dev query 1: guest_to_register_rate
                guest_count = sum(
                    1 for e in self._analytics_events.values() if e.event == "guest_session_created"
                )
                registered_ids = {
                    e.user_id
                    for e in self._analytics_events.values()
                    if e.event == "register_completed" and e.user_id is not None
                }
                converted_count = sum(
                    1
                    for uid in registered_ids
                    if str(uid) in self._users and self._users[str(uid)].was_guest
                )
                rate = None if guest_count == 0 else converted_count / guest_count
                mock_result = MagicMock()
                mock_result.scalar.return_value = rate
                return mock_result
            if "register_completed" in stmt_lower:
                # Dev query 2: guest_attribution_rate
                registered_ids = {
                    e.user_id
                    for e in self._analytics_events.values()
                    if e.event == "register_completed" and e.user_id is not None
                }
                was_guest_count = sum(
                    1
                    for uid in registered_ids
                    if str(uid) in self._users and self._users[str(uid)].was_guest
                )
                rate = None if len(registered_ids) == 0 else was_guest_count / len(registered_ids)
                mock_result = MagicMock()
                mock_result.scalar.return_value = rate
                return mock_result

        # Handle ORM select statements - check for each table
        for model in [
            AtomTable,
            AtomEmbeddingTable,
            UserTable,
            SessionTable,
            UserProfile,
            Education,
            Certification,
            ProfileFile,
            JobCard,
            VerificationResult,
            GeneratedDocument,
            EmailVerificationToken,
            GuestSessionTable,
            AnalyticsEventTable,
        ]:
            table_name = self._get_table_name(model)
            if (
                re.search(r"\b" + re.escape(table_name) + r"\b", stmt_str.lower())
                or model.__name__ in stmt_str
            ):
                store = self._get_store(model)
                rows = self._filter_store(store, stmt)
                mock_result = MagicMock()
                mock_result.scalars.return_value.all.return_value = rows
                mock_result.scalars.return_value.first.return_value = rows[0] if rows else None
                mock_result.scalars.return_value.scalar_one_or_none.return_value = (
                    rows[0] if rows else None
                )
                mock_result.first.return_value = rows[0] if rows else None
                mock_result.scalar_one_or_none.return_value = rows[0] if rows else None
                mock_result.scalar.return_value = rows[0] if rows else None
                return mock_result

        return MagicMock()

    @staticmethod
    def _filter_store(store, stmt):
        """Filter store rows by WHERE criteria on the select statement."""
        rows = list(store.values())
        where_criteria = getattr(stmt, "_where_criteria", None)
        if not where_criteria:
            return rows

        def values_equal(actual, expected):
            if expected is None:
                return actual is None
            try:
                if actual == expected:
                    return True
            except Exception:
                pass
            return str(actual) == str(expected)

        for criterion in where_criteria:
            col_name = getattr(criterion.left, "name", None) or getattr(criterion.left, "key", None)
            if col_name is None:
                continue
            right = criterion.right
            value = getattr(right, "value", right)
            operator = getattr(criterion, "operator", None)
            op_name = getattr(operator, "__name__", str(operator))
            if "in" in op_name.lower() and isinstance(value, (list, tuple, set)):
                rows = [
                    r
                    for r in rows
                    if any(values_equal(getattr(r, col_name, None), v) for v in value)
                ]
            elif "lt" in op_name.lower():
                rows = [
                    r
                    for r in rows
                    if getattr(r, col_name, None) is not None and getattr(r, col_name, None) < value
                ]
            elif "le" in op_name.lower():
                rows = [
                    r
                    for r in rows
                    if getattr(r, col_name, None) is not None
                    and getattr(r, col_name, None) <= value
                ]
            elif "gt" in op_name.lower():
                rows = [
                    r
                    for r in rows
                    if getattr(r, col_name, None) is not None and getattr(r, col_name, None) > value
                ]
            elif "ge" in op_name.lower():
                rows = [
                    r
                    for r in rows
                    if getattr(r, col_name, None) is not None
                    and getattr(r, col_name, None) >= value
                ]
            else:
                rows = [r for r in rows if values_equal(getattr(r, col_name, None), value)]
        return rows

    async def get(self, model, ident):
        """Mock get by primary key."""
        store = self._get_store(model)
        return store.get(str(ident))

    def add(self, obj):
        """Mock add."""
        for model, store in [
            (AtomTable, self._atoms),
            (AtomEmbeddingTable, self._embeddings),
            (UserTable, self._users),
            (SessionTable, self._sessions),
            (UserProfile, self._profiles),
            (Education, self._educations),
            (Certification, self._certifications),
            (ProfileFile, self._profile_files),
            (JobCard, self._job_cards),
            (VerificationResult, self._verification_results),
            (GeneratedDocument, self._generated_documents),
            (EmailVerificationToken, self._email_verification_tokens),
            (GuestSessionTable, self._guest_sessions),
            (AnalyticsEventTable, self._analytics_events),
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
            (UserTable, self._users),
            (SessionTable, self._sessions),
            (UserProfile, self._profiles),
            (Education, self._educations),
            (Certification, self._certifications),
            (ProfileFile, self._profile_files),
            (JobCard, self._job_cards),
            (VerificationResult, self._verification_results),
            (GeneratedDocument, self._generated_documents),
            (EmailVerificationToken, self._email_verification_tokens),
            (GuestSessionTable, self._guest_sessions),
            (AnalyticsEventTable, self._analytics_events),
        ]:
            if isinstance(obj, model):
                key = str(obj.id) if hasattr(obj, "id") else str(obj.atom_id)
                store.pop(key, None)
                break


@pytest.fixture(autouse=True)
def mock_db_session() -> AsyncGenerator[None, None]:
    """Override FastAPI database dependency with mock session."""
    mock_session = MockAsyncSession()
    app.state._mock_session = mock_session

    async def override_get_session():
        yield mock_session

    app.dependency_overrides = {}
    from database import get_session

    app.dependency_overrides[get_session] = override_get_session

    yield

    # Cleanup
    app.dependency_overrides = {}


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    """Clear the in-memory rate-limiter between tests so tests are isolated."""
    import main

    main._rate_limit_attempts.clear()
