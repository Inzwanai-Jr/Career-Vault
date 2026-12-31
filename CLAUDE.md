# Career Vault - Project Instructions

## Checklist: When Adding New Models

- [ ] Add model class to `backend/models.py` (define child models before parent models)
- [ ] Create Alembic migration: `alembic revision --autogenerate -m "add <model> table"`
- [ ] Add Pydantic schemas to `backend/schemas.py` (Create/Update/Response)
- [ ] Add API endpoints to `backend/main.py`
- [ ] **Update `backend/conftest.py` MockAsyncSession** — add model to dict stores and generic fallback methods
- [ ] Run tests: `pytest -v`
- [ ] Run lint: `ruff check . && ruff format --check .`

## SQLModel Relationship Pattern

See `CODING_STANDARDS.md` for the unidirectional relationship pattern (avoid bidirectional forward refs).

## Role-Based Access Control

Backend dependencies enforce authorization via a dependency chain:

- `get_current_user` — resolves the logged-in user from the `session_id` cookie
- `require_verified_user` — depends on `get_current_user`; raises HTTP 403 if `email_verified` is false
- `require_recruiter` — depends on `require_verified_user`; raises HTTP 403 if `role != "recruiter"`

Usage: `Depends(require_recruiter)` → `Depends(require_verified_user)` → `Depends(get_current_user)`

Always raise `HTTPException(status_code=403)` for authorization failures; never 404 (avoids leaking endpoint existence).

## Public Profile Visibility

Job seekers control whether their profile appears to recruiters via `visibility_opt_in` (default `False`):

- `UserProfile.visibility_opt_in: bool` — persisted via `PATCH /api/v1/profile`
- `PublicProfileResponse` — schema excluding `email` and `phone`, used by `GET /api/v1/recruiters/directory`
- `UserProfileResponse` — full profile including `email`/`phone`, owner-only
- Directory endpoint returns only `role == "job_seeker"` AND `visibility_opt_in == True`

## Quick Commands

```bash
# Run tests
cd backend && pytest -v

# Run lint
ruff check . && ruff format --check .

# Format code
ruff format .

# Run pre-commit manually
pre-commit run --all-files
```

## Running the App (Docker Compose)

```bash
# From the worktree root
docker compose up --build -d

# Services:
#   db        → postgres/pgvector on port 5432
#   backend   → FastAPI on port 8000  (docs at /docs)
#   frontend  → Next.js on port 3000  (redirects to /login if unauthenticated)
```
