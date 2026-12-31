from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ── Source audit enum ───────────────────────────────────────────


class Source(StrEnum):
    """Origin of the atom — cheap, useful for verifier trust weighting."""

    RESUME = "resume"
    LINKEDIN = "linkedin"
    INTERVIEW = "interview"
    SELF_REPORTED = "self_reported"
    IMPORTED = "imported"
    OTHER = "other"


# ── Claim components ─────────────────────────────────────────────


class Metric(BaseModel):
    """A quantified outcome. Structured so the verifier compares numbers, not substrings."""

    value: float
    unit: str  # "%", "$", "ms", "users", "hrs/week", "GPA", ...
    description: str  # what the number measures, e.g. "p95 latency reduction"


# ── Context variants (discriminated union on `kind`) ────────────


class ExperienceContext(BaseModel):
    kind: Literal["experience"]
    employer: str
    role_title: str
    start_date: date
    end_date: date | None = None  # None => current role
    location: str | None = None

    @field_validator("end_date")
    @classmethod
    def _end_after_start(cls, v, info):
        start = info.data.get("start_date")
        if v and start and v < start:
            raise ValueError("end_date must be on/after start_date")
        return v


class EducationContext(BaseModel):
    kind: Literal["education"]
    institution: str
    degree: str
    field_of_study: str
    start_date: date
    end_date: date | None = None
    gpa: float | None = None


class ProjectContext(BaseModel):
    kind: Literal["project"]
    project_name: str
    link: str | None = None
    start_date: date | None = None
    end_date: date | None = None


AtomContext = ExperienceContext | EducationContext | ProjectContext


# ── The atom ────────────────────────────────────────────────────


class Atom(BaseModel):
    """One small, individually-embeddable career claim."""

    id: UUID
    context: AtomContext = Field(discriminator="kind")
    action: str  # what was done — the generative source
    tools: list[str] = Field(default_factory=list)
    metrics: list[Metric] = Field(default_factory=list)  # empty => unquantified claim
    detail: str | None = None  # nuance the bullet must not contradict
    source: Source = Source.SELF_REPORTED  # audit trail for verifier trust weighting
    created_at: date
    updated_at: date

    @field_validator("metrics")
    @classmethod
    def _keep_atoms_atomic(cls, v):
        # Discipline guardrail: more than 2 metrics means this is a paragraph,
        # not an atom. Split it into smaller atoms.
        if len(v) > 2:
            raise ValueError(f"Atom has {len(v)} metrics — split it into smaller atoms (max 2)")
        return v


# ── API request/response models ────────────────────────────────


class AtomCreate(BaseModel):
    """Input for creating a new atom (id generated server-side)."""

    context: AtomContext = Field(discriminator="kind")
    action: str
    tools: list[str] = Field(default_factory=list)
    metrics: list[Metric] = Field(default_factory=list)
    detail: str | None = None
    source: Source = Source.SELF_REPORTED


class AtomUpdate(BaseModel):
    """Input for updating an atom (all fields optional)."""

    context: AtomContext | None = Field(default=None, discriminator="kind")
    action: str | None = None
    tools: list[str] | None = None
    metrics: list[Metric] | None = None
    detail: str | None = None
    source: Source | None = None


class AtomResponse(Atom):
    """Atom with server-generated fields."""

    created_at: date
    updated_at: date

    model_config = ConfigDict(from_attributes=True)


# ── Verifier request/response ──────────────────────────────────────


class VerifyRequest(BaseModel):
    """Input for verifying a generated career bullet."""

    action: str
    tools: list[str] = Field(default_factory=list)
    metrics: list[Metric] = Field(default_factory=list)
    detail: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class MatchedMetric(BaseModel):
    """A metric that matched exactly during verification."""

    value: float
    unit: str
    description: str


class VerifiedAtom(BaseModel):
    """An atom that matched the verified bullet."""

    atom_id: UUID
    score: float
    exact_score: float
    semantic_score: float
    matched_metrics: list[MatchedMetric] = Field(default_factory=list)
    matched_tools: list[str] = Field(default_factory=list)
    context: AtomContext = Field(discriminator="kind")


class VerifyResponse(BaseModel):
    """Response from verifying a generated career bullet."""

    matches: list[VerifiedAtom] = Field(default_factory=list)
    query_action: str
    threshold: float = 0.78


