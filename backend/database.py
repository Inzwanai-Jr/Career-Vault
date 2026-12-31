from __future__ import annotations

from pathlib import Path
from typing import Annotated

from alembic.config import Config
from alembic.script import ScriptDirectory
from config import settings
from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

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


def _alembic_head() -> str:
    config = Config(str(Path(__file__).parent / "alembic.ini"))
    return ScriptDirectory.from_config(config).get_current_head()


async def init_db() -> None:
    """Verify DB is at alembic head; fail startup with clear message if not."""
    import asyncio

    head = _alembic_head()

    max_retries = 10
    for attempt in range(max_retries):
        try:
            async with engine.begin() as conn:
                result = await conn.execute(text("SELECT version_num FROM alembic_version"))
                current = result.scalar()
            if current != head:
                raise RuntimeError(
                    f"DB is at alembic revision {current}, expected {head}. "
                    "Run `alembic upgrade head` to migrate before starting."
                )
            return
        except RuntimeError:
            raise
        except Exception:
            if attempt == max_retries - 1:
                raise RuntimeError(
                    f"Could not verify alembic head ({head}). "
                    "Run `alembic upgrade head` to migrate before starting."
                ) from None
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
SessionDep = Annotated[AsyncSession, Depends(get_session)]
