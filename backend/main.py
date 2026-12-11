from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from database import SessionDep, init_db
from fastapi import FastAPI, Form, HTTPException, Query, UploadFile
from models import (
    AtomTable,
    Certification,
    Education,
    GeneratedDocument,
    JobCard,
    ProfileFile,
    UserProfile,
    VerificationResult,
)
from schemas import (
    AtomCreate,
    AtomResponse,
    AtomUpdate,
    BulkCreateRequest,
    BulkCreateResponse,
    BulletRequest,
    CertificationCreate,
    CertificationResponse,
    CertificationUpdate,
    DocumentKind,
    EducationCreate,
    EducationResponse,
    EducationUpdate,
    ExportRequest,
    FileKind,
    GeneratedDocumentResponse,
    GeneratedDocumentUpdate,
    GenerateResponse,
    ImportPreviewResponse,
    JobCardCreate,
    JobCardResponse,
    JobCardUpdate,
    JobSearchResponse,
    JobSource,
    MatchedMetric,
    ParsedAtom,
    ProfileFileResponse,
    Source,
    # Phase 1 schemas
    UserProfileCreate,
    UserProfileResponse,
    UserProfileUpdate,
    VerificationResultResponse,
    VerifiedAtom,
    VerifyAndGenerateRequest,
    VerifyRequest,
    VerifyResponse,
)
from services.export import export_achievements
from services.extract import extract_text, validate_file_size
from services.generate import generate_bullets
from services.parse import parse_text_to_atoms
from services.verifier import store_atom_embedding, verify_bullet
from sqlmodel import func, select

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
        preview_atoms.append(
            ParsedAtom(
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
            )
        )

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


# ── Export ──────────────────────────────────────────────────────────


@app.post("/api/v1/export")
async def export_achievements_endpoint(
    request: ExportRequest,
    session: SessionDep,
):
    """
    Export achievements to PDF, DOCX, or Markdown via Pandoc.

    Returns a file download.
    """
    from fastapi.responses import FileResponse

    output_path = await export_achievements(
        session=session,
        atom_ids=request.atom_ids,
        format=request.format,
        title=request.title,
        author=request.author,
        role_target=request.role_target,
    )

    media_types = {
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "md": "text/markdown",
    }

    return FileResponse(
        path=output_path,
        filename=f"career-achievements.{request.format}",
        media_type=media_types[request.format],
    )


# ── Phase 1: Profile & Career OS ─────────────────────────────────────


# Profile (single-user, single row)
@app.post("/api/v1/profile", response_model=UserProfileResponse, status_code=201)
async def create_profile(profile_in: UserProfileCreate, session: SessionDep):
    """Create user profile (only one expected)."""
    # Check if profile already exists
    existing = await session.execute(select(UserProfile).limit(1))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Profile already exists. Use PATCH to update.")

    profile = UserProfile(**profile_in.model_dump())
    session.add(profile)
    await session.flush()
    await session.refresh(profile)
    return profile


@app.get("/api/v1/profile", response_model=UserProfileResponse | None)
async def get_profile(session: SessionDep):
    """Get user profile (single row)."""
    result = await session.execute(select(UserProfile).limit(1))
    profile = result.scalar_one_or_none()
    if not profile:
        return None
    return profile


@app.patch("/api/v1/profile", response_model=UserProfileResponse)
async def update_profile(profile_in: UserProfileUpdate, session: SessionDep):
    """Update user profile."""
    result = await session.execute(select(UserProfile).limit(1))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found. Create one first.")

    update_data = profile_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(profile, field, value)

    profile.updated_at = datetime.now()
    session.add(profile)
    await session.flush()
    await session.refresh(profile)
    return profile


# Education CRUD
@app.post("/api/v1/profile/education", response_model=EducationResponse, status_code=201)
async def create_education(edu_in: EducationCreate, session: SessionDep):
    """Add education entry to profile."""
    # Get the profile
    result = await session.execute(select(UserProfile).limit(1))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found. Create profile first.")

    education = Education(**edu_in.model_dump(), profile_id=profile.id)
    session.add(education)
    await session.flush()
    await session.refresh(education)
    return education


@app.get("/api/v1/profile/education", response_model=list[EducationResponse])
async def list_education(session: SessionDep):
    """List all education entries for the profile."""
    result = await session.execute(select(UserProfile).limit(1))
    profile = result.scalar_one_or_none()
    if not profile:
        return []

    result = await session.execute(select(Education).where(Education.profile_id == profile.id))
    return result.scalars().all()


@app.get("/api/v1/profile/education/{edu_id}", response_model=EducationResponse)
async def get_education(edu_id: UUID, session: SessionDep):
    """Get a specific education entry."""
    education = await session.get(Education, edu_id)
    if not education:
        raise HTTPException(status_code=404, detail="Education entry not found")
    return education


@app.patch("/api/v1/profile/education/{edu_id}", response_model=EducationResponse)
async def update_education(edu_id: UUID, edu_in: EducationUpdate, session: SessionDep):
    """Update an education entry."""
    education = await session.get(Education, edu_id)
    if not education:
        raise HTTPException(status_code=404, detail="Education entry not found")

    update_data = edu_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(education, field, value)

    education.updated_at = datetime.now()
    session.add(education)
    await session.flush()
    await session.refresh(education)
    return education


@app.delete("/api/v1/profile/education/{edu_id}", status_code=204)
async def delete_education(edu_id: UUID, session: SessionDep):
    """Delete an education entry."""
    education = await session.get(Education, edu_id)
    if not education:
        raise HTTPException(status_code=404, detail="Education entry not found")
    await session.delete(education)


# Certification CRUD
@app.post("/api/v1/profile/certifications", response_model=CertificationResponse, status_code=201)
async def create_certification(cert_in: CertificationCreate, session: SessionDep):
    """Add certification to profile."""
    result = await session.execute(select(UserProfile).limit(1))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found. Create profile first.")

    certification = Certification(**cert_in.model_dump(), profile_id=profile.id)
    session.add(certification)
    await session.flush()
    await session.refresh(certification)
    return certification


@app.get("/api/v1/profile/certifications", response_model=list[CertificationResponse])
async def list_certifications(session: SessionDep):
    """List all certifications for the profile."""
    result = await session.execute(select(UserProfile).limit(1))
    profile = result.scalar_one_or_none()
    if not profile:
        return []

    result = await session.execute(
        select(Certification).where(Certification.profile_id == profile.id)
    )
    return result.scalars().all()


@app.get("/api/v1/profile/certifications/{cert_id}", response_model=CertificationResponse)
async def get_certification(cert_id: UUID, session: SessionDep):
    """Get a specific certification."""
    certification = await session.get(Certification, cert_id)
    if not certification:
        raise HTTPException(status_code=404, detail="Certification not found")
    return certification


@app.patch("/api/v1/profile/certifications/{cert_id}", response_model=CertificationResponse)
async def update_certification(cert_id: UUID, cert_in: CertificationUpdate, session: SessionDep):
    """Update a certification."""
    certification = await session.get(Certification, cert_id)
    if not certification:
        raise HTTPException(status_code=404, detail="Certification not found")

    update_data = cert_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(certification, field, value)

    certification.updated_at = datetime.now()
    session.add(certification)
    await session.flush()
    await session.refresh(certification)
    return certification


@app.delete("/api/v1/profile/certifications/{cert_id}", status_code=204)
async def delete_certification(cert_id: UUID, session: SessionDep):
    """Delete a certification."""
    certification = await session.get(Certification, cert_id)
    if not certification:
        raise HTTPException(status_code=404, detail="Certification not found")
    await session.delete(certification)


# Profile Files CRUD
@app.post("/api/v1/profile/files", response_model=ProfileFileResponse, status_code=201)
async def create_profile_file(
    file: UploadFile,
    kind: Annotated[FileKind, Form()],
    session: SessionDep = None,
):
    """Upload a profile file (degree, certificate, resume, etc.)."""
    result = await session.execute(select(UserProfile).limit(1))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found. Create profile first.")

    # Read file content
    content = await file.read()
    size_bytes = len(content)

    # Validate file size (max 10MB)
    if size_bytes > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large. Max 10MB.")

    # Save to storage volume (simplified - in production use object storage)
    storage_dir = Path("/app/storage/profile_files")
    storage_dir.mkdir(parents=True, exist_ok=True)

    # Generate unique filename
    import uuid

    ext = Path(file.filename).suffix
    storage_filename = f"{uuid.uuid4()}{ext}"
    storage_path = storage_dir / storage_filename

    # Write file
    storage_path.write_bytes(content)

    # Create record
    profile_file = ProfileFile(
        profile_id=profile.id,
        kind=kind.value,
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=size_bytes,
        storage_path=str(storage_path),
    )
    session.add(profile_file)
    await session.flush()
    await session.refresh(profile_file)
    return profile_file


@app.get("/api/v1/profile/files", response_model=list[ProfileFileResponse])
async def list_profile_files(session: SessionDep):
    """List all profile files."""
    result = await session.execute(select(UserProfile).limit(1))
    profile = result.scalar_one_or_none()
    if not profile:
        return []

    result = await session.execute(select(ProfileFile).where(ProfileFile.profile_id == profile.id))
    return result.scalars().all()


