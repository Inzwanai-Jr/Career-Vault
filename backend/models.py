from __future__ import annotations

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy import ForeignKey
from sqlmodel import JSON, Column, Field, SQLModel

if TYPE_CHECKING:
    from schemas import AtomCreate


class SourceEnum(StrEnum):
    """Origin of the atom — cheap, useful for verifier trust weighting."""

    RESUME = "resume"
    LINKEDIN = "linkedin"
    INTERVIEW = "interview"
    SELF_REPORTED = "self_reported"
    IMPORTED = "imported"
    OTHER = "other"


class ContextKind(StrEnum):
    """Context type for atoms."""

    EXPERIENCE = "experience"
    EDUCATION = "education"
    PROJECT = "project"


class UserRole(StrEnum):
    """User role for authorization."""

    JOB_SEEKER = "job_seeker"
    RECRUITER = "recruiter"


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
    user_id: UUID = Field(foreign_key="users.id", nullable=True, index=True)
    guest_session_id: UUID | None = Field(
        default=None,
        sa_column=Column(
            sa.Uuid(),
            ForeignKey("guest_sessions.id", ondelete="SET NULL"),
            index=True,
            nullable=True,
        ),
    )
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
    def from_schema(cls, atom_create: AtomCreate, user_id: UUID | None = None) -> AtomTable:
        """Create table row from AtomCreate schema."""

        return cls(
            context_kind=atom_create.context.kind,
            context_json=atom_create.context.model_dump(mode="json"),
            action=atom_create.action,
            tools=atom_create.tools,
            metrics=[m.model_dump(mode="json") for m in atom_create.metrics],
            detail=atom_create.detail,
            source=atom_create.source.value,
            user_id=user_id,
        )


class AtomEmbeddingTable(SQLModel, table=True):
    """Vector embedding for an atom — enables semantic search (pgvector)."""

    __tablename__ = "atom_embeddings"

    atom_id: UUID = Field(foreign_key="atoms.id", primary_key=True, ondelete="CASCADE")
    embedding: str = Field(sa_column=Column(sa.Text, nullable=False))  # vector(1536) as text
    model_version: str = Field(max_length=64, nullable=False)
    content_hash: str = Field(max_length=64, nullable=False)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )

    # Note: HNSW index created via migration (not supported declaratively in SQLModel)


# ── Phase 1: Profile & Career OS tables ──────────────────────────────


class FileKind(StrEnum):
    """Type of uploaded profile file."""

    DEGREE = "degree"
    CERTIFICATE = "certificate"
    RESUME = "resume"
    TRANSCRIPT = "transcript"
    PORTFOLIO = "portfolio"
    OTHER = "other"


class Education(SQLModel, table=True):
    """Educational background — degree, institution, dates, honors."""

    __tablename__ = "education"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    profile_id: UUID = Field(foreign_key="user_profile.id", nullable=False, index=True)
    atom_id: UUID | None = Field(
        foreign_key="atoms.id", default=None, index=True
    )  # links to the AtomTable row representing this education entry
    user_id: UUID = Field(foreign_key="users.id", nullable=True, index=True)
    guest_session_id: UUID | None = Field(
        default=None,
        sa_column=Column(
            sa.Uuid(),
            ForeignKey("guest_sessions.id", ondelete="SET NULL"),
            index=True,
            nullable=True,
        ),
    )

    institution: str = Field(nullable=False)
    degree: str = Field(nullable=False)  # e.g., "Bachelor of Science", "Master of Arts"
    field_of_study: str | None = Field(default=None)  # e.g., "Computer Science"
    start_date: date | None = Field(default=None)
    end_date: date | None = Field(default=None)  # None = in progress / expected graduation
    gpa: float | None = Field(default=None, ge=0.0, le=4.0)
    honors: str | None = Field(default=None)  # Dean's list, cum laude, etc.
    activities: str | None = Field(default=None)  # Clubs, societies, projects
    description: str | None = Field(default=None)  # Relevant coursework, thesis, etc.

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )

    # No ORM relationship on "many" side to avoid circular ref issues
    # Access via: session.exec(select(Education).where(Education.profile_id == profile_id))


