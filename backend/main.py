from datetime import date
from uuid import UUID

from fastapi import FastAPI, Form, HTTPException, UploadFile
from sqlmodel import select

from database import SessionDep, init_db
from models import AtomTable
from schemas import (
    AtomCreate,
    AtomResponse,
    AtomUpdate,
    BulkCreateRequest,
    BulkCreateResponse,
    BulletRequest,
    GenerateResponse,
    ImportPreviewResponse,
    MatchedMetric,
    ParsedAtom,
    Source,
    VerifiedAtom,
    VerifyRequest,
    VerifyResponse,
)
from services.extract import extract_text, validate_file_size
from services.generate import generate_bullets
from services.parse import parse_text_to_atoms
from services.verifier import store_atom_embedding, verify_bullet

app = FastAPI(title="Career Vault API")


@app.on_event("startup")
async def startup():
    await init_db()


@app.get("/health")
def health_check():
    return {"status": "ok"}


# ── Atom CRUD ───────────────────────────────────────────────────

@app.post("/api/v1/atoms", response_model=AtomResponse, status_code=201)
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


@app.get("/api/v1/atoms/{atom_id}", response_model=AtomResponse)
async def get_atom(atom_id: UUID, session: SessionDep):
    atom = await session.get(AtomTable, atom_id)
    if not atom:
        raise HTTPException(status_code=404, detail="Atom not found")
    return atom.to_schema()


@app.get("/api/v1/atoms", response_model=list[AtomResponse])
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


@app.patch("/api/v1/atoms/{atom_id}", response_model=AtomResponse)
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


@app.delete("/api/v1/atoms/{atom_id}", status_code=204)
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


# ── Bulk Import ───────────────────────────────────────────────────

@app.post("/api/v1/atoms/import/preview", response_model=ImportPreviewResponse)
async def import_preview(
    file: UploadFile | None = None,
    text: str = Form(default=""),
):
    """
    Parse uploaded file or text into atoms for preview.

    Returns parsed atoms for user review before saving.
    """
    errors = []

    # Get text content
    if file:
        # Save uploaded file temporarily
        import tempfile
        from pathlib import Path

        suffix = Path(file.filename).suffix.lower()
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = Path(tmp.name)

        try:
            validate_file_size(tmp_path)
            extracted_text = extract_text(tmp_path)
        except (OSError, ValueError) as e:
            errors.append(f"Text extraction failed: {e}")
            extracted_text = ""
        finally:
            tmp_path.unlink(missing_ok=True)
    else:
        extracted_text = text

    if not extracted_text.strip():
        errors.append("No text content found")
        return ImportPreviewResponse(atoms=[], total_parsed=0, errors=errors)

    # Parse with LLM
    try:
        atoms = await parse_text_to_atoms(extracted_text)
    except (ValueError, RuntimeError) as e:
        errors.append(f"LLM parsing failed: {e}")
        atoms = []

    # Convert to ParsedAtom for preview
    preview_atoms = []
    for atom in atoms:
        preview_atoms.append(ParsedAtom(
            context_kind=atom.context.kind,
            employer=getattr(atom.context, "employer", None),
            role_title=getattr(atom.context, "role_title", None),
            institution=getattr(atom.context, "institution", None),
            degree=getattr(atom.context, "degree", None),
            field_of_study=getattr(atom.context, "field_of_study", None),
            project_name=getattr(atom.context, "project_name", None),
            technologies=getattr(atom.context, "technologies", None),
            start_date=str(atom.context.start_date),
            end_date=str(atom.context.end_date) if atom.context.end_date else None,
            location=getattr(atom.context, "location", None),
            action=atom.action,
            tools=atom.tools,
            metrics=atom.metrics,
            detail=atom.detail,
            source=atom.source,
        ))

    return ImportPreviewResponse(
        atoms=preview_atoms,
        total_parsed=len(preview_atoms),
        errors=errors,
    )


@app.post("/api/v1/atoms/import/bulk", response_model=BulkCreateResponse)
async def import_bulk_create(
    request: BulkCreateRequest,
    session: SessionDep,
):
    """
    Create multiple atoms at once (after user reviews preview).
    """
    created = 0
    failed = 0
    created_atoms = []
    errors = []

    for atom_in in request.atoms:
        try:
            atom = AtomTable.from_schema(atom_in)
            session.add(atom)
            await session.flush()
            await session.refresh(atom)

            # Store embedding
            await store_atom_embedding(
                atom_id=str(atom.id),
                action=atom.action,
                detail=atom.detail,
                session=session,
            )

            created_atoms.append(atom.to_schema())
            created += 1
        except (ValueError, RuntimeError) as e:
            failed += 1
            errors.append(f"Failed to create atom: {e}")

    return BulkCreateResponse(
        created=created,
        failed=failed,
        atoms=created_atoms,
        errors=errors,
    )


# ── Bullet Generator ────────────────────────────────────────────────

@app.post("/api/v1/generate/bullets", response_model=GenerateResponse)
async def generate_bullets_endpoint(
    request: BulletRequest,
    session: SessionDep,
):
    """
    Generate tailored resume bullets for a job description using RAG.

    Retrieves relevant atoms via pgvector similarity search,
    then uses LLM to generate bullets citing those atoms.
    """
    return await generate_bullets(request, session)