# ── Bulk import ──────────────────────────────────────────────────


class ImportRequest(BaseModel):
    """Request to parse text/file into atoms."""

    text: str | None = None  # Raw text (alternative to file upload)
    # File upload handled via multipart/form-data


class ParsedAtom(BaseModel):
    """An atom parsed from text before user confirmation."""

    context_kind: str
    employer: str | None = None
    role_title: str | None = None
    institution: str | None = None
    degree: str | None = None
    field_of_study: str | None = None
    project_name: str | None = None
    technologies: str | None = None
    start_date: str
    end_date: str | None = None
    location: str | None = None
    action: str
    tools: list[str] = []
    metrics: list[Metric] = []
    detail: str | None = None
    source: Source = Source.SELF_REPORTED


class ImportPreviewResponse(BaseModel):
    """Preview of parsed atoms for user review before saving."""

    atoms: list[ParsedAtom] = []
    total_parsed: int
    errors: list[str] = []


class BulkCreateRequest(BaseModel):
    """Request to create multiple atoms at once."""

    atoms: list[AtomCreate]


class BulkCreateResponse(BaseModel):
    """Response from bulk creating atoms."""

    created: int
    failed: int
    atoms: list[AtomResponse] = []
    errors: list[str] = []


# ── Bullet Generator ──────────────────────────────────────────────


class BulletRequest(BaseModel):
    """Request to generate tailored resume bullets for a job description."""

    job_description: str
    max_bullets: int = Field(default=5, ge=1, le=10)
    top_k_atoms: int = Field(default=10, ge=1, le=30)


class GeneratedBullet(BaseModel):
    """A generated bullet with atom citations."""

    bullet: str
    atom_ids: list[str]  # IDs of atoms this bullet cites
    confidence: float  # 0-1, how well the bullet is supported by atoms


class GenerateResponse(BaseModel):
    """Response from generating tailored resume bullets."""

    bullets: list[GeneratedBullet]
    job_description_summary: str
    retrieved_atom_count: int


# ── Export ──────────────────────────────────────────────────────────


class ExportRequest(BaseModel):
    """Request to export achievements to PDF/DOCX/Markdown."""

    atom_ids: list[str] | None = None  # None = all achievements
    format: Literal["pdf", "docx", "md"] = "pdf"
    title: str = "Career Achievements"
    author: str = "Career Vault User"
    role_target: str = "Software Engineer"


class ExportResponse(BaseModel):
    """Response with download info."""

    filename: str
    format: str
    atom_count: int


# ── Phase 1: Profile & Career OS ────────────────────────────────────


class FileKind(StrEnum):
    """Type of uploaded profile file."""

    DEGREE = "degree"
    CERTIFICATE = "certificate"
    RESUME = "resume"
    TRANSCRIPT = "transcript"
    PORTFOLIO = "portfolio"
    OTHER = "other"


# Profile
class UserProfileBase(BaseModel):
    """Base profile fields."""

    full_name: str = Field(min_length=1, max_length=200)
    headline: str | None = Field(default=None, max_length=220)
    summary: str | None = None
    email: str | None = Field(default=None, pattern=r"^[^@]+@[^@]+\.[^@]+$")
    phone: str | None = Field(default=None, max_length=50)
    location: str | None = Field(default=None, max_length=200)
    linkedin_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)
    target_role: str | None = Field(default=None, max_length=100)
    target_industries: list[str] = Field(default_factory=list)
    target_locations: list[str] = Field(default_factory=list)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    timezone: str = "UTC"
    locale: str = "en-US"
    visibility_opt_in: bool = Field(default=False)


class UserProfileCreate(UserProfileBase):
    """Request to create/update profile."""


class UserProfileUpdate(BaseModel):
    """Request to update profile (all fields optional)."""

    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    headline: str | None = Field(default=None, max_length=220)
    summary: str | None = None
    email: str | None = Field(default=None, pattern=r"^[^@]+@[^@]+\.[^@]+$")
    phone: str | None = Field(default=None, max_length=50)
    location: str | None = Field(default=None, max_length=200)
    linkedin_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)
    target_role: str | None = Field(default=None, max_length=100)
    target_industries: list[str] | None = None
    target_locations: list[str] | None = None
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    timezone: str | None = None
    locale: str | None = None
    visibility_opt_in: bool | None = None