class Certification(SQLModel, table=True):
    """Professional certifications and licenses."""

    __tablename__ = "certification"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    profile_id: UUID = Field(foreign_key="user_profile.id", nullable=False, index=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=True, index=True)
    guest_session_id: UUID | None = Field(
        default=None,
        sa_column=Column(
            sa.Uuid(),
            ForeignKey("guest_sessions.id", ondelete="SET NULL"),
            index=True,
            nullable=True,
        ),
    )

    name: str = Field(nullable=False)  # e.g., "AWS Certified Solutions Architect"
    issuer: str = Field(nullable=False)  # e.g., "Amazon Web Services"
    credential_id: str | None = Field(default=None)  # Cert number / license number
    credential_url: str | None = Field(default=None)  # Verification URL
    issued_date: date | None = Field(default=None)
    expires_date: date | None = Field(default=None)  # None = doesn't expire
    skills: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )  # Keywords for matching

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )

    # No ORM relationship on "many" side to avoid circular ref issues


class ProfileFile(SQLModel, table=True):
    """Uploaded files attached to the profile (degrees, certs, resume PDFs, etc.)."""

    __tablename__ = "profile_file"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    profile_id: UUID = Field(foreign_key="user_profile.id", nullable=False, index=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=True, index=True)
    guest_session_id: UUID | None = Field(
        default=None,
        sa_column=Column(
            sa.Uuid(),
            ForeignKey("guest_sessions.id", ondelete="SET NULL"),
            index=True,
            nullable=True,
        ),
    )

    kind: str = Field(nullable=False)  # FileKind enum values
    filename: str = Field(nullable=False)  # Original filename
    content_type: str = Field(nullable=False)  # MIME type
    size_bytes: int = Field(nullable=False)
    storage_path: str = Field(nullable=False)  # Relative path in volume / object store
    # Optional metadata
    ocr_text: str | None = Field(default=None)  # Extracted text for search/parsing
    parsed_data: dict | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )  # Structured data from document AI

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )

    # No ORM relationship on "many" side to avoid circular ref issues


class UserProfile(SQLModel, table=True):
    """Single-user profile — Career Vault is local-first, single-tenant."""

    __tablename__ = "user_profile"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    # Identity
    full_name: str = Field(nullable=False)
    headline: str | None = Field(default=None, max_length=220)  # LinkedIn-style headline
    summary: str | None = Field(default=None)  # Professional summary / bio
    # Contact
    email: str | None = Field(default=None)
    phone: str | None = Field(default=None)
    location: str | None = Field(default=None)  # City, State/Country
    linkedin_url: str | None = Field(default=None)
    github_url: str | None = Field(default=None)
    portfolio_url: str | None = Field(default=None)
    # Targeting
    target_role: str | None = Field(default=None)  # e.g., "Senior Software Engineer"
    target_industries: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    target_locations: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )  # Remote, cities
    salary_min: int | None = Field(default=None)  # Annual USD
    salary_max: int | None = Field(default=None)
    # Settings
    timezone: str = Field(default="UTC")
    locale: str = Field(default="en-US")
    visibility_opt_in: bool = Field(default=False, nullable=False)
    # Timestamps
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )

    # No ORM relationships to avoid forward-ref resolution issues
    # Query related objects via foreign key: session.exec(select(Education).where(Education.profile_id == profile.id))


class JobSource(StrEnum):
    """Job board source."""

    JSEARCH = "jsearch"
    REMOTEOK = "remoteok"
    MANUAL = "manual"


