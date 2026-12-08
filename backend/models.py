from __future__ import annotations

from datetime import UTC, date, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlmodel import JSON, Column, Field, SQLModel

if TYPE_CHECKING:
    from schemas import AtomCreate


class AtomTable(SQLModel, table=True):
    """Persistent atom — embeddings live in a separate table when needed (YAGNI)."""
    __tablename__ = "atoms"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    context_kind: str = Field(index=True)  # "experience" | "education" | "project"
    context_json: dict = Field(sa_column=Column(JSON, nullable=False))
    action: str = Field(nullable=False)
    tools: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metrics: list[dict] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    detail: str | None = Field(default=None)
    source: str = Field(default="self_reported", index=True)
    created_at: date = Field(default_factory=date.today, nullable=False)
    updated_at: date = Field(default_factory=date.today, nullable=False)

    def to_schema(self) -> "AtomResponse":  # noqa: UP037, F821
        """Convert to Pydantic schema for API responses."""

        from schemas import (
            AtomResponse,
            EducationContext,
            ExperienceContext,
            Metric,
            ProjectContext,
            Source,
        )

        # Reconstruct context from JSON
        ctx_data = self.context_json
        ctx_kind = ctx_data.get("kind")
        if ctx_kind == "experience":
            context = ExperienceContext(**ctx_data)
        elif ctx_kind == "education":
            context = EducationContext(**ctx_data)
        elif ctx_kind == "project":
            context = ProjectContext(**ctx_data)
        else:
            raise ValueError(f"Unknown context kind: {ctx_kind}")

        return AtomResponse(
            id=str(self.id),
            context=context,
            action=self.action,
            tools=self.tools,
            metrics=[Metric(**m) for m in self.metrics],
            detail=self.detail,
            source=Source(self.source),
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_schema(cls, atom_create: AtomCreate) -> AtomTable:
        """Create table row from AtomCreate schema."""

        return cls(
            context_kind=atom_create.context.kind,
            context_json=atom_create.context.model_dump(mode="json"),
            action=atom_create.action,
            tools=atom_create.tools,
            metrics=[m.model_dump(mode="json") for m in atom_create.metrics],
            detail=atom_create.detail,
            source=atom_create.source.value,
        )


class AtomEmbeddingTable(SQLModel, table=True):
    """Vector embedding for an atom — enables semantic search (pgvector)."""
    __tablename__ = "atom_embeddings"

    atom_id: UUID = Field(foreign_key="atoms.id", primary_key=True, ondelete="CASCADE")
    embedding: str = Field(sa_column=Column(sa.Text, nullable=False))  # vector(1536) as text
    model_version: str = Field(max_length=64, nullable=False)
    content_hash: str = Field(max_length=64, nullable=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False)

    # Note: HNSW index created via migration (not supported declaratively in SQLModel)