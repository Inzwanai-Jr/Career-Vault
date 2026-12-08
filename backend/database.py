from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlmodel import SQLModel

from config import settings

# Async engine (NullPool for serverless-friendly connection handling)
engine = create_async_engine(
    settings.database_url,
    echo=settings.db_echo,
    poolclass=NullPool,
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db() -> None:
    """Create all tables (dev only — use Alembic in prod)."""
    import asyncio
    max_retries = 10
    for attempt in range(max_retries):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(SQLModel.metadata.create_all)
            return
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(2)


async def get_session():
    """FastAPI dependency: yields a DB session."""
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# FastAPI dependency type alias
from typing import Annotated

from fastapi import Depends

SessionDep = Annotated[AsyncSession, Depends(get_session)]