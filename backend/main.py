from datetime import date
from uuid import uuid4

from fastapi import FastAPI, HTTPException

from schemas import (
    Atom,
    AtomCreate,
    AtomResponse,
    AtomUpdate,
    Source,
)

app = FastAPI(title="Career Vault API")

# In-memory store (replace with DB later)
_atoms: dict[str, Atom] = {}


@app.get("/health")
def health_check():
    return {"status": "ok"}


# ── Atom CRUD ───────────────────────────────────────────────────

@app.post("/atoms", response_model=AtomResponse, status_code=201)
def create_atom(atom_in: AtomCreate):
    atom_id = str(uuid4())
    now = date.today()
    atom = Atom(
        id=atom_id,
        **atom_in.model_dump(),
        created_at=now,
        updated_at=now,
    )
    _atoms[atom_id] = atom
    return atom


@app.get("/atoms/{atom_id}", response_model=AtomResponse)
def get_atom(atom_id: str):
    atom = _atoms.get(atom_id)
    if not atom:
        raise HTTPException(status_code=404, detail="Atom not found")
    return atom


@app.get("/atoms", response_model=list[AtomResponse])
def list_atoms(
    source: Source | None = None,
    context_kind: str | None = None,
):
    results = list(_atoms.values())
    if source:
        results = [a for a in results if a.source == source]
    if context_kind:
        results = [a for a in results if a.context.kind == context_kind]
    return results


@app.patch("/atoms/{atom_id}", response_model=AtomResponse)
def update_atom(atom_id: str, atom_in: AtomUpdate):
    atom = _atoms.get(atom_id)
    if not atom:
        raise HTTPException(status_code=404, detail="Atom not found")
    update_data = atom_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(atom, field, value)
    atom.updated_at = date.today()
    return atom


@app.delete("/atoms/{atom_id}", status_code=204)
def delete_atom(atom_id: str):
    if atom_id not in _atoms:
        raise HTTPException(status_code=404, detail="Atom not found")
    del _atoms[atom_id]