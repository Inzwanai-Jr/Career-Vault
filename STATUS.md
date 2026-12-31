# Career Vault — Implementation Status

**Date:** 2026-12-29
**Worktree:** `.claude/worktrees/career-vault-frontend-fix`

## Completed

### Backend (FastAPI + SQLModel + PostgreSQL/pgvector)

**Phase 4 — Visibility Opt-In** (`backend/`)
- `visibility_opt_in` field on `UserProfile` model (default `False`, non-nullable)
- Alembic migration: `a1b2c3d4e5f6_add_visibility_opt_in_to_user_profile.py`
- `PATCH /api/v1/profile` persists `visibility_opt_in`
- `GET /api/v1/profile` returns `visibility_opt_in`

**Phase 5 — Recruiter Directory** (`backend/`)
- `PublicProfileResponse` schema — public fields only, excludes `email`/`phone`
- `require_recruiter` dependency — verified user + `role == "recruiter"`, else HTTP 403
- `GET /api/v1/recruiters/directory` — job seekers with `visibility_opt_in == True`
- `test_recruiter.py` — 7 TDD tests (defaults, persistence, access control, filtering, field exclusion)

**Verification:** 24/24 tests pass (`pytest -v`); `ruff check` + `ruff format --check` clean.

### Frontend (Next.js 16 + Turbopack + React 19)

**Phase 4 — Visibility Toggle + Onboarding Wizard** (`frontend/app/`)
- `profile/page.tsx`: visibility toggle checkbox in Basics tab; 3-step onboarding wizard (Basics → Details → Review), role-aware (recruiter skips Details)
- Removed `handleProfileCreate`, replaced with `handleWizardSubmit`

**Phase 5 — Recruiter Dashboard** (`frontend/app/`)
- `recruiters/page.tsx` (new): dashboard at `/recruiters`, public fields only, auth + role gating, loading/empty/error states
- `lib/api.ts`: `PublicProfileResponse` interface + `recruiterApi.directory()`
- `lib/hooks.ts`: `useRecruiters()` hook
- `components/Nav.tsx`: recruiter-only "Recruiters" nav item
- `middleware.ts`: unchanged (role enforced at page level; middleware only has session cookie)

**Verification:** `tsc --noEmit` PASSED; `next build` PASSED (16/16 static pages); eslint clean on changed files.

## Running the App

All three services are running via Docker Compose:

| Service | URL | Status |
|---------|-----|--------|
| db (pgvector) | port 5432 | Healthy |
| backend (FastAPI) | http://localhost:8000 | Up (docs at /docs) |
| frontend (Next.js) | http://localhost:3000 | Up (redirects to /login if unauthenticated) |

Start with: `docker compose up --build -d` (from worktree root)

## Auth Flow

Server-side sessions with `session_id` cookie (HttpOnly, Secure, SameSite=Lax) — no JWT/localStorage:

1. `POST /api/v1/auth/register` — email, password, role → sets session cookie
2. `POST /api/v1/auth/verify-email` — mock token (logged to console) → sets `email_verified = true`
3. `GET /api/v1/auth/me` — resolves current user from session (401 without cookie)
4. Dependencies: `get_current_user` → `require_verified_user` → `require_recruiter`

## Test Accounts

No seed data. Register fresh accounts via the frontend at http://localhost:3000 or via `POST /api/v1/auth/register`.

Recruiter test flow:
1. Register as `recruiter`, verify email
2. Register a job seeker, verify email, opt in to visibility
3. Sign in as recruiter → visit `/recruiters` → see opted-in job seeker profiles (public fields only)

## Next Steps / Open Questions

- Changes are **uncommitted** in the worktree — commit before the worktree is cleaned up
- Frontend changes were built into containers via `docker compose up --build` but are not yet committed to git
- Consider: email verification flow (mock only, token in console), password reset, OAuth providers

## Documentation

- `CLAUDE.md` — project instructions, updated with role-based access and visibility sections
- `CODING_STANDARDS.md` — updated with role-based dependency and public/private schema patterns
- `docs/adr/004-recruiter-directory-visibility-opt-in.md` — new ADR for this work
- `docs/adr/001-llm-adapter-layer.md` — LLM adapter layer (unchanged)
- `docs/adr/002-terminology-atoms-to-achievements.md` — terminology (unchanged)
- `docs/adr/003-theming-design-system.md` — CSS design system (unchanged)
