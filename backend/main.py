import json
import secrets
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from config import settings
from database import SessionDep, init_db
from fastapi import (
    Cookie,
    Depends,
    FastAPI,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from models import (
    AnalyticsEventTable,
    AtomTable,
    Certification,
    Education,
    EmailVerificationToken,
    GeneratedDocument,
    GuestSessionTable,
    JobCard,
    JobMatch,
    ProfileFile,
    SessionTable,
    UserJobActionTable,
    UserProfile,
    UserTable,
    VerificationResult,
)
from passlib.context import CryptContext
from pydantic import BaseModel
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
    EducationContext,
    EducationCreate,
    EducationResponse,
    EducationUpdate,
    EmailVerificationRequest,
    ExportRequest,
    FileKind,
    GeneratedDocumentResponse,
    GeneratedDocumentUpdate,
    GenerateResponse,
    ImportPreviewResponse,
    IngestionRunResponse,
    JobCardCreate,
    JobCardResponse,
    JobCardUpdate,
    JobSearchResponse,
    JobSource,
    JobStatsResponse,
    MatchBreakdown,
    MatchedMetric,
    MatchResponse,
    ParsedAtom,
    ProfileFileResponse,
    PublicProfileResponse,
    ResendVerificationRequest,
    Source,
    # Phase 1 schemas
    UserJobActionEnum,
    UserJobActionResponse,
    UserLogin,
    # Phase 1 schemas
    UserProfileCreate,
    UserProfileResponse,
    UserProfileUpdate,
    UserRegister,
    UserResponse,
    VerifiedAtom,
    VerifyAndGenerateRequest,
    VerifyAndGenerateResponse,
    VerifyRequest,
    VerifyResponse,
)
from services.export import export_achievements, render_pdf_with_weasyprint
from services.extract import extract_text, validate_file_size
from services.generate import generate_bullets
from services.ingestion import JobIngestionService, get_ingestion_stats, run_manual_ingestion
from services.llm import COVER_LETTER_PROMPT, RESUME_PROMPT, get_llm_client
from services.parse import parse_text_to_atoms
from services.verifier import store_atom_embedding, verify_bullet
from sqlmodel import func, select, text, update

app = FastAPI(title="Career Vault API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Guest-session cookie: when get_current_user creates a guest session for an
# unauthenticated request it stores the guest id on request.state and raises
# HTTPException(401). Starlette rebuilds the error response, so the cookie set
# on the dependency's response object is lost. We re-set it here via the
# exception handler so clients receive the guest_session_id cookie.
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    guest_id = getattr(request.state, "guest_session_id", None)
    response = JSONResponse(
        content={"detail": exc.detail},
        status_code=exc.status_code,
    )
    if guest_id:
        _set_guest_cookie(response, guest_id)
    return response


# Global ingestion service instance
_ingestion_service: JobIngestionService | None = None

# ── Auth infrastructure ────────────────────────────────────────

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

# In-memory rate-limit attempts per IP per endpoint: { "endpoint:ip": [timestamps] }
_rate_limit_attempts: dict[str, list[float]] = {}


def _client_ip(request: Request) -> str:
    """Extract real client IP from X-Forwarded-For when behind trusted proxies."""
    if settings.trusted_proxy_hops > 0:
        xff = request.headers.get("x-forwarded-for", "")
        hops = [h.strip() for h in xff.split(",") if h.strip()]
        if len(hops) > settings.trusted_proxy_hops:
            return hops[-settings.trusted_proxy_hops - 1]
    return request.client.host if request.client else "unknown"


def _check_rate_limit(
    request: Request, endpoint: str, limit: int = 5, window: float = 60.0
) -> None:
    """Allow at most `limit` requests per `window` seconds per IP+endpoint."""
    ip = _client_ip(request)
    now = time.time()
    key = f"{endpoint}:{ip}"
    timestamps = [t for t in _rate_limit_attempts.get(key, []) if now - t < window]
    if len(timestamps) >= limit:
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")
    timestamps.append(now)
    _rate_limit_attempts[key] = timestamps


def _set_session_cookie(response: Response, session_id: str) -> None:
    response.set_cookie(
        key="session_id",
        value=session_id,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key="session_id", path="/", httponly=True, samesite="lax")


def _set_guest_cookie(response: Response, session_id: str) -> None:
    response.set_cookie(
        key="guest_session_id",
        value=session_id,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
        max_age=86400,
    )


async def get_current_user(
    session: SessionDep,
    session_id: str | None = Cookie(default=None),
) -> UserTable:
    """FastAPI dependency: authenticate the request via the HttpOnly session cookie."""
    if session_id is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    session_row = await session.get(SessionTable, session_id)
    if session_row is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    now = datetime.now(UTC).replace(tzinfo=None)
    if session_row.expires_at <= now:
        raise HTTPException(status_code=401, detail="Session expired")
    user = await session.get(UserTable, session_row.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user


async def require_verified_user(
    current_user: UserTable = Depends(get_current_user),
) -> UserTable:
    """FastAPI dependency: require an authenticated, email-verified user."""
    if not current_user.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Email not verified. Verify your email before performing this action.",
        )
    return current_user


async def require_recruiter(
    current_user: UserTable = Depends(require_verified_user),
) -> UserTable:
    """FastAPI dependency: require an authenticated, verified recruiter."""
    if current_user.role != "recruiter":
        raise HTTPException(status_code=403, detail="Recruiter access required")
    return current_user


async def get_actor_or_create(
    request: Request,
    response: Response,
    session: SessionDep,
) -> tuple[UUID | None, UUID | None]:
    """Resolve authenticated user or create/reuse a guest session.

    Returns (user_id, guest_session_id) — exactly one is non-None.
    Runs before require_tailor_rate_limit in endpoints that need rate limiting.
    """
    # Try to resolve an authenticated user from the session cookie
    session_id = request.cookies.get("session_id")
    if session_id:
        session_row = await session.get(SessionTable, session_id)
        if session_row is not None:
            now = datetime.now(UTC).replace(tzinfo=None)
            if session_row.expires_at > now:
                user = await session.get(UserTable, session_row.user_id)
                if user is not None:
                    return (user.id, None)

    # No valid user session — check for a guest session cookie
    guest_cookie = request.cookies.get("guest_session_id")
    if guest_cookie:
        try:
            guest_id = UUID(guest_cookie)
        except ValueError:
            guest_id = None
        if guest_id is not None:
            guest_row = await session.get(GuestSessionTable, guest_id)
            if guest_row is not None:
                now = datetime.now(UTC).replace(tzinfo=None)
                if guest_row.expires_at > now:
                    return (None, guest_id)

    # No valid actor — create a new guest session
    guest_row = GuestSessionTable(
        ip_address=_client_ip(request),
        expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=24),
    )
    session.add(guest_row)
    await session.flush()
    await session.refresh(guest_row)
    _set_guest_cookie(response, str(guest_row.id))
    await emit_analytics(session, "guest_session_created", guest_session_id=guest_row.id)
    return (None, guest_row.id)


