from datetime import date
from uuid import UUID

from fastapi import FastAPI, HTTPException, Depends, Query
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import init_db, SessionDep
from models import AtomTable
from schemas import (
    AtomCreate,
    AtomUpdate,
    AtomResponse,
    Source,
)


app = FastAPI(title="Career Vault API")


@app.on_event("startup")
async def startup():
    await init_db()


@app.get("/health")
def health_check():
    return {"status": "ok"}


# ── Atom CRUD ───────────────────────────────────────────────────

@app.post("/atoms", response_model=AtomResponse, status_code=201)
async def create_atom(atom_in: AtomCreate, session: SessionDep):
    atom = AtomTable.from_schema(atom_in)
    session.add(atom)
    await session.flush()
    await session.refresh(atom)
    return atom.to_schema()


@app.get("/atoms/{atom_id}", response_model=AtomResponse)
async def get_atom(atom_id: UUID, session: SessionDep):
    atom = await session.get(AtomTable, atom_id)
    if not atom:
        raise HTTPException(status_code=404, detail="Atom not found")
    return atom.to_schema()


@app.get("/atoms", response_model=list[AtomResponse])
async def list_atoms(
    session: SessionDep,
    source: Source | None = None,
    context_kind: str | None = None,
):
    stmt = select(AtomTable)
    if source:
        stmt = stmt.where(AtomTable.source == source.value)
    if context_kind:
        stmt = stmt.where(AtomTable.context_kind == context_kind)
    result = await session.execute(stmt)
    atoms = result.scalars().all()
    return [a.to_schema() for a in atoms]


@app.patch("/atoms/{atom_id}", response_model=AtomResponse)
async def update_atom(atom_id: UUID, atom_in: AtomUpdate, session: SessionDep):
    atom = await session.get(AtomTable, atom_id)
    if not atom:
        raise HTTPException(status_code=404, detail="Atom not found")

    update_data = atom_in.model_dump(exclude_unset=True)

    # Handle context specially (need to update both context_kind and context_json)
    if "context" in update_data:
        ctx = update_data.pop("context")
        atom.context_kind = ctx.kind
        atom.context_json = ctx.model_dump()

    # Handle metrics
    if "metrics" in update_data:
        atom.metrics = [m.model_dump() for m in update_data.pop("metrics")]

    # Handle source enum
    if "source" in update_data and update_data["source"] is not None:
        atom.source = update_data.pop("source").value

    for field, value in update_data.items():
        setattr(atom, field, value)

    atom.updated_at = date.today()
    session.add(atom)
    await session.flush()
    await session.refresh(atom)
    return atom.to_schema()


@app.delete("/atoms/{atom_id}", status_code=204)
async def delete_atom(atom_id: UUID, session: SessionDep):
    atom = await session.get(AtomTable, atom_id)
    if not atom:
        raise HTTPException(status_code=404, detail="Atom not found")
    await session.delete(atom)