class UserProfileResponse(UserProfileBase):
    """Profile with server-generated fields."""

    id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PublicProfileResponse(BaseModel):
    """Public profile fields visible to recruiters (excludes email/phone)."""

    id: UUID
    user_id: UUID
    full_name: str | None = None
    headline: str | None = None
    summary: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    target_role: str | None = None
    target_industries: list[str] = Field(default_factory=list)
    target_locations: list[str] = Field(default_factory=list)
    salary_min: int | None = None
    salary_max: int | None = None
    visibility_opt_in: bool = Field(default=False)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Education
class EducationBase(BaseModel):
    """Base education fields."""

    institution: str = Field(min_length=1, max_length=200)
    degree: str = Field(min_length=1, max_length=200)
    field_of_study: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    gpa: float | None = Field(default=None, ge=0.0, le=4.0)
    honors: str | None = None
    activities: str | None = None
    description: str | None = None


class EducationCreate(EducationBase):
    """Request to create education entry."""


class EducationUpdate(BaseModel):
    """Request to update education (all fields optional)."""

    institution: str | None = Field(default=None, min_length=1, max_length=200)
    degree: str | None = Field(default=None, min_length=1, max_length=200)
    field_of_study: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    gpa: float | None = Field(default=None, ge=0.0, le=4.0)
    honors: str | None = None
    activities: str | None = None
    description: str | None = None


class EducationResponse(EducationBase):
    """Education with server-generated fields."""

    id: UUID
    profile_id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Certification
class CertificationBase(BaseModel):
    """Base certification fields."""

    name: str = Field(min_length=1, max_length=200)
    issuer: str = Field(min_length=1, max_length=200)
    credential_id: str | None = Field(default=None, max_length=100)
    credential_url: str | None = Field(default=None, max_length=500)
    issued_date: date | None = None
    expires_date: date | None = None
    skills: list[str] = Field(default_factory=list)


class CertificationCreate(CertificationBase):
    """Request to create certification entry."""