async def get_actor_existing(
    request: Request,
    session: SessionDep,
) -> UserTable | GuestSessionTable | None:
    """Resolve authenticated user or existing guest session without creating.

    Returns the matched UserTable or GuestSessionTable, or None when no actor
    exists. Read-only: never creates a guest session.
    """
    session_id = request.cookies.get("session_id")
    if session_id:
        session_row = await session.get(SessionTable, session_id)
        if session_row is not None:
            now = datetime.now(UTC).replace(tzinfo=None)
            if session_row.expires_at > now:
                user = await session.get(UserTable, session_row.user_id)
                if user is not None:
                    return user

    guest_cookie = request.cookies.get("guest_session_id")
    if guest_cookie:
        try:
            guest_id = UUID(guest_cookie)
        except ValueError:
            guest_id = None
        if guest_id is not None:
            guest_row = await session.get(GuestSessionTable, guest_id)
            if guest_row is not None:
                now = datetime.now(UTC).replace(tzinfo=None)
                if guest_row.expires_at > now:
                    return guest_row

    return None


async def require_tailor_rate_limit(
    request: Request,
) -> None:
    """IP-based rate limiting for the tailor endpoint (5/min per IP).

    Must be ordered before get_actor_or_create so a 429 prevents guest
    session creation. The per-guest cap (max 1 tailor run) is enforced
    via atomic UPDATE in the POST /tailor body.
    """
    _check_rate_limit(request, "tailor")


@app.on_event("startup")
async def startup():
    global _ingestion_service
    await init_db()

    # Start job ingestion scheduler
    from database import async_session_maker

    _ingestion_service = JobIngestionService(async_session_maker)
    _ingestion_service.start()


@app.on_event("shutdown")
async def shutdown():
    global _ingestion_service
    if _ingestion_service:
        _ingestion_service.stop()


@app.get("/health")
def health_check():
    return {"status": "ok"}


# ── Auth ───────────────────────────────────────────────────────


