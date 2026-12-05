from __future__ import annotations
from datetime import date
from uuid import UUID, uuid4
from typing import Optional, List
from sqlmodel import Field, SQLModel, Column, JSON


class AtomTable(SQLModel, table=True):
    """Persistent atom — embeddings live in a separate table when needed (YAGNI)."""
    __tablename__ = "atoms"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    context_kind: str = Field(index=True)  # "experience" | "education" | "project"
    context_json: dict = Field(sa_column=Column(JSON, nullable=False))
    action: str = Field(nullable=False)
    tools: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metrics: List[dict] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    detail: Optional[str] = Field(default=None)
    source: str = Field(default="self_reported", index=True)
    created_at: date = Field(default_factory=date.today, nullable=False)
    updated_at: date = Field(default_factory=date.today, nullable=False)

    def to_schema(self) -> "AtomSchema":
        """Convert to Pydantic schema for API responses."""
        from schemas import AtomResponse, AtomContext, ExperienceContext, EducationContext, ProjectContext, Metric, Source
        from datetime import date as dt_date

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
    def from_schema(cls, atom_create: "AtomCreate") -> "AtomTable":
        """Create table row from AtomCreate schema."""
        from schemas import AtomCreate, Source

        return cls(
            context_kind=atom_create.context.kind,
            context_json=atom_create.context.model_dump(mode="json"),
            action=atom_create.action,
            tools=atom_create.tools,
            metrics=[m.model_dump(mode="json") for m in atom_create.metrics],
            detail=atom_create.detail,
            source=atom_create.source.value,
        )