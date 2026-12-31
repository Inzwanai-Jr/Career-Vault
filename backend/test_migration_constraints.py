"""Real-DB migration constraint tests for Phase 2a (lazy registration).

Gated on ``DATABASE_URL``: skipped unless a real database is configured.

For each guest-owned table (atoms, certification, education, profile_file,
generated_document) insert a row with ``user_id=NULL`` AND
``guest_session_id=NULL`` and assert PostgreSQL rejects it with
``IntegrityError`` — the ``(user_id IS NOT NULL) OR (guest_session_id IS NOT NULL)``
check constraint added by migration ``g2h3i4j5k6l7``.
"""

from __future__ import annotations

import asyncio
import os
from uuid import uuid4

import pytest
from database import async_session_maker
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

DATABASE_URL = os.environ.get("DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not DATABASE_URL, reason="requires a real DATABASE_URL to run against a real DB"
)

# Guest-owned tables protected by the user_or_guest check constraint.
TABLES = ["atoms", "certification", "education", "profile_file", "generated_document"]


async def _seed_user_and_profile(session):
    """Create a minimal user + profile so profile_id FKs can be satisfied."""
    user_id = uuid4()
    profile_id = uuid4()
    await session.execute(
        text(
            "INSERT INTO users (id, email, password_hash, role, email_verified, was_guest, "
            "created_at, updated_at) "
            "VALUES (:id, :email, :password_hash, :role, :verified, :was_guest, now(), now())"
        ),
        {
            "id": str(user_id),
            "email": f"{user_id}@example.com",
            "password_hash": "hash",
            "role": "job_seeker",
            "verified": False,
            "was_guest": False,
        },
    )
    await session.execute(
        text(
            "INSERT INTO user_profile (id, user_id, full_name, target_industries, "
            "target_locations, timezone, locale, visibility_opt_in, created_at, updated_at) "
            "VALUES (:id, :user_id, :full_name, '[]'::json, '[]'::json, 'UTC', 'en-US', "
            "false, now(), now())"
        ),
        {"id": str(profile_id), "user_id": str(user_id), "full_name": "Test User"},
    )
    await session.commit()
    return profile_id


async def _assert_both_null_rejected(session, table, insert_sql, params):
    """Insert with user_id=NULL, guest_session_id=NULL; expect IntegrityError."""
    with pytest.raises(IntegrityError):
        await session.execute(text(insert_sql), params)
        await session.commit()


def test_atoms_rejects_both_null():
    asyncio.run(_atoms_rejects_both_null())


async def _atoms_rejects_both_null():
    async with async_session_maker() as session:
        await _assert_both_null_rejected(
            session,
            "atoms",
            (
                "INSERT INTO atoms (id, context_kind, context_json, action, "
                "tools, metrics, source, "
                "user_id, guest_session_id) "
                "VALUES (:id, 'experience', '{}'::json, 'test', '[]'::json, '[]'::json, "
                "'self_reported', NULL, NULL)"
            ),
            {"id": str(uuid4())},
        )


def test_certification_rejects_both_null():
    asyncio.run(_certification_rejects_both_null())


async def _certification_rejects_both_null():
    async with async_session_maker() as session:
        profile_id = await _seed_user_and_profile(session)
        await _assert_both_null_rejected(
            session,
            "certification",
            (
                "INSERT INTO certification (id, profile_id, name, issuer, skills, "
                "user_id, guest_session_id, "
                "created_at, updated_at) "
                "VALUES (:id, :profile_id, 'AWS Cert', 'Amazon', '[]'::json, NULL, NULL, "
                "now(), now())"
            ),
            {"id": str(uuid4()), "profile_id": str(profile_id)},
        )


def test_education_rejects_both_null():
    asyncio.run(_education_rejects_both_null())


async def _education_rejects_both_null():
    async with async_session_maker() as session:
        profile_id = await _seed_user_and_profile(session)
        await _assert_both_null_rejected(
            session,
            "education",
            (
                "INSERT INTO education (id, profile_id, institution, degree, "
                "user_id, guest_session_id, "
                "created_at, updated_at) "
                "VALUES (:id, :profile_id, 'MIT', 'B.S.', NULL, NULL, now(), now())"
            ),
            {"id": str(uuid4()), "profile_id": str(profile_id)},
        )


def test_profile_file_rejects_both_null():
    asyncio.run(_profile_file_rejects_both_null())


async def _profile_file_rejects_both_null():
    async with async_session_maker() as session:
        profile_id = await _seed_user_and_profile(session)
        await _assert_both_null_rejected(
            session,
            "profile_file",
            (
                "INSERT INTO profile_file (id, profile_id, kind, filename, "
                "content_type, size_bytes, "
                "storage_path, user_id, guest_session_id, created_at) "
                "VALUES (:id, :profile_id, 'resume', 'cv.pdf', 'application/pdf', 1234, "
                "'cv.pdf', NULL, NULL, now())"
            ),
            {"id": str(uuid4()), "profile_id": str(profile_id)},
        )


def test_generated_document_rejects_both_null():
    asyncio.run(_generated_document_rejects_both_null())


async def _generated_document_rejects_both_null():
    async with async_session_maker() as session:
        await _assert_both_null_rejected(
            session,
            "generated_document",
            (
                "INSERT INTO generated_document (id, kind, title, markdown_content, atom_ids_used, "
                "generation_params, user_id, guest_session_id) "
                "VALUES (:id, 'resume', 'Resume', 'content', '[]'::json, '{}'::json, NULL, NULL)"
            ),
            {"id": str(uuid4())},
        )
