"""Backfill AtomTable rows for Education entries lacking them.

Links each Education row to an AtomTable row (context_kind="education"),
creating a new atom (and its embedding) when no matching atom exists.

Run from the backend directory:

    DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/career_vault \
    python backfill_education_atoms.py
"""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import settings
from models import AtomTable, Education
from schemas import AtomCreate, EducationContext, Source
from services.verifier import store_atom_embedding
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlmodel import select

# The app default points at the docker service name "db"; fall back to
# localhost when running outside Compose.
DEFAULT_DB_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/career_vault"


def _build_context(edu: Education) -> EducationContext:
    """Mirror create_education's atom context so matching is consistent."""
    return EducationContext(
        kind="education",
        institution=edu.institution,
        degree=edu.degree,
        field_of_study=edu.field_of_study or "N/A",
        start_date=edu.start_date or date.today(),
    )


async def backfill(session: AsyncSession) -> int:
    """Create/link atoms for education entries missing one. Returns count processed."""
    result = await session.execute(select(Education).where(Education.atom_id.is_(None)))
    educations = result.scalars().all()

    if not educations:
        print("No education entries missing atoms.")
        return 0

    # Existing education atoms, to avoid duplicating atoms that already exist.
    result = await session.execute(select(AtomTable).where(AtomTable.context_kind == "education"))
    existing_atoms = result.scalars().all()

    processed = 0
    for edu in educations:
        context = _build_context(edu)
        target_json = context.model_dump(mode="json")

        matched = None
        for atom in existing_atoms:
            if (atom.context_json or {}) == target_json:
                matched = atom
                break

        if matched is not None:
            edu.atom_id = matched.id
            session.add(edu)
            print(f"linked education {edu.id} -> existing atom {matched.id}")
            processed += 1
            continue

        atom_in = AtomCreate(
            context=context,
            action=edu.description or f"Education at {edu.institution}",
            tools=[],
            metrics=[],
            detail=edu.description,
            source=Source.SELF_REPORTED,
        )
        atom = AtomTable.from_schema(atom_in)
        session.add(atom)
        await session.flush()
        await session.refresh(atom)

        await store_atom_embedding(str(atom.id), atom.action, atom.detail, session)

        edu.atom_id = atom.id
        session.add(edu)
        print(f"created atom {atom.id} for education {edu.id}")
        processed += 1

    await session.commit()
    return processed


async def main() -> None:
    db_url = os.environ.get("DATABASE_URL") or settings.database_url
    if "db:5432" in db_url:
        db_url = DEFAULT_DB_URL
    engine = create_async_engine(db_url)
    async with AsyncSession(engine) as session:
        count = await backfill(session)
    await engine.dispose()
    print(f"Backfill complete: {count} education entry/entries processed.")


if __name__ == "__main__":
    asyncio.run(main())