class JobCard(SQLModel, table=True):
    """Aggregated job posting from JSearch/RemoteOK or manual entry."""

    __tablename__ = "job_card"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)

    # Source tracking
    source: str = Field(nullable=False, index=True)  # JobSource enum
    external_id: str | None = Field(default=None, index=True)  # Provider's ID
    source_url: str | None = Field(default=None)  # Original posting URL
    raw_json: dict | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )  # Raw API response

    # Core job data
    title: str = Field(nullable=False, index=True)
    company: str = Field(nullable=False, index=True)
    location: str | None = Field(default=None, index=True)  # "San Francisco, CA" or "Remote"
    is_remote: bool = Field(default=False, index=True)
    employment_type: str | None = Field(default=None)  # full-time, contract, internship
    experience_level: str | None = Field(default=None)  # entry, mid, senior, lead, executive
    industry: str | None = Field(default=None, index=True)  # Industry/category
    company_slug: str | None = Field(default=None)  # For RemoteOK company lookup
    tags: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )  # General tags

    # Compensation (may be null)
    salary_min: int | None = Field(default=None)  # Annual USD
    salary_max: int | None = Field(default=None)
    salary_currency: str = Field(default="USD")
    salary_period: str = Field(default="yearly")  # yearly, monthly, hourly

    # Description & requirements
    description: str | None = Field(default=None)  # Full HTML/text
    description_text: str | None = Field(default=None)  # Plain text for embedding/search
    requirements: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    responsibilities: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    benefits: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    skills: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )  # Extracted/normalized

    # Metadata
    posted_date: date | None = Field(default=None, index=True)
    expires_date: date | None = Field(default=None)
    company_logo_url: str | None = Field(default=None)
    company_website: str | None = Field(default=None)

    # Ingestion tracking
    ingested_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )
    is_active: bool = Field(default=True, index=True)

    # Search vector (pgvector) - populated by background job
    embedding: str | None = Field(
        default=None, sa_column=Column(sa.Text, nullable=True)
    )  # vector(1536) as text
    content_hash: str | None = Field(default=None, max_length=64)

    # Full-text search vector (tsvector) - populated by trigger or background job
    search_vector: str | None = Field(default=None, sa_column=Column(sa.Text, nullable=True))


class JobMatch(SQLModel, table=True):
    """Pre-computed match score between a job and the user profile."""

    __tablename__ = "job_match"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    job_id: UUID = Field(foreign_key="job_card.id", nullable=False, index=True)
    profile_id: UUID = Field(foreign_key="user_profile.id", nullable=False, index=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)

    # Match scores (0-100)
    overall_score: float = Field(default=0.0, ge=0.0, le=100.0)
    keyword_score: float = Field(default=0.0, ge=0.0, le=100.0)
    semantic_score: float = Field(default=0.0, ge=0.0, le=100.0)
    hard_filter_score: float = Field(default=0.0, ge=0.0, le=100.0)

    # Gaps: skills/requirements from job not in profile
    gaps_json: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))

    matched_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )


class UserJobAction(StrEnum):
    """User action on a job card."""

    SAVE = "save"
    UNSAVE = "unsave"
    APPLY = "apply"
    DISMISS = "dismiss"


class UserJobActionTable(SQLModel, table=True):
    """User actions on job cards (save, apply, dismiss)."""

    __tablename__ = "user_job_action"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    profile_id: UUID = Field(foreign_key="user_profile.id", nullable=False, index=True)
    job_id: UUID = Field(foreign_key="job_card.id", nullable=False, index=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    action: str = Field(nullable=False)  # UserJobAction enum
    metadata_json: dict | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    # e.g., for APPLY: { "cover_letter": "...", "referral_url": "..." }

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )


class IngestionRun(SQLModel, table=True):
    """Log of a job ingestion run from external APIs."""

    __tablename__ = "ingestion_run"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    source: str = Field(nullable=False)  # JobSource enum
    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    started_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )
    finished_at: datetime | None = Field(default=None)
    jobs_fetched: int = Field(default=0)
    jobs_inserted: int = Field(default=0)
    jobs_updated: int = Field(default=0)
    errors_json: dict | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    # e.g., { "errors": [{"job_id": "...", "error": "..."}], "rate_limited": true }


