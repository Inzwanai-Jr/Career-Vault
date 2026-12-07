from datetime import date
from uuid import UUID

from fastapi import FastAPI, HTTPException
from sqlmodel import select

from database import SessionDep, init_db
from models import AtomTable
from schemas import (
    AtomCreate,
    AtomResponse,
    AtomUpdate,
    MatchedMetric,
    Source,
    VerifiedAtom,
    VerifyRequest,
    VerifyResponse,
)
from services.verifier import store_atom_embedding, verify_bullet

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

    # Store embedding for new atom
    await store_atom_embedding(
        atom_id=str(atom.id),
        action=atom.action,
        detail=atom.detail,
        session=session,
    )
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

    # Update embedding if action or detail changed
    if "action" in update_data or "detail" in update_data:
        await store_atom_embedding(
            atom_id=str(atom.id),
            action=atom.action,
            detail=atom.detail,
            session=session,
        )

    return atom.to_schema()


@app.delete("/atoms/{atom_id}", status_code=204)
async def delete_atom(atom_id: UUID, session: SessionDep):
    atom = await session.get(AtomTable, atom_id)
    if not atom:
        raise HTTPException(status_code=404, detail="Atom not found")
    await session.delete(atom)


# ── Verifier ────────────────────────────────────────────────────

@app.post("/api/v1/verify", response_model=VerifyResponse)
async def verify_bullet_endpoint(
    request: VerifyRequest,
    session: SessionDep,
):
    """
    Verify a generated career bullet against stored atoms.

    Returns top-k matches with hybrid score (40% exact + 60% semantic).
    """
    # Convert request metrics to schema Metric objects
    from schemas import Metric
    bullet_metrics = [Metric(**m.model_dump()) for m in request.metrics]

    results = await verify_bullet(
        bullet_action=request.action,
        bullet_tools=request.tools,
        bullet_metrics=bullet_metrics,
        bullet_detail=request.detail,
        session=session,
        top_k=request.top_k,
    )

    # Convert to response schema
    matches = [
        VerifiedAtom(
            atom_id=r.atom_id,
            score=r.score,
            exact_score=r.exact_score,
            semantic_score=r.semantic_score,
            matched_metrics=[
                MatchedMetric(value=m.value, unit=m.unit, description=m.description)
                for m in r.matched_metrics
            ],
            matched_tools=r.matched_tools,
            context=r.context,
        )
        for r in results
    ]

    return VerifyResponse(
        matches=matches,
        query_action=request.action,
        threshold=0.78,
    )