@app.post("/api/v1/auth/register", response_model=UserResponse, status_code=201)
async def register(
    user_in: UserRegister,
    request: Request,
    response: Response,
    session: SessionDep,
):
    _check_rate_limit(request, "register")
    existing = (
        await session.execute(select(UserTable).where(UserTable.email == user_in.email))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")
    user = UserTable(
        email=user_in.email,
        password_hash=pwd_context.hash(user_in.password),
        role=user_in.role,
    )
    session.add(user)
    await session.flush()
    await session.refresh(user)

    # Create email verification token and mock-send the verification link
    token = EmailVerificationToken(
        user_id=user.id,
        token=secrets.token_urlsafe(32),
        expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=24),
    )
    session.add(token)
    await session.flush()
    # Mock email delivery: log the verification link for dev/testing
    print(
        f"[EMAIL] Verify email for {user.id}: "
        f"http://localhost:8000/api/v1/auth/verify-email?token={token.token}"
    )

    session_row = SessionTable(
        user_id=user.id,
        expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=7),
    )
    session.add(session_row)
    await session.flush()
    await session.refresh(session_row)

    _set_session_cookie(response, str(session_row.id))

    # Merge guest-owned data into the new account if a guest session cookie exists
    guest_cookie = request.cookies.get("guest_session_id")
    if guest_cookie:
        try:
            guest_id = UUID(guest_cookie)
        except ValueError:
            guest_id = None
        if guest_id is not None:
            guest_row = await session.get(GuestSessionTable, guest_id)
            if guest_row is not None:
                await session.execute(
                    update(AtomTable)
                    .where(AtomTable.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.execute(
                    update(Education)
                    .where(Education.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.execute(
                    update(Certification)
                    .where(Certification.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.execute(
                    update(ProfileFile)
                    .where(ProfileFile.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.execute(
                    update(GeneratedDocument)
                    .where(GeneratedDocument.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                # Reassign analytics before deleting the guest row (ondelete=SET NULL)
                await session.execute(
                    update(AnalyticsEventTable)
                    .where(AnalyticsEventTable.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.delete(guest_row)
                response.delete_cookie(
                    key="guest_session_id", path="/", httponly=True, samesite="lax"
                )
                user.was_guest = True
                session.add(
                    AnalyticsEventTable(
                        event="register_completed",
                        user_id=user.id,
                        metadata_json={
                            "converted_from_guest": True,
                            "guest_session_id": str(guest_id),
                        },
                    )
                )
                await session.flush()

    return user


@app.post("/api/v1/auth/login", response_model=UserResponse)
async def login(
    user_in: UserLogin,
    request: Request,
    response: Response,
    session: SessionDep,
):
    _check_rate_limit(request, "login")
    user = (
        await session.execute(select(UserTable).where(UserTable.email == user_in.email))
    ).scalar_one_or_none()
    if not user or not pwd_context.verify(user_in.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    session_row = SessionTable(
        user_id=user.id,
        expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=7),
    )
    session.add(session_row)
    await session.flush()
    await session.refresh(session_row)

    _set_session_cookie(response, str(session_row.id))

    # Merge guest-owned data into the account on login (no was_guest flag)
    guest_cookie = request.cookies.get("guest_session_id")
    if guest_cookie:
        try:
            guest_id = UUID(guest_cookie)
        except ValueError:
            guest_id = None
        if guest_id is not None:
            guest_row = await session.get(GuestSessionTable, guest_id)
            if guest_row is not None:
                await session.execute(
                    update(AtomTable)
                    .where(AtomTable.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.execute(
                    update(Education)
                    .where(Education.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.execute(
                    update(Certification)
                    .where(Certification.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.execute(
                    update(ProfileFile)
                    .where(ProfileFile.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.execute(
                    update(GeneratedDocument)
                    .where(GeneratedDocument.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.execute(
                    update(AnalyticsEventTable)
                    .where(AnalyticsEventTable.guest_session_id == guest_id)
                    .values(user_id=user.id)
                )
                await session.delete(guest_row)
                response.delete_cookie(
                    key="guest_session_id", path="/", httponly=True, samesite="lax"
                )
                await session.flush()

    return user


@app.post("/api/v1/auth/logout", status_code=204)
async def logout(
    request: Request,
    response: Response,
    session: SessionDep,
    current_user: UserTable = Depends(get_current_user),
):
    session_id = request.cookies.get("session_id")
    if session_id:
        session_row = await session.get(SessionTable, session_id)
        if session_row is not None:
            await session.delete(session_row)
    _clear_session_cookie(response)


@app.get("/api/v1/auth/me", response_model=UserResponse)
async def auth_me(current_user: UserTable = Depends(get_current_user)):
    return current_user


@app.get("/api/v1/auth/guest-status")
async def guest_status(
    request: Request,
    session: SessionDep,
):
    """Return the current actor type without creating sessions.

    Returns "anonymous" for unauthenticated requests with no cookies,
    never creates a guest session, and never exposes guest_session_id
    in the response body (it is HttpOnly cookie-only).
    """
    now = datetime.now(UTC).replace(tzinfo=None)

    # Check for authenticated user session
    session_id = request.cookies.get("session_id")
    if session_id:
        session_row = await session.get(SessionTable, session_id)
        if session_row is not None and session_row.expires_at > now:
            user = await session.get(UserTable, session_row.user_id)
            if user is not None:
                return {
                    "actor": "user",
                    "email_verified": user.email_verified,
                    "tailor_runs_remaining": None,
                }

    # Check for guest session (read-only, never creates)
    guest_cookie = request.cookies.get("guest_session_id")
    if guest_cookie:
        try:
            guest_id = UUID(guest_cookie)
        except ValueError:
            guest_id = None
        if guest_id is not None:
            guest_row = await session.get(GuestSessionTable, guest_id)
            if guest_row is not None and guest_row.expires_at > now:
                remaining = max(0, 1 - guest_row.tailor_runs_count)
                return {
                    "actor": "guest",
                    "email_verified": None,
                    "tailor_runs_remaining": remaining,
                }

    return {
        "actor": "anonymous",
        "email_verified": None,
        "tailor_runs_remaining": None,
    }


@app.get("/api/v1/dev/guest-metrics")
async def guest_metrics(session: SessionDep, current_user: UserTable = Depends(require_recruiter)):
    """Dev-only endpoint: guest-to-register conversion and guest attribution rates.

    Metric 1 (guest_to_register_rate): share of guest sessions that convert to a
    registered account. Denominator is guest sessions, not unique humans — a user
    who tries as guest in two browsers counts twice in the denominator.

    Metric 2 (guest_attribution_rate): share of registered users who were guests
    at registration time. A user who tries as guest in browser 1 but registers
    directly in browser 2 is was_guest=false (registered not-from-guest at
    registration time).
    """
    GUEST_TO_REGISTER_SQL = """
        WITH guest_sessions_started AS (
            SELECT COUNT(*) AS n FROM analytics_events
            WHERE event = 'guest_session_created'
        ),
        guest_converted_users AS (
            SELECT COUNT(DISTINCT u.id) AS n
            FROM users u
            JOIN analytics_events e ON e.user_id = u.id
              AND e.event = 'register_completed'
            WHERE u.was_guest = true
        )
        SELECT CASE WHEN gs.n = 0 THEN NULL
               ELSE gc.n::float / gs.n END AS guest_to_register_rate
        FROM guest_sessions_started gs, guest_converted_users gc
    """
    GUEST_ATTRIBUTION_SQL = """
        SELECT COUNT(DISTINCT u.id) FILTER (WHERE u.was_guest)::float
               / NULLIF(COUNT(DISTINCT u.id), 0) AS guest_attribution_rate
        FROM users u
        JOIN analytics_events e ON e.user_id = u.id
          AND e.event = 'register_completed'
    """
    result1 = await session.execute(text(GUEST_TO_REGISTER_SQL))
    rate1 = result1.scalar()
    result2 = await session.execute(text(GUEST_ATTRIBUTION_SQL))
    rate2 = result2.scalar()
    return {
        "guest_to_register_rate": rate1,
        "guest_attribution_rate": rate2,
    }


@app.post("/api/v1/auth/verify-email")
async def verify_email(
    request: EmailVerificationRequest,
    session: SessionDep,
):
    """Verify a user's email using a one-time verification token."""
    result = await session.execute(
        select(EmailVerificationToken).where(EmailVerificationToken.token == request.token)
    )
    token_row = result.scalar_one_or_none()
    if token_row is None:
        raise HTTPException(status_code=404, detail="Invalid verification token")
    if token_row.used_at is not None:
        raise HTTPException(status_code=400, detail="Verification token already used")
    now = datetime.now(UTC).replace(tzinfo=None)
    if token_row.expires_at <= now:
        raise HTTPException(status_code=400, detail="Verification token expired")

    user = await session.get(UserTable, token_row.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    user.email_verified = True
    await emit_analytics(session, "email_verified", user_id=user.id)
    token_row.used_at = now
    session.add(user)
    session.add(token_row)
    await session.flush()
    return {"email_verified": True, "message": "Email verified successfully"}


@app.post("/api/v1/auth/resend-verification", status_code=204)
async def resend_verification(
    request: ResendVerificationRequest,
    request_obj: Request,
    session: SessionDep,
):
    """Resend the email verification link for an existing unverified user."""
    _check_rate_limit(request_obj, "resend-verification")
    user = (
        await session.execute(select(UserTable).where(UserTable.email == request.email))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.email_verified:
        raise HTTPException(status_code=400, detail="Email already verified")
    token = EmailVerificationToken(
        user_id=user.id,
        token=secrets.token_urlsafe(32),
        expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=24),
    )
    session.add(token)
    await session.flush()
    print(
        f"[EMAIL] Resend verify email for {user.id}: "
        f"http://localhost:8000/api/v1/auth/verify-email?token={token.token}"
    )


# ── Atom CRUD ───────────────────────────────────────────────────


@app.post("/api/v1/atoms", response_model=AtomResponse, status_code=201)
async def create_atom(
    atom_in: AtomCreate,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    atom = AtomTable.from_schema(atom_in, user_id=current_user.id)
    session.add(atom)
    await session.flush()
    await session.refresh(atom)

    # Store embedding for new atom
    await store_atom_embedding(
        atom_id=str(atom.id),
        action=atom.action,
        detail=atom.detail,
        session=session,
        user_id=current_user.id,
    )
    return atom.to_schema()


@app.get("/api/v1/atoms/{atom_id}", response_model=AtomResponse)
async def get_atom(
    atom_id: UUID, session: SessionDep, current_user: UserTable = Depends(get_current_user)
):
    atom = await session.get(AtomTable, atom_id)
    if not atom or atom.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Atom not found")
    return atom.to_schema()


@app.get("/api/v1/atoms", response_model=list[AtomResponse])
async def list_atoms(
    session: SessionDep,
    current_user: UserTable = Depends(get_current_user),
    source: Source | None = None,
    context_kind: str | None = None,
):
    stmt = select(AtomTable).where(AtomTable.user_id == current_user.id)
    if source:
        stmt = stmt.where(AtomTable.source == source.value)
    if context_kind:
        stmt = stmt.where(AtomTable.context_kind == context_kind)
    result = await session.execute(stmt)
    atoms = result.scalars().all()
    return [a.to_schema() for a in atoms]


@app.patch("/api/v1/atoms/{atom_id}", response_model=AtomResponse)
async def update_atom(
    atom_id: UUID,
    atom_in: AtomUpdate,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    atom = await session.get(AtomTable, atom_id)
    if not atom or atom.user_id != current_user.id:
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
            user_id=current_user.id,
        )

    return atom.to_schema()


@app.delete("/api/v1/atoms/{atom_id}", status_code=204)
async def delete_atom(
    atom_id: UUID, session: SessionDep, current_user: UserTable = Depends(require_verified_user)
):
    atom = await session.get(AtomTable, atom_id)
    if not atom or atom.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Atom not found")
    await session.delete(atom)


# ── Verifier ────────────────────────────────────────────────────


@app.post("/api/v1/verify", response_model=VerifyResponse)
async def verify_bullet_endpoint(
    request: VerifyRequest,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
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
        user_id=current_user.id,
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
    current_user: UserTable = Depends(get_current_user),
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
            atom = AtomTable.from_schema(atom_in, user_id=current_user.id)
            session.add(atom)
            await session.flush()
            await session.refresh(atom)

            # Store embedding
            await store_atom_embedding(
                atom_id=str(atom.id),
                action=atom.action,
                detail=atom.detail,
                session=session,
                user_id=current_user.id,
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
    current_user: UserTable = Depends(require_verified_user),
):
    """
    Generate tailored resume bullets for a job description using RAG.

    Retrieves relevant atoms via pgvector similarity search,
    then uses LLM to generate bullets citing those atoms.
    """
    return await generate_bullets(request, session, user_id=current_user.id)


# ── Export ──────────────────────────────────────────────────────────


@app.post("/api/v1/export")
async def export_achievements_endpoint(
    request: ExportRequest,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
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
        user_id=current_user.id,
    )

    # Emit export_completed analytics event after successful export
    await emit_analytics(session, "export_completed", user_id=current_user.id)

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
async def create_profile(
    profile_in: UserProfileCreate,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """Create user profile (only one expected)."""
    # Check if profile already exists
    existing = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Profile already exists. Use PATCH to update.")

    profile = UserProfile(**profile_in.model_dump(), user_id=current_user.id)
    session.add(profile)
    await session.flush()
    await session.refresh(profile)
    return profile


@app.get("/api/v1/profile", response_model=UserProfileResponse | None)
async def get_profile(session: SessionDep, current_user: UserTable = Depends(get_current_user)):
    """Get user profile (single row)."""
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return None
    return profile


@app.patch("/api/v1/profile", response_model=UserProfileResponse)
async def update_profile(
    profile_in: UserProfileUpdate,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """Update user profile."""
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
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


@app.get("/api/v1/recruiters/directory", response_model=list[PublicProfileResponse])
async def recruiter_directory(
    session: SessionDep,
    current_user: UserTable = Depends(require_recruiter),
):
    """Directory of job seekers who have opted in to public visibility.

    Since the mock session has no ORM relationships, users and profiles are
    queried separately and joined/filtered in Python.
    """
    # All job seeker user ids
    users_result = await session.execute(select(UserTable))
    users = users_result.scalars().all()
    job_seeker_ids = {u.id for u in users if u.role == "job_seeker"}

    # All profiles
    profiles_result = await session.execute(select(UserProfile))
    profiles = profiles_result.scalars().all()

    # Keep only job seekers who opted in; PublicProfileResponse excludes email/phone
    public = [
        p
        for p in profiles
        if p.user_id in job_seeker_ids and getattr(p, "visibility_opt_in", False)
    ]
    return public


# Education CRUD
@app.post("/api/v1/profile/education", response_model=EducationResponse, status_code=201)
async def create_education(
    edu_in: EducationCreate,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """Add education entry to profile."""
    # Get the profile
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found. Create profile first.")

    education = Education(**edu_in.model_dump(), profile_id=profile.id, user_id=current_user.id)
    session.add(education)
    await session.flush()
    await session.refresh(education)

    # Also create an atom so education entries appear in the atoms list
    context = EducationContext(
        kind="education",
        institution=edu_in.institution,
        degree=edu_in.degree,
        field_of_study=edu_in.field_of_study or "N/A",
        start_date=edu_in.start_date or date.today(),
    )
    atom_in = AtomCreate(
        context=context,
        action=edu_in.description or f"Education at {edu_in.institution}",
        tools=[],
        metrics=[],
        detail=edu_in.description,
        source=Source.SELF_REPORTED,
    )
    atom = AtomTable.from_schema(atom_in, user_id=current_user.id)
    session.add(atom)
    await session.flush()
    await session.refresh(atom)

    # Store embedding for new atom
    await store_atom_embedding(
        atom_id=str(atom.id),
        action=atom.action,
        detail=atom.detail,
        session=session,
        user_id=current_user.id,
    )

    return education


@app.get("/api/v1/profile/education", response_model=list[EducationResponse])
async def list_education(session: SessionDep, current_user: UserTable = Depends(get_current_user)):
    """List all education entries for the profile."""
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return []

    result = await session.execute(
        select(Education)
        .where(Education.profile_id == profile.id)
        .where(Education.user_id == current_user.id)
    )
    return result.scalars().all()


@app.get("/api/v1/profile/education/{edu_id}", response_model=EducationResponse)
async def get_education(
    edu_id: UUID, session: SessionDep, current_user: UserTable = Depends(get_current_user)
):
    """Get a specific education entry."""
    education = await session.get(Education, edu_id)
    if not education or education.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Education entry not found")
    return education


@app.patch("/api/v1/profile/education/{edu_id}", response_model=EducationResponse)
async def update_education(
    edu_id: UUID,
    edu_in: EducationUpdate,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """Update an education entry."""
    education = await session.get(Education, edu_id)
    if not education or education.user_id != current_user.id:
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
async def delete_education(
    edu_id: UUID, session: SessionDep, current_user: UserTable = Depends(require_verified_user)
):
    """Delete an education entry."""
    education = await session.get(Education, edu_id)
    if not education or education.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Education entry not found")
    await session.delete(education)


# Certification CRUD
@app.post("/api/v1/profile/certifications", response_model=CertificationResponse, status_code=201)
async def create_certification(
    cert_in: CertificationCreate,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """Add certification to profile."""
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found. Create profile first.")

    certification = Certification(
        **cert_in.model_dump(), profile_id=profile.id, user_id=current_user.id
    )
    session.add(certification)
    await session.flush()
    await session.refresh(certification)
    return certification


@app.get("/api/v1/profile/certifications", response_model=list[CertificationResponse])
async def list_certifications(
    session: SessionDep, current_user: UserTable = Depends(get_current_user)
):
    """List all certifications for the profile."""
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return []

    result = await session.execute(
        select(Certification)
        .where(Certification.profile_id == profile.id)
        .where(Certification.user_id == current_user.id)
    )
    return result.scalars().all()


@app.get("/api/v1/profile/certifications/{cert_id}", response_model=CertificationResponse)
async def get_certification(
    cert_id: UUID, session: SessionDep, current_user: UserTable = Depends(get_current_user)
):
    """Get a specific certification."""
    certification = await session.get(Certification, cert_id)
    if not certification or certification.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Certification not found")
    return certification


@app.patch("/api/v1/profile/certifications/{cert_id}", response_model=CertificationResponse)
async def update_certification(
    cert_id: UUID,
    cert_in: CertificationUpdate,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """Update a certification."""
    certification = await session.get(Certification, cert_id)
    if not certification or certification.user_id != current_user.id:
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
async def delete_certification(
    cert_id: UUID, session: SessionDep, current_user: UserTable = Depends(require_verified_user)
):
    """Delete a certification."""
    certification = await session.get(Certification, cert_id)
    if not certification or certification.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Certification not found")
    await session.delete(certification)


# Profile Files CRUD
@app.post("/api/v1/profile/files", response_model=ProfileFileResponse, status_code=201)
async def create_profile_file(
    file: UploadFile,
    kind: Annotated[FileKind, Form()],
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """Upload a profile file (degree, certificate, resume, etc.)."""
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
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
        user_id=current_user.id,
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
async def list_profile_files(
    session: SessionDep, current_user: UserTable = Depends(get_current_user)
):
    """List all profile files."""
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return []

    result = await session.execute(
        select(ProfileFile)
        .where(ProfileFile.profile_id == profile.id)
        .where(ProfileFile.user_id == current_user.id)
    )
    return result.scalars().all()


@app.get("/api/v1/profile/files/{file_id}", response_model=ProfileFileResponse)
async def get_profile_file(
    file_id: UUID, session: SessionDep, current_user: UserTable = Depends(get_current_user)
):
    """Get a specific profile file."""
    profile_file = await session.get(ProfileFile, file_id)
    if not profile_file or profile_file.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")
    return profile_file


@app.delete("/api/v1/profile/files/{file_id}", status_code=204)
async def delete_profile_file(
    file_id: UUID, session: SessionDep, current_user: UserTable = Depends(require_verified_user)
):
    """Delete a profile file and its storage."""
    profile_file = await session.get(ProfileFile, file_id)
    if not profile_file or profile_file.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")

    # Delete from storage
    try:
        Path(profile_file.storage_path).unlink(missing_ok=True)
    except OSError:
        pass  # File already gone

    await session.delete(profile_file)


# Job Board CRUD
@app.post("/api/v1/jobs", response_model=JobCardResponse, status_code=201)
async def create_job_card(
    job_in: JobCardCreate,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """Create a job card (manual entry)."""
    job = JobCard(**job_in.model_dump(), user_id=current_user.id)
    session.add(job)
    await session.flush()
    await session.refresh(job)
    return job


@app.get("/api/v1/jobs", response_model=JobSearchResponse)
async def search_jobs(
    session: SessionDep,
    current_user: UserTable = Depends(get_current_user),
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
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    sort_by: Annotated[
        Literal["posted_date", "salary_max", "title", "company", "match"], Query()
    ] = "posted_date",
    sort_order: Annotated[Literal["asc", "desc"], Query()] = "desc",
    min_match: Annotated[int | None, Query(ge=0, le=100)] = None,
):
    """Search and filter job cards with pagination."""
    from models import JobMatch, UserProfile

    profile = None
    if sort_by == "match" or min_match is not None:
        result = await session.execute(
            select(UserProfile).where(UserProfile.user_id == current_user.id)
        )
        profile = result.scalar_one_or_none()
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found. Create profile first.")

    stmt = select(JobCard).where(JobCard.user_id == current_user.id)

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

    if sort_by == "match" or min_match is not None:
        if profile:
            stmt = stmt.join(JobMatch, JobMatch.job_id == JobCard.id, isouter=True).where(
                JobMatch.profile_id == profile.id
            )
            if min_match is not None:
                stmt = stmt.where(JobMatch.overall_score >= min_match)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(count_stmt)).scalar_one()

    if sort_by == "match" and profile:
        if sort_order == "desc":
            stmt = stmt.order_by(JobMatch.overall_score.desc())
        else:
            stmt = stmt.order_by(JobMatch.overall_score.asc())
    else:
        sort_column = getattr(JobCard, sort_by, JobCard.posted_date)
        if sort_order == "desc":
            stmt = stmt.order_by(sort_column.desc())
        else:
            stmt = stmt.order_by(sort_column.asc())

    effective_page_size = limit if limit is not None else page_size
    stmt = stmt.offset((page - 1) * effective_page_size).limit(effective_page_size)

    result = await session.execute(stmt)
    jobs = result.scalars().all()

    matches = {}
    if (sort_by == "match" or min_match is not None) and profile:
        job_ids = [job.id for job in jobs]
        if job_ids:
            match_result = await session.execute(
                select(JobMatch).where(
                    JobMatch.job_id.in_(job_ids),
                    JobMatch.profile_id == profile.id,
                    JobMatch.user_id == current_user.id,
                )
            )
            matches = {m.job_id: m.overall_score for m in match_result.scalars().all()}

    # Convert to response schema with match_score
    job_responses = []
    for job in jobs:
        job_dict = job.model_dump()
        job_dict["match_score"] = matches.get(job.id)
        job_responses.append(JobCardResponse(**job_dict))

    total_pages = (total + page_size - 1) // page_size

    return JobSearchResponse(
        jobs=job_responses,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


# Manual Ingestion Trigger
@app.post("/api/v1/jobs/sync", response_model=IngestionRunResponse)
async def sync_jobs(
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
    queries: list[str] | None = None,
    sources: list[JobSource] | None = None,
    limit_per_source: int = 50,
):
    """Manually trigger job ingestion from external APIs."""
    from database import async_session_maker

    run = await run_manual_ingestion(
        async_session_maker,
        queries=queries,
        sources=sources,
        limit_per_source=limit_per_source,
        user_id=current_user.id,
    )
    return run


# Job Stats
@app.get("/api/v1/jobs/stats", response_model=JobStatsResponse)
async def get_job_stats(
    session: SessionDep,
    current_user: UserTable = Depends(get_current_user),
):
    """Get job board statistics."""
    from database import async_session_maker

    stats = await get_ingestion_stats(async_session_maker, user_id=current_user.id)
    return stats


# User Job Actions - List
@app.get("/api/v1/jobs/actions", response_model=list[UserJobActionResponse])
async def list_job_actions(
    session: SessionDep,
    current_user: UserTable = Depends(get_current_user),
    action: UserJobActionEnum | None = None,
):
    """List user job actions (saved, applied, dismissed)."""
    from models import UserProfile

    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return []

    stmt = select(UserJobActionTable).where(
        UserJobActionTable.profile_id == profile.id,
        UserJobActionTable.user_id == current_user.id,
    )
    if action:
        stmt = stmt.where(UserJobActionTable.action == action.value)
    stmt = stmt.order_by(UserJobActionTable.created_at.desc())
    result = await session.execute(stmt)
    return result.scalars().all()


@app.get("/api/v1/jobs/{job_id}", response_model=JobCardResponse)
async def get_job_card(
    job_id: UUID, session: SessionDep, current_user: UserTable = Depends(get_current_user)
):
    """Get a specific job card."""
    job = await session.get(JobCard, job_id)
    if not job or job.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.patch("/api/v1/jobs/{job_id}", response_model=JobCardResponse)
async def update_job_card(
    job_id: UUID,
    job_in: JobCardUpdate,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """Update a job card."""
    job = await session.get(JobCard, job_id)
    if not job or job.user_id != current_user.id:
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
async def delete_job_card(
    job_id: UUID, session: SessionDep, current_user: UserTable = Depends(require_verified_user)
):
    """Delete a job card."""
    job = await session.get(JobCard, job_id)
    if not job or job.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Job not found")
    await session.delete(job)


# Job Match
@app.get("/api/v1/jobs/{job_id}/match", response_model=MatchResponse)
async def match_job(
    job_id: UUID, session: SessionDep, current_user: UserTable = Depends(get_current_user)
):
    """Get match score for a job against the user profile."""
    job = await session.get(JobCard, job_id)
    if not job or job.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Job not found")

    # Get the profile
    from models import UserProfile

    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found. Create profile first.")

    # Check if match already exists
    result = await session.execute(
        select(JobMatch).where(
            JobMatch.job_id == job_id,
            JobMatch.profile_id == profile.id,
            JobMatch.user_id == current_user.id,
        )
    )
    existing_match = result.scalar_one_or_none()

    if existing_match:
        return MatchResponse(
            job_id=job_id,
            overall_score=existing_match.overall_score,
            breakdown=MatchBreakdown(
                keyword_score=existing_match.keyword_score,
                semantic_score=existing_match.semantic_score,
                hard_filter_score=existing_match.hard_filter_score,
                gaps=existing_match.gaps_json.get("missing_skills", []),
            ),
            matched_at=existing_match.matched_at,
        )

    # Compute match (simplified - in production use proper matching algorithm)

    # Keyword match: profile skills vs job requirements/skills
    profile_skills = set(
        [*profile.target_industries, profile.target_role] if profile.target_role else []
    )
    job_skills = set(job.skills + job.tags + job.requirements)

    # Hard filters
    hard_filter_score = 100.0
    hard_filter_failures = []

    if profile.target_locations and job.location:
        location_match = any(
            loc.lower() in job.location.lower() for loc in profile.target_locations
        )
        if not location_match and not job.is_remote:
            hard_filter_score = 0.0
            hard_filter_failures.append("location")

    if profile.salary_min and job.salary_max and job.salary_max < profile.salary_min:
        hard_filter_score = 0.0
        hard_filter_failures.append("salary")

    if profile.target_role and job.title:
        role_match = profile.target_role.lower() in job.title.lower()
        if not role_match:
            hard_filter_failures.append("role")

    # Keyword score
    if job_skills:
        overlap = len(profile_skills & job_skills)
        keyword_score = min(100.0, (overlap / max(len(job_skills), 1)) * 100)
    else:
        keyword_score = 0.0

    # Semantic score (using embeddings)
    semantic_score = 50.0  # Placeholder - would compute via pgvector similarity

    # Overall score (weights: keyword 40%, semantic 40%, hard filters 20%)
    if hard_filter_score == 0:
        overall_score = 0.0
    else:
        overall_score = keyword_score * 0.4 + semantic_score * 0.4 + hard_filter_score * 0.2

    # Gaps
    missing_skills = list(job_skills - profile_skills)[:10]
    gaps = {"missing_skills": missing_skills, "hard_filter_failures": hard_filter_failures}

    # Save match
    match = JobMatch(
        job_id=job_id,
        profile_id=profile.id,
        user_id=current_user.id,
        overall_score=overall_score,
        keyword_score=keyword_score,
        semantic_score=semantic_score,
        hard_filter_score=hard_filter_score,
        gaps_json=gaps,
    )
    session.add(match)
    await session.flush()
    await session.refresh(match)

    return MatchResponse(
        job_id=job_id,
        overall_score=overall_score,
        breakdown=MatchBreakdown(
            keyword_score=keyword_score,
            semantic_score=semantic_score,
            hard_filter_score=hard_filter_score,
            gaps=missing_skills,
        ),
        matched_at=match.matched_at,
    )


# User Job Actions
@app.post("/api/v1/jobs/{job_id}/action", response_model=UserJobActionResponse)
async def job_action(
    job_id: UUID,
    action: UserJobActionEnum,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """Save, apply, dismiss, or unsave a job."""
    job = await session.get(JobCard, job_id)
    if not job or job.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Job not found")

    # Get the profile
    from models import UserProfile

    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found. Create profile first.")

    # Create action record
    user_action = UserJobActionTable(
        profile_id=profile.id,
        job_id=job_id,
        user_id=current_user.id,
        action=action.value,
        metadata_json=None,
    )
    session.add(user_action)
    await session.flush()
    await session.refresh(user_action)
    return user_action


# Verification Result
@app.post("/api/v1/verify/jd", response_model=VerifyAndGenerateResponse, status_code=201)
async def verify_jd(
    request: VerifyAndGenerateRequest,
    session: SessionDep,
    current_user: UserTable = Depends(require_verified_user),
):
    """
    Verify a job description against stored atoms and optionally generate documents.
    """
    # Get JD text
    jd_text = request.jd_text
    job_card_id = request.job_card_id

    if not jd_text and job_card_id:
        job = await session.get(JobCard, job_card_id)
        if not job or job.user_id != current_user.id:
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
    generate_response = await generate_bullets(bullet_request, session, current_user.id)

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
        verify_resp = await verify_bullet_endpoint(verify_req, session, current_user.id)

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
        user_id=current_user.id,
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
        import tempfile
        from pathlib import Path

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

            # Render to PDF using the LLM-generated markdown
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                resume_pdf = Path(tmp.name)
            await render_pdf_with_weasyprint(resume_md, resume_pdf)
            resume_pdf_str = str(resume_pdf)

            resume_doc = GeneratedDocument(
                job_card_id=UUID(job_card_id) if job_card_id else None,
                user_id=current_user.id,
                verification_result_id=verification.id,
                kind=DocumentKind.RESUME.value,
                title=f"Resume - {jd_text[:50]}...",
                markdown_content=resume_md,
                pdf_path=resume_pdf_str,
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

            # Render to PDF using the LLM-generated markdown
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                cover_pdf = Path(tmp.name)
            await render_pdf_with_weasyprint(cover_md, cover_pdf)
            cover_pdf_str = str(cover_pdf)

            cover_doc = GeneratedDocument(
                job_card_id=UUID(job_card_id) if job_card_id else None,
                user_id=current_user.id,
                verification_result_id=verification.id,
                kind=DocumentKind.COVER_LETTER.value,
                title=f"Cover Letter - {jd_text[:50]}...",
                markdown_content=cover_md,
                pdf_path=cover_pdf_str,
                atom_ids_used=atom_ids_used,
                generation_params={"template": request.template},
            )
            session.add(cover_doc)

        await session.flush()

    # Get generated documents
    from sqlmodel import select

    doc_result = await session.execute(
        select(GeneratedDocument).where(GeneratedDocument.verification_result_id == verification.id)
    )
    documents = doc_result.scalars().all()

    # Convert to response schema
    doc_responses = [
        GeneratedDocumentResponse(
            id=doc.id,
            job_card_id=str(doc.job_card_id) if doc.job_card_id else None,
            verification_result_id=str(doc.verification_result_id)
            if doc.verification_result_id
            else None,
            kind=doc.kind,
            title=doc.title,
            markdown_content=doc.markdown_content,
            pdf_path=doc.pdf_path,
            docx_path=doc.docx_path,
            atom_ids_used=doc.atom_ids_used,
            generation_params=doc.generation_params,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
        )
        for doc in documents
    ]

    return VerifyAndGenerateResponse(
        verification=verification,
        documents=doc_responses,
    )


async def _build_resume_markdown(
    session: SessionDep,
    jd_text: str,
    atom_ids: list[str],
    template: str,
    sections: list[str],
) -> str:
    """Build tailored resume markdown using LLM."""
    from uuid import UUID

    from models import AtomTable, UserProfile

    # Fetch atoms
    atoms = []
    if atom_ids:
        stmt = select(AtomTable).where(AtomTable.id.in_([UUID(a) for a in atom_ids]))
        result = await session.execute(stmt)
        atoms = result.scalars().all()

    # Fetch user profile for personal details
    profile_result = await session.execute(select(UserProfile).limit(1))
    profile = profile_result.scalar_one_or_none()

    # Prepare atom data for LLM
    atom_data = []
    for atom in atoms:
        atom_data.append(
            {
                "id": str(atom.id),
                "context": atom.context_json,
                "action": atom.action,
                "tools": atom.tools,
                "metrics": atom.metrics,
                "detail": atom.detail,
            }
        )

    # Prepare profile data
    profile_data = {}
    if profile:
        profile_data = {
            "full_name": profile.full_name,
            "headline": profile.headline,
            "email": profile.email,
            "phone": profile.phone,
            "location": profile.location,
            "linkedin_url": profile.linkedin_url,
            "github_url": profile.github_url,
            "portfolio_url": profile.portfolio_url,
            "target_role": profile.target_role,
            "target_industries": profile.target_industries,
            "salary_min": profile.salary_min,
            "salary_max": profile.salary_max,
            "summary": profile.summary,
        }

    # Generate resume with LLM
    client = get_llm_client()
    atoms_json = json.dumps(atom_data, indent=2)
    profile_json = json.dumps(profile_data, indent=2)

    user_prompt = f"""
Job Description:
{jd_text}

User Profile:
{profile_json}

Available Career Atoms (use ONLY these, cite by ID):
{atoms_json}

Generate a tailored resume in markdown format.
Template: {template}
Sections to include: {", ".join(sections)}
"""

    try:
        response = await client.chat(
            messages=[
                {
                    "role": "system",
                    "content": RESUME_PROMPT.format(template=template, sections=sections),
                },
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
        )
        content = response.content or ""
        # Ensure frontmatter is present
        if not content.startswith("---"):
            # Fallback to template-based generation if LLM fails
            return _fallback_resume_markdown(atoms, template, sections, profile_data)
        return content
    except Exception:
        # Fallback to template-based generation if LLM fails
        return _fallback_resume_markdown(atoms, template, sections, profile_data)


def _fallback_resume_markdown(
    atoms: list,
    template: str,
    sections: list[str],
    profile_data: dict,
) -> str:
    """Fallback resume generation using templates."""

    name = profile_data.get("full_name", "Your Name")
    email = profile_data.get("email", "your.email@example.com")
    phone = profile_data.get("phone", "")
    location = profile_data.get("location", "")
    linkedin = profile_data.get("linkedin_url", "")
    github = profile_data.get("github_url", "")
    target_role = profile_data.get("target_role", "Target Role")
    headline = profile_data.get("headline", "")

    md = f"""---
title: "Professional Resume"
template: {template}
sections: {sections}
---

# {name}
{headline}
{email} | {phone} | {location} | {linkedin} | {github}

## Summary
{profile_data.get("summary", f"Experienced {target_role} with a track record of delivering high-impact solutions.")}

## Experience
"""
    for atom in atoms:
        ctx = atom.context_json
        if ctx.get("kind") == "experience":
            md += f"\n### {ctx.get('role_title', 'Role')} at {ctx.get('employer', 'Company')}\n"
            if ctx.get("location"):
                md += f"{ctx.get('location')}\n"
            if ctx.get("start_date"):
                start = ctx.get("start_date", "")[:10]
                end = ctx.get("end_date", "Present")[:10] if ctx.get("end_date") else "Present"
                md += f"{start} - {end}\n"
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

    if "certifications" in sections:
        md += "\n## Certifications\n"
        for atom in atoms:
            ctx = atom.context_json
            if ctx.get("kind") == "certification":
                md += f"\n- {ctx.get('name', 'Certification')}\n"
                if ctx.get("issuer"):
                    md += f"  Issuer: {ctx.get('issuer')}\n"

    if "projects" in sections:
        md += "\n## Projects\n"
        for atom in atoms:
            ctx = atom.context_json
            if ctx.get("kind") == "project":
                md += f"\n### {ctx.get('project_name', 'Project')}\n"
                md += f"- {atom.action}\n"
                if ctx.get("technologies"):
                    md += f"  Technologies: {ctx.get('technologies')}\n"

    return md


async def _build_cover_letter_markdown(
    session: SessionDep,
    jd_text: str,
    atom_ids: list[str],
    template: str,
) -> str:
    """Build tailored cover letter markdown using LLM."""
    from uuid import UUID

    from models import AtomTable, UserProfile

    # Fetch atoms
    atoms = []
    if atom_ids:
        stmt = select(AtomTable).where(AtomTable.id.in_([UUID(a) for a in atom_ids]))
        result = await session.execute(stmt)
        atoms = result.scalars().all()

    # Fetch user profile for personal details
    profile_result = await session.execute(select(UserProfile).limit(1))
    profile = profile_result.scalar_one_or_none()

    # Prepare atom data for LLM
    atom_data = []
    for atom in atoms:
        atom_data.append(
            {
                "id": str(atom.id),
                "context": atom.context_json,
                "action": atom.action,
                "tools": atom.tools,
                "metrics": atom.metrics,
                "detail": atom.detail,
            }
        )

    # Prepare profile data
    profile_data = {}
    if profile:
        profile_data = {
            "full_name": profile.full_name,
            "headline": profile.headline,
            "email": profile.email,
            "phone": profile.phone,
            "location": profile.location,
            "linkedin_url": profile.linkedin_url,
            "github_url": profile.github_url,
            "portfolio_url": profile.portfolio_url,
            "target_role": profile.target_role,
            "target_industries": profile.target_industries,
            "salary_min": profile.salary_min,
            "salary_max": profile.salary_max,
            "summary": profile.summary,
        }

    # Extract company name from JD (simple heuristic)
    company_name = "the company"
    for line in jd_text.split("\n")[:10]:
        if any(kw in line.lower() for kw in ["company", "organization", "firm", "startup", "at "]):
            # Try to extract company name
            import re

            match = re.search(
                r"(?:at|company|organization|firm)\s+([A-Z][a-zA-Z0-9\s&.]+)", line, re.IGNORECASE
            )
            if match:
                company_name = match.group(1).strip()
                break

    # Generate cover letter with LLM
    client = get_llm_client()
    atoms_json = json.dumps(atom_data, indent=2)
    profile_json = json.dumps(profile_data, indent=2)

    user_prompt = f"""
Job Description:
{jd_text}

User Profile:
{profile_json}

Available Career Atoms (use ONLY these, cite by ID):
{atoms_json}

Target Company: {company_name}
Generate a tailored cover letter in markdown format.
Template: {template}
"""

    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": COVER_LETTER_PROMPT.format(template=template)},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.4,
        )
        content = response.content or ""
        # Ensure frontmatter is present
        if not content.startswith("---"):
            return _fallback_cover_letter_markdown(
                atoms, template, profile_data, company_name, jd_text
            )
        return content
    except Exception:
        return _fallback_cover_letter_markdown(atoms, template, profile_data, company_name, jd_text)


def _fallback_cover_letter_markdown(
    atoms: list,
    template: str,
    profile_data: dict,
    company_name: str,
    jd_text: str,
) -> str:
    """Fallback cover letter generation using templates."""
    from datetime import date

    name = profile_data.get("full_name", "Your Name")
    email = profile_data.get("email", "your.email@example.com")
    phone = profile_data.get("phone", "")
    target_role = profile_data.get("target_role", "the position")
    headline = profile_data.get("headline", "")

    # Get top 3 relevant achievements
    exp_atoms = [a for a in atoms if a.context_json.get("kind") == "experience"][:3]

    md = f"""---
title: "Cover Letter"
template: {template}
---

# Cover Letter

{date.today().strftime("%B %d, %Y")}

Dear Hiring Manager at {company_name},

I am writing to express my strong interest in the {target_role} position at {company_name}. {headline or f"With experience in {', '.join(profile_data.get('target_industries', ['software development']))} and a track record of delivering scalable solutions, I am excited about the opportunity to contribute to your team."}
"""

    if exp_atoms:
        md += "\nIn my recent roles, I have:\n"
        for atom in exp_atoms:
            ctx = atom.context_json
            employer = ctx.get("employer", "a leading technology company")
            md += f"\n- {atom.action} at {employer}\n"
            for metric in atom.metrics:
                md += f"  - Achieved {metric.get('value')} {metric.get('unit')} ({metric.get('description')})\n"

    md += f"""

I am particularly drawn to {company_name} because of your commitment to innovation and technical excellence. My background in {", ".join(profile_data.get("target_industries", ["software development"]))} aligns well with your needs, and I am eager to bring my expertise in {", ".join([t for a in atoms for t in a.tools][:5])} to your team.

I would welcome the opportunity to discuss how my experience aligns with your needs and learn more about how I can contribute to {company_name}'s continued success.

Sincerely,
{name}
{email} | {phone}
"""
    return md


# Generated Document CRUD
@app.get("/api/v1/documents", response_model=list[GeneratedDocumentResponse])
async def list_documents(
    session: SessionDep,
    current_user: UserTable = Depends(get_current_user),
    job_card_id: Annotated[UUID | None, Query()] = None,
    kind: Annotated[DocumentKind | None, Query()] = None,
):
    """List generated documents with optional filters."""
    stmt = select(GeneratedDocument).where(GeneratedDocument.user_id == current_user.id)

    if job_card_id:
        stmt = stmt.where(GeneratedDocument.job_card_id == job_card_id)
    if kind:
        stmt = stmt.where(GeneratedDocument.kind == kind.value)

    stmt = stmt.order_by(GeneratedDocument.created_at.desc())
    result = await session.execute(stmt)
    return result.scalars().all()


@app.get("/api/v1/documents/{doc_id}", response_model=GeneratedDocumentResponse)
async def get_document(
    doc_id: UUID, session: SessionDep, current_user: UserTable = Depends(get_current_user)
):
    """Get a specific generated document."""
    doc = await session.get(GeneratedDocument, doc_id)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@app.patch("/api/v1/documents/{doc_id}", response_model=GeneratedDocumentResponse)
async def update_document(
    doc_id: UUID,
    doc_in: GeneratedDocumentUpdate,
    session: SessionDep,
    current_user: UserTable = Depends(get_current_user),
):
    """Update a generated document."""
    doc = await session.get(GeneratedDocument, doc_id)
    if not doc or doc.user_id != current_user.id:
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
async def delete_document(
    doc_id: UUID, session: SessionDep, current_user: UserTable = Depends(get_current_user)
):
    """Delete a generated document."""
    doc = await session.get(GeneratedDocument, doc_id)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")
    await session.delete(doc)


async def emit_analytics(
    session: SessionDep,
    event: str,
    user_id: UUID | None = None,
    guest_session_id: UUID | None = None,
    metadata_json: dict | None = None,
) -> None:
    """Record an analytics event for the current actor (user or guest)."""
    session.add(
        AnalyticsEventTable(
            event=event,
            user_id=user_id,
            guest_session_id=guest_session_id,
            metadata_json=metadata_json or {},
        )
    )
    await session.flush()


# ── Analytics events ───────────────────────────────────────────────

ALLOWED_EVENTS = {
    "export_clicked",
    "register_started",
}


class EventCreate(BaseModel):
    """Request to record an analytics event."""

    event: str
    metadata_json: dict | None = None


@app.post("/api/v1/events", status_code=200)
async def track_event(
    event_in: EventCreate,
    session: SessionDep,
    actor: UserTable | GuestSessionTable | None = Depends(get_actor_existing),
):
    """Record an analytics event for the current actor (user or guest)."""
    if event_in.event not in ALLOWED_EVENTS:
        raise HTTPException(
            status_code=422,
            detail=f"Event '{event_in.event}' not in allowlist: {sorted(ALLOWED_EVENTS)}",
        )
    user_id = actor.id if isinstance(actor, UserTable) else None
    guest_session_id = actor.id if isinstance(actor, GuestSessionTable) else None
    session.add(
        AnalyticsEventTable(
            event=event_in.event,
            user_id=user_id,
            guest_session_id=guest_session_id,
            metadata_json=event_in.metadata_json or {},
        )
    )
    await session.flush()
    return {"status": "ok"}


# ── Tailor stub ──────────────────────────────────────────────────────

TAILORED_MARKDOWN = """---
title: Tailored Resume
template: modern
---

# Tailored Resume

## Summary

Add your experience to see your tailored resume.

Save your career atoms (experience, education, certifications), then come back here to generate a tailored resume for any job description.
"""


def _build_tailor_markdown(job_description: str, gen_response: GenerateResponse) -> str:
    """Build tailored resume markdown from generated bullets."""
    lines = [
        "---",
        "title: Tailored Resume",
        "template: modern",
        "---",
        "",
        "# Tailored Resume",
        "",
        "## Summary",
        gen_response.job_description_summary
        or "Tailored resume generated from your career achievements.",
        "",
        "## Tailored Bullets",
    ]
    for b in gen_response.bullets:
        lines.append(f"- {b.bullet}")
    return "\n".join(lines)


@app.post("/api/v1/tailor")
async def tailor(
    request: Request,
    response: Response,
    session: SessionDep,
    _: None = Depends(require_tailor_rate_limit),
    actor: tuple[UUID | None, UUID | None] = Depends(get_actor_or_create),
):
    """Generate a tailored resume for the job description.

    Authenticated users get real LLM-generated bullets built from their career
    atoms. Guests receive an empty-state resume (no career atoms yet) and can
    retry without consuming a cap. IP rate limit still applies.
    """
    user_id, guest_session_id = actor

    # Read job description from request body
    try:
        body = await request.json()
    except Exception:
        body = {}
    job_description = str(body.get("job_description", "") or "")

    # Emit tailor_run_started
    session.add(
        AnalyticsEventTable(
            event="tailor_run_started",
            user_id=user_id,
            guest_session_id=guest_session_id,
            metadata_json={},
        )
    )

    # Build tailored output: real LLM generation for authenticated users,
    # starter resume for guests (no career atoms yet).
    tailored_output = TAILORED_MARKDOWN
    atom_ids_used: list[str] = []
    if user_id is not None:
        try:
            gen_response = await generate_bullets(
                BulletRequest(
                    job_description=job_description,
                    max_bullets=5,
                    top_k_atoms=10,
                ),
                session,
                user_id=str(user_id),
            )
            if gen_response.bullets:
                tailored_output = _build_tailor_markdown(job_description, gen_response)
                atom_ids_used = [aid for b in gen_response.bullets for aid in b.atom_ids]
        except Exception:
            # Fall back to the starter resume if generation fails.
            pass

    # Insert generated document with guest_session_id set
    doc = GeneratedDocument(
        user_id=user_id,
        guest_session_id=guest_session_id,
        kind=DocumentKind.RESUME.value,
        title="Tailored Resume",
        markdown_content=tailored_output,
        atom_ids_used=atom_ids_used,
        generation_params={"job_description": job_description},
    )
    session.add(doc)
    await session.flush()
    await session.refresh(doc)

    # Emit tailor_run_completed
    session.add(
        AnalyticsEventTable(
            event="tailor_run_completed",
            user_id=user_id,
            guest_session_id=guest_session_id,
            metadata_json={"document_id": str(doc.id)},
        )
    )
    await session.flush()

    return {
        "tailored_output": tailored_output,
        "document_id": str(doc.id),
        "actor": "user" if user_id is not None else "guest",
    }