class VerificationResult(SQLModel, table=True):
    """Result of verifying a generated bullet against stored atoms for a specific JD."""

    __tablename__ = "verification_result"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)

    # Links
    job_card_id: UUID | None = Field(foreign_key="job_card.id", default=None, index=True)
    # If null, this was a manual JD verification (not from job board)

    # Input
    jd_text: str = Field(nullable=False)  # The job description that was verified against
    jd_hash: str = Field(max_length=64, nullable=False, index=True)  # For dedup/caching

    # Generated bullets that were verified
    bullets: list[dict] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    # Each bullet: { "bullet": str, "atom_ids": list[str], "confidence": float }

    # Verification outcome
    matched_atom_ids: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    unmatched_bullets: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )  # Bullet texts that had no support
    overall_score: float = Field(default=0.0, ge=0.0, le=1.0)  # Aggregate confidence
    threshold: float = Field(default=0.78)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )


class DocumentKind(StrEnum):
    """Type of generated document."""

    RESUME = "resume"
    COVER_LETTER = "cover_letter"
    COMBINED = "combined"  # Resume + cover letter with page break


class GeneratedDocument(SQLModel, table=True):
    """A tailored resume or cover letter generated for a specific job."""

    __tablename__ = "generated_document"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=True, index=True)
    guest_session_id: UUID | None = Field(
        default=None,
        sa_column=Column(
            sa.Uuid(),
            ForeignKey("guest_sessions.id", ondelete="SET NULL"),
            index=True,
            nullable=True,
        ),
    )

    # Links
    job_card_id: UUID | None = Field(foreign_key="job_card.id", default=None, index=True)
    verification_result_id: UUID | None = Field(
        foreign_key="verification_result.id", default=None, index=True
    )

    kind: str = Field(nullable=False)  # DocumentKind enum
    title: str = Field(nullable=False)  # e.g., "Resume - Senior Software Engineer at Acme Corp"

    # Content
    markdown_content: str = Field(nullable=False)  # Source markdown (single source of truth)
    # Rendered outputs (paths in volume)
    pdf_path: str | None = Field(default=None)
    docx_path: str | None = Field(default=None)

    # Metadata
    atom_ids_used: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    generation_params: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    # e.g., { "template": "modern", "sections": ["summary", "experience", "skills", "education"] }

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )


class UserTable(SQLModel, table=True):
    """Application user — owns profiles, atoms, jobs, and sessions."""

    __tablename__ = "users"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    email: str = Field(unique=True, index=True, nullable=False)
    password_hash: str = Field(nullable=False)
    role: str = Field(default="job_seeker", nullable=False)  # "job_seeker" | "recruiter"
    email_verified: bool = Field(default=False, nullable=False)
    was_guest: bool = Field(default=False, nullable=False)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )


class SessionTable(SQLModel, table=True):
    """Server-side session — tracks authenticated users via HttpOnly cookie."""

    __tablename__ = "sessions"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    expires_at: datetime = Field(nullable=False)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )


class EmailVerificationToken(SQLModel, table=True):
    """One-time email verification token — links a user to a verification challenge."""

    __tablename__ = "email_verification_tokens"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    token: str = Field(unique=True, index=True, nullable=False)
    expires_at: datetime = Field(nullable=False)
    used_at: datetime | None = Field(default=None)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )


class GuestSessionTable(SQLModel, table=True):
    """Guest session — tracks anonymous users via HttpOnly cookie for tailoring cap."""

    __tablename__ = "guest_sessions"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    ip_address: str = Field(index=True, nullable=False)
    tailor_runs_count: int = Field(default=0, nullable=False)
    expires_at: datetime = Field(nullable=False)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )


class AnalyticsEventTable(SQLModel, table=True):
    """Analytics event — records user/guest funnel events for activation measurement."""

    __tablename__ = "analytics_events"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    event: str = Field(index=True, nullable=False)
    user_id: UUID | None = Field(default=None, foreign_key="users.id", index=True)
    guest_session_id: UUID | None = Field(
        default=None,
        sa_column=Column(
            sa.Uuid(),
            ForeignKey("guest_sessions.id", ondelete="SET NULL"),
            index=True,
            nullable=True,
        ),
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC).replace(tzinfo=None), nullable=False
    )
    metadata_json: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