class CertificationUpdate(BaseModel):
    """Request to update certification (all fields optional)."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    issuer: str | None = Field(default=None, min_length=1, max_length=200)
    credential_id: str | None = Field(default=None, max_length=100)
    credential_url: str | None = Field(default=None, max_length=500)
    issued_date: date | None = None
    expires_date: date | None = None
    skills: list[str] | None = None


class CertificationResponse(CertificationBase):
    """Certification with server-generated fields."""

    id: UUID
    profile_id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Profile File
class ProfileFileBase(BaseModel):
    """Base profile file fields."""

    kind: FileKind
    filename: str
    content_type: str
    size_bytes: int = Field(ge=0)
    storage_path: str


class ProfileFileResponse(ProfileFileBase):
    """Profile file with server-generated fields."""

    id: UUID
    profile_id: UUID
    ocr_text: str | None = None
    parsed_data: dict | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Job Board
class JobSource(StrEnum):
    """Job board source."""

    JSEARCH = "jsearch"
    REMOTEOK = "remoteok"
    MANUAL = "manual"
    MULTI = "multi"


class JobCardBase(BaseModel):
    """Base job card fields."""

    source: JobSource
    external_id: str | None = None
    source_url: str | None = Field(default=None, max_length=1000)
    raw_json: dict | None = None  # Raw API response
    title: str = Field(min_length=1, max_length=300)
    company: str = Field(min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    is_remote: bool = False
    employment_type: str | None = Field(default=None, max_length=50)
    experience_level: str | None = Field(default=None, max_length=50)
    industry: str | None = Field(default=None, max_length=100)
    company_slug: str | None = Field(default=None, max_length=100)
    tags: list[str] = Field(default_factory=list)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    salary_currency: str = "USD"
    salary_period: str = "yearly"
    description: str | None = None
    description_text: str | None = None
    requirements: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    benefits: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    posted_date: date | None = None
    expires_date: date | None = None
    company_logo_url: str | None = Field(default=None, max_length=500)
    company_website: str | None = Field(default=None, max_length=500)


class JobCardCreate(JobCardBase):
    """Request to create job card (manual entry)."""


class JobCardUpdate(BaseModel):
    """Request to update job card (all fields optional)."""

    source: JobSource | None = None
    external_id: str | None = None
    source_url: str | None = Field(default=None, max_length=1000)
    raw_json: dict | None = None
    title: str | None = Field(default=None, min_length=1, max_length=300)
    company: str | None = Field(default=None, min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    is_remote: bool | None = None
    employment_type: str | None = Field(default=None, max_length=50)
    experience_level: str | None = Field(default=None, max_length=50)
    industry: str | None = Field(default=None, max_length=100)
    company_slug: str | None = Field(default=None, max_length=100)
    tags: list[str] | None = None
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    salary_currency: str | None = None
    salary_period: str | None = None
    description: str | None = None
    description_text: str | None = None
    requirements: list[str] | None = None
    responsibilities: list[str] | None = None
    benefits: list[str] | None = None
    skills: list[str] | None = None
    posted_date: date | None = None
    expires_date: date | None = None
    company_logo_url: str | None = Field(default=None, max_length=500)
    company_website: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None


class JobCardResponse(JobCardBase):
    """Job card with server-generated fields."""

    id: UUID
    ingested_at: datetime
    updated_at: datetime
    is_active: bool
    embedding: str | None = None
    content_hash: str | None = None
    search_vector: str | None = None
    match_score: float | None = None

    model_config = ConfigDict(from_attributes=True)


class JobSearchParams(BaseModel):
    """Parameters for job search/filtering."""

    query: str | None = None
    location: str | None = None
    is_remote: bool | None = None
    employment_type: str | None = None
    experience_level: str | None = None
    industry: str | None = None
    tags: str | None = None  # Comma-separated
    salary_min: int | None = Field(default=None, ge=0)
    source: JobSource | None = None
    is_active: bool = True
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    sort_by: Literal["posted_date", "salary_max", "title", "company", "match"] = "posted_date"
    sort_order: Literal["asc", "desc"] = "desc"
    min_match: int | None = Field(default=None, ge=0, le=100)


class JobSearchResponse(BaseModel):
    """Paginated job search results."""

    jobs: list[JobCardResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# Job Match
class MatchBreakdown(BaseModel):
    """Match score breakdown."""

    keyword_score: float = Field(ge=0.0, le=100.0)
    semantic_score: float = Field(ge=0.0, le=100.0)
    hard_filter_score: float = Field(ge=0.0, le=100.0)
    gaps: list[str] = Field(default_factory=list)


class MatchResponse(BaseModel):
    """Job match response for a specific job against the profile."""

    job_id: UUID
    overall_score: float = Field(ge=0.0, le=100.0)
    breakdown: MatchBreakdown
    matched_at: datetime


class JobMatchBase(BaseModel):
    """Base job match fields."""

    job_id: UUID
    profile_id: UUID
    overall_score: float = Field(default=0.0, ge=0.0, le=100.0)
    keyword_score: float = Field(default=0.0, ge=0.0, le=100.0)
    semantic_score: float = Field(default=0.0, ge=0.0, le=100.0)
    hard_filter_score: float = Field(default=0.0, ge=0.0, le=100.0)
    gaps_json: dict = Field(default_factory=dict)


class JobMatchResponse(JobMatchBase):
    """Job match with server-generated fields."""

    id: UUID
    matched_at: datetime

    model_config = ConfigDict(from_attributes=True)


# User Job Actions
class UserJobActionEnum(StrEnum):
    """User action on a job card."""

    SAVE = "save"
    UNSAVE = "unsave"
    APPLY = "apply"
    DISMISS = "dismiss"


class UserJobActionBase(BaseModel):
    """Base user job action fields."""

    profile_id: UUID
    job_id: UUID
    action: UserJobActionEnum
    metadata_json: dict | None = None


class UserJobActionResponse(UserJobActionBase):
    """User job action with server-generated fields."""

    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Ingestion Run
class IngestionRunBase(BaseModel):
    """Base ingestion run fields."""

    source: JobSource
    jobs_fetched: int = 0
    jobs_inserted: int = 0
    jobs_updated: int = 0
    errors_json: dict | None = None


class IngestionRunCreate(IngestionRunBase):
    """Request to create ingestion run log."""

    started_at: datetime


class IngestionRunResponse(IngestionRunBase):
    """Ingestion run with server-generated fields."""

    id: UUID
    started_at: datetime
    finished_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


# Job Board Stats
class JobStatsResponse(BaseModel):
    """Job board statistics."""

    total_jobs: int
    active_jobs: int
    by_source: dict[str, int]
    by_remote_policy: dict[str, int]
    by_experience_level: dict[str, int]
    latest_ingestion: IngestionRunResponse | None = None


# Verification Result
class VerificationResultBase(BaseModel):
    """Base verification result fields."""

    job_card_id: str | None = None
    jd_text: str = Field(min_length=1)
    jd_hash: str = Field(min_length=1, max_length=64)
    bullets: list[dict] = Field(default_factory=list)
    matched_atom_ids: list[str] = Field(default_factory=list)
    unmatched_bullets: list[str] = Field(default_factory=list)
    overall_score: float = Field(default=0.0, ge=0.0, le=1.0)
    threshold: float = Field(default=0.78, ge=0.0, le=1.0)


class VerificationResultCreate(VerificationResultBase):
    """Request to create verification result."""


class VerificationResultResponse(VerificationResultBase):
    """Verification result with server-generated fields."""

    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Generated Document
class DocumentKind(StrEnum):
    """Type of generated document."""

    RESUME = "resume"
    COVER_LETTER = "cover_letter"
    COMBINED = "combined"


class GeneratedDocumentBase(BaseModel):
    """Base generated document fields."""

    job_card_id: str | None = None
    verification_result_id: str | None = None
    kind: DocumentKind
    title: str = Field(min_length=1, max_length=300)
    markdown_content: str = Field(min_length=1)
    pdf_path: str | None = None
    docx_path: str | None = None
    atom_ids_used: list[str] = Field(default_factory=list)
    generation_params: dict = Field(default_factory=dict)


class GeneratedDocumentCreate(GeneratedDocumentBase):
    """Request to create generated document."""


class GeneratedDocumentUpdate(BaseModel):
    """Request to update generated document (all fields optional)."""

    job_card_id: str | None = None
    verification_result_id: str | None = None
    kind: DocumentKind | None = None
    title: str | None = Field(default=None, min_length=1, max_length=300)
    markdown_content: str | None = None
    pdf_path: str | None = None
    docx_path: str | None = None
    atom_ids_used: list[str] | None = None
    generation_params: dict | None = None


class GeneratedDocumentResponse(GeneratedDocumentBase):
    """Generated document with server-generated fields."""

    id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# JD Verification + Generation Request
class VerifyAndGenerateRequest(BaseModel):
    """Request to verify a JD against atoms and generate tailored documents."""

    job_card_id: str | None = None  # If provided, use job_card's JD
    jd_text: str | None = None  # Alternative: paste JD directly
    generate_resume: bool = True
    generate_cover_letter: bool = True
    template: Literal["modern", "classic", "minimal"] = "modern"
    sections: list[
        Literal["summary", "experience", "skills", "education", "certifications", "projects"]
    ] = Field(default_factory=lambda: ["summary", "experience", "skills", "education"])
    max_bullets_per_role: int = Field(default=5, ge=1, le=10)


class VerifyAndGenerateResponse(BaseModel):
    """Response from verifying a JD and generating tailored documents."""

    verification: VerificationResultResponse
    documents: list[GeneratedDocumentResponse]


# ── Auth schemas ───────────────────────────────────────────────


class UserRegister(BaseModel):
    """Request to register a new user account."""

    email: str = Field(pattern=r"^[^@]+@[^@]+\.[^@]+$")
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="job_seeker")


class UserLogin(BaseModel):
    """Request to log in an existing user."""

    email: str = Field(pattern=r"^[^@]+@[^@]+\.[^@]+$")
    password: str = Field(min_length=1)


class EmailVerificationRequest(BaseModel):
    """Request to verify an email using a one-time verification token."""

    token: str


class ResendVerificationRequest(BaseModel):
    """Request to resend the email verification link."""

    email: str = Field(pattern=r"^[^@]+@[^@]+\.[^@]+$")


class UserResponse(BaseModel):
    """Public user representation returned after auth operations."""

    id: UUID
    email: str
    role: str
    email_verified: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    """Placeholder token response (session-based auth; included for completeness)."""

    access_token: str | None = None
    token_type: str = "bearer"