@app.get("/api/v1/profile/files/{file_id}", response_model=ProfileFileResponse)
async def get_profile_file(file_id: UUID, session: SessionDep):
    """Get a specific profile file."""
    profile_file = await session.get(ProfileFile, file_id)
    if not profile_file:
        raise HTTPException(status_code=404, detail="File not found")
    return profile_file


@app.delete("/api/v1/profile/files/{file_id}", status_code=204)
async def delete_profile_file(file_id: UUID, session: SessionDep):
    """Delete a profile file and its storage."""
    profile_file = await session.get(ProfileFile, file_id)
    if not profile_file:
        raise HTTPException(status_code=404, detail="File not found")

    # Delete from storage
    try:
        Path(profile_file.storage_path).unlink(missing_ok=True)
    except OSError:
        pass  # File already gone

    await session.delete(profile_file)


# Job Board CRUD
@app.post("/api/v1/jobs", response_model=JobCardResponse, status_code=201)
async def create_job_card(job_in: JobCardCreate, session: SessionDep):
    """Create a job card (manual entry)."""
    job = JobCard(**job_in.model_dump())
    session.add(job)
    await session.flush()
    await session.refresh(job)
    return job


@app.get("/api/v1/jobs", response_model=JobSearchResponse)
async def search_jobs(
    session: SessionDep,
    query: Annotated[str | None, Query()] = None,
    location: Annotated[str | None, Query()] = None,
    is_remote: Annotated[bool | None, Query()] = None,
    employment_type: Annotated[str | None, Query()] = None,
    experience_level: Annotated[str | None, Query()] = None,
    salary_min: Annotated[int | None, Query(ge=0)] = None,
    source: Annotated[JobSource | None, Query()] = None,
    is_active: Annotated[bool, Query()] = True,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    sort_by: Annotated[
        Literal["posted_date", "salary_max", "title", "company"], Query()
    ] = "posted_date",
    sort_order: Annotated[Literal["asc", "desc"], Query()] = "desc",
):
    """Search and filter job cards with pagination."""
    stmt = select(JobCard)

    # Apply filters
    if is_active is not None:
        stmt = stmt.where(JobCard.is_active == is_active)
    if query:
        stmt = stmt.where(JobCard.title.ilike(f"%{query}%") | JobCard.company.ilike(f"%{query}%"))
    if location:
        stmt = stmt.where(JobCard.location.ilike(f"%{location}%"))
    if is_remote is not None:
        stmt = stmt.where(JobCard.is_remote == is_remote)
    if employment_type:
        stmt = stmt.where(JobCard.employment_type == employment_type)
    if experience_level:
        stmt = stmt.where(JobCard.experience_level == experience_level)
    if salary_min is not None:
        stmt = stmt.where(JobCard.salary_max >= salary_min)
    if source:
        stmt = stmt.where(JobCard.source == source.value)

    # Count total
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(count_stmt)).scalar_one()

    # Apply sorting
    sort_column = getattr(JobCard, sort_by, JobCard.posted_date)
    if sort_order == "desc":
        stmt = stmt.order_by(sort_column.desc())
    else:
        stmt = stmt.order_by(sort_column.asc())

    # Apply pagination
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    result = await session.execute(stmt)
    jobs = result.scalars().all()

    total_pages = (total + page_size - 1) // page_size

    return JobSearchResponse(
        jobs=jobs,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@app.get("/api/v1/jobs/{job_id}", response_model=JobCardResponse)
async def get_job_card(job_id: UUID, session: SessionDep):
    """Get a specific job card."""
    job = await session.get(JobCard, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.patch("/api/v1/jobs/{job_id}", response_model=JobCardResponse)
async def update_job_card(job_id: UUID, job_in: JobCardUpdate, session: SessionDep):
    """Update a job card."""
    job = await session.get(JobCard, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    update_data = job_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(job, field, value)

    job.updated_at = datetime.now()
    session.add(job)
    await session.flush()
    await session.refresh(job)
    return job


@app.delete("/api/v1/jobs/{job_id}", status_code=204)
async def delete_job_card(job_id: UUID, session: SessionDep):
    """Delete a job card."""
    job = await session.get(JobCard, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    await session.delete(job)


# Verification Result
@app.post("/api/v1/verify/jd", response_model=VerificationResultResponse, status_code=201)
async def verify_jd(request: VerifyAndGenerateRequest, session: SessionDep):
    """
    Verify a job description against stored atoms and optionally generate documents.
    """
    # Get JD text
    jd_text = request.jd_text
    job_card_id = request.job_card_id

    if not jd_text and job_card_id:
        job = await session.get(JobCard, job_card_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job card not found")
        jd_text = job.description_text or job.description or ""

    if not jd_text:
        raise HTTPException(
            status_code=400, detail="JD text required (either job_card_id or jd_text)"
        )

    # Import verification and generation services
    from schemas import BulletRequest
    from services.generate import generate_bullets

    # Create a bullet request for verification (we'll verify each generated bullet)
    # First, generate bullets for this JD
    bullet_request = BulletRequest(
        job_description=jd_text,
        max_bullets=request.max_bullets_per_role,
        top_k_atoms=20,
    )

    # Generate bullets
    generate_response = await generate_bullets(bullet_request, session)

    # Verify each generated bullet
    from schemas import VerifyRequest

    all_matched_atoms = []
    verified_bullets = []

    for gen_bullet in generate_response.bullets:
        verify_req = VerifyRequest(
            action=gen_bullet.bullet,
            tools=[],  # We don't have tools from generated bullets
            metrics=[],
            top_k=5,
        )
        verify_resp = await verify_bullet_endpoint(verify_req, session)

        if verify_resp.matches:
            verified_bullets.append(
                {
                    "bullet": gen_bullet.bullet,
                    "atom_ids": gen_bullet.atom_ids,
                    "confidence": gen_bullet.confidence,
                    "verification": {
                        "matched_count": len(verify_resp.matches),
                        "top_score": verify_resp.matches[0].score if verify_resp.matches else 0,
                    },
                }
            )
            all_matched_atoms.extend([m.atom_id for m in verify_resp.matches])
        else:
            verified_bullets.append(
                {
                    "bullet": gen_bullet.bullet,
                    "atom_ids": gen_bullet.atom_ids,
                    "confidence": gen_bullet.confidence,
                    "verification": {
                        "matched_count": 0,
                        "top_score": 0,
                    },
                }
            )

    # Calculate overall score
    overall_score = (
        sum(b["verification"]["top_score"] for b in verified_bullets) / len(verified_bullets)
        if verified_bullets
        else 0
    )

    # Create verification result
    import hashlib

    jd_hash = hashlib.sha256(jd_text.encode()).hexdigest()[:64]

    verification = VerificationResult(
        job_card_id=UUID(job_card_id) if job_card_id else None,
        jd_text=jd_text,
        jd_hash=jd_hash,
        bullets=verified_bullets,
        matched_atom_ids=list(set(all_matched_atoms)),
        unmatched_bullets=[
            b["bullet"] for b in verified_bullets if b["verification"]["matched_count"] == 0
        ],
        overall_score=overall_score,
        threshold=0.78,
    )
    session.add(verification)
    await session.flush()
    await session.refresh(verification)

    # Generate documents if requested
    if request.generate_resume or request.generate_cover_letter:
        from services.export import export_achievements

        # Get atoms used
        atom_ids_used = list(set(all_matched_atoms))

        if request.generate_resume:
            # Generate resume markdown
            resume_md = await _build_resume_markdown(
                session=session,
                jd_text=jd_text,
                atom_ids=atom_ids_used,
                template=request.template,
                sections=request.sections,
            )

            # Render to PDF
            resume_pdf = await export_achievements(
                session=session,
                atom_ids=atom_ids_used,
                format="pdf",
                title=f"Resume - {request.sections[0] if request.sections else 'Professional'}",
                author="Career Vault User",
                role_target="Target Role",
            )

            resume_doc = GeneratedDocument(
                job_card_id=UUID(job_card_id) if job_card_id else None,
                verification_result_id=verification.id,
                kind=DocumentKind.RESUME.value,
                title=f"Resume - {jd_text[:50]}...",
                markdown_content=resume_md,
                pdf_path=resume_pdf,
                atom_ids_used=atom_ids_used,
                generation_params={"template": request.template, "sections": request.sections},
            )
            session.add(resume_doc)

        if request.generate_cover_letter:
            # Generate cover letter markdown
            cover_md = await _build_cover_letter_markdown(
                session=session,
                jd_text=jd_text,
                atom_ids=atom_ids_used,
                template=request.template,
            )

            # Render to PDF
            cover_pdf = await export_achievements(
                session=session,
                atom_ids=atom_ids_used,
                format="pdf",
                title="Cover Letter",
                author="Career Vault User",
                role_target="Target Role",
            )

            cover_doc = GeneratedDocument(
                job_card_id=UUID(job_card_id) if job_card_id else None,
                verification_result_id=verification.id,
                kind=DocumentKind.COVER_LETTER.value,
                title=f"Cover Letter - {jd_text[:50]}...",
                markdown_content=cover_md,
                pdf_path=cover_pdf,
                atom_ids_used=atom_ids_used,
                generation_params={"template": request.template},
            )
            session.add(cover_doc)

        await session.flush()

    return verification


async def _build_resume_markdown(
    session: SessionDep,
    jd_text: str,
    atom_ids: list[str],
    template: str,
    sections: list[str],
) -> str:
    """Build resume markdown from atoms."""
    from uuid import UUID

    from models import AtomTable

    atoms = []
    if atom_ids:
        stmt = select(AtomTable).where(AtomTable.id.in_([UUID(a) for a in atom_ids]))
        result = await session.execute(stmt)
        atoms = result.scalars().all()

    # Build markdown (simplified)
    md = f"""---
title: "Professional Resume"
template: {template}
sections: {sections}
---

# Professional Resume

## Summary
[Generated summary based on JD and atoms]

## Experience
"""
    for atom in atoms:
        ctx = atom.context_json
        if ctx.get("kind") == "experience":
            md += f"\n### {ctx.get('role_title', 'Role')} at {ctx.get('employer', 'Company')}\n"
            md += f"- {atom.action}\n"
            for metric in atom.metrics:
                md += (
                    f"  - {metric.get('value')} {metric.get('unit')}: {metric.get('description')}\n"
                )

    if "skills" in sections:
        md += "\n## Skills\n"
        all_tools = set()
        for atom in atoms:
            all_tools.update(atom.tools)
        for tool in sorted(all_tools):
            md += f"- {tool}\n"

    if "education" in sections:
        md += "\n## Education\n"
        for atom in atoms:
            ctx = atom.context_json
            if ctx.get("kind") == "education":
                md += f"\n### {ctx.get('degree', 'Degree')}\n"
                md += f"{ctx.get('institution', 'Institution')}\n"
                if ctx.get("field_of_study"):
                    md += f"Field of Study: {ctx.get('field_of_study')}\n"

    return md


async def _build_cover_letter_markdown(
    session: SessionDep,
    jd_text: str,
    atom_ids: list[str],
    template: str,
) -> str:
    """Build cover letter markdown from atoms."""
    from uuid import UUID

    from models import AtomTable

    atoms = []
    if atom_ids:
        stmt = select(AtomTable).where(AtomTable.id.in_([UUID(a) for a in atom_ids]))
        result = await session.execute(stmt)
        atoms = result.scalars().all()

    md = f"""---
title: "Cover Letter"
template: {template}
---

# Cover Letter

Dear Hiring Manager,

I am writing to express my interest in the position. Based on the job description, my background includes:
"""
    for atom in atoms[:5]:
        ctx = atom.context_json
        if ctx.get("kind") == "experience":
            md += f"\n- {atom.action} at {ctx.get('employer', 'Company')}\n"

    md += """

I would welcome the opportunity to discuss how my experience aligns with your needs.

Sincerely,
[Your Name]
"""
    return md


# Generated Document CRUD
@app.get("/api/v1/documents", response_model=list[GeneratedDocumentResponse])
async def list_documents(
    session: SessionDep,
    job_card_id: Annotated[UUID | None, Query()] = None,
    kind: Annotated[DocumentKind | None, Query()] = None,
):
    """List generated documents with optional filters."""
    stmt = select(GeneratedDocument)

    if job_card_id:
        stmt = stmt.where(GeneratedDocument.job_card_id == job_card_id)
    if kind:
        stmt = stmt.where(GeneratedDocument.kind == kind.value)

    stmt = stmt.order_by(GeneratedDocument.created_at.desc())
    result = await session.execute(stmt)
    return result.scalars().all()


@app.get("/api/v1/documents/{doc_id}", response_model=GeneratedDocumentResponse)
async def get_document(doc_id: UUID, session: SessionDep):
    """Get a specific generated document."""
    doc = await session.get(GeneratedDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@app.patch("/api/v1/documents/{doc_id}", response_model=GeneratedDocumentResponse)
async def update_document(doc_id: UUID, doc_in: GeneratedDocumentUpdate, session: SessionDep):
    """Update a generated document."""
    doc = await session.get(GeneratedDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    update_data = doc_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(doc, field, value)

    doc.updated_at = datetime.now()
    session.add(doc)
    await session.flush()
    await session.refresh(doc)
    return doc


@app.delete("/api/v1/documents/{doc_id}", status_code=204)
async def delete_document(doc_id: UUID, session: SessionDep):
    """Delete a generated document."""
    doc = await session.get(GeneratedDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    await session.delete(doc)
