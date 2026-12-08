from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ── Source audit enum ───────────────────────────────────────────

class Source(str, Enum):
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
    unit: str              # "%", "$", "ms", "users", "hrs/week", "GPA", ...
    description: str       # what the number measures, e.g. "p95 latency reduction"


# ── Context variants (discriminated union on `kind`) ────────────

class ExperienceContext(BaseModel):
    kind: Literal["experience"]
    employer: str
    role_title: str
    start_date: date
    end_date: date | None = None   # None => current role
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
    id: str
    context: AtomContext = Field(discriminator="kind")
    action: str                            # what was done — the generative source
    tools: list[str] = Field(default_factory=list)
    metrics: list[Metric] = Field(default_factory=list)   # empty => unquantified claim
    detail: str | None = None           # nuance the bullet must not contradict
    source: Source = Source.SELF_REPORTED  # audit trail for verifier trust weighting
    created_at: date
    updated_at: date

    @field_validator("metrics")
    @classmethod
    def _keep_atoms_atomic(cls, v):
        # Discipline guardrail: more than 2 metrics means this is a paragraph,
        # not an atom. Split it into smaller atoms.
        if len(v) > 2:
            raise ValueError(
                f"Atom has {len(v)} metrics — split it into smaller atoms (max 2)"
            )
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
    atom_id: str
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
    confidence: float    # 0-1, how well the bullet is supported by atoms


class GenerateResponse(BaseModel):
    """Response from generating tailored resume bullets."""
    bullets: list[GeneratedBullet]
    job_description_summary: str
    retrieved_atom_count: int