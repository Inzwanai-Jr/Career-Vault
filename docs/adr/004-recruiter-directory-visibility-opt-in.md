# ADR 004: Role-Based Access Control & Recruiter Directory with Public Profile Visibility

**Date:** 2026-12-29
**Status:** Accepted

## Context

The Career Vault app needed:

1. **Recruiters to browse job seeker profiles** — no directory endpoint existed
2. **Job seekers to control profile visibility** — all profiles were effectively private/owner-only
3. **Role-based access** — job seekers must not access recruiter-only endpoints

Previously, `UserTable` already had a `role` field (`job_seeker` / `recruiter` via `UserRole` StrEnum), but no authorization dependencies or recruiter-facing endpoints used it.

## Decision

Implement three related features together:

### 1. Role-Based Access Control

Dependency chain in `backend/main.py`:

```
get_current_user          → resolves user from session_id cookie
  └─ require_verified_user → 403 if email_verified is false
    └─ require_recruiter   → 403 if role != "recruiter"
```

Recruiter-only endpoints use `Depends(require_recruiter)`.

### 2. Visibility Opt-In

- `UserProfile.visibility_opt_in: bool = Field(default=False, nullable=False)`
- Toggle rendered on the profile editor Basics tab; persisted via `PATCH /api/v1/profile`
- Defaults to `False` — profiles are private by default (privacy by default)

### 3. Recruiter Directory

- `GET /api/v1/recruiters/directory` → `list[PublicProfileResponse]`
- `PublicProfileResponse` excludes `email` and `phone`
- Query filters to `role == "job_seeker"` AND `visibility_opt_in == True`
- Since the mock session has no ORM relationships, users and profiles are queried separately and joined/filtered in Python

## Consequences

### Positive

- **Privacy by default** — profiles not visible to recruiters unless the user opts in
- **No private data leakage** — `PublicProfileResponse` never includes `email` or `phone`
- **Explicit authorization** — dependency chain makes access rules clear and testable
- **Frontend role-based routing** — recruiter dashboard and nav item render only for recruiters
- **TDD coverage** — 7 tests in `test_recruiter.py` cover defaults, persistence, access control, filtering, and field exclusion

### Negative

- **Two profile schemas** — `PublicProfileResponse` (public) vs `UserProfileResponse` (owner-only) adds minor schema duplication
- **Middleware limitation** — role-based enforcement happens in the page component, not middleware (middleware only has the session cookie, not the user role; checking role would require a backend call on every request)

## Alternatives Considered

| Option | Verdict |
|--------|---------|
| Single profile schema for all audiences | Risk of exposing email/phone to recruiters |
| JWT-based role claims | Inconsistent with existing session-cookie auth |
| Middleware role enforcement | Would require backend call on every request; session cookie only |
| Opt-out visibility | Less private; defaults to exposing data |

## Implementation Notes

- Backend: `backend/main.py` (`require_recruiter` at line 183, directory endpoint at line 777); `backend/schemas.py` (`PublicProfileResponse` at line 352); `backend/models.py` (`visibility_opt_in` at line 261)
- Alembic: `alembic/versions/a1b2c3d4e5f6_add_visibility_opt_in_to_user_profile.py`
- Tests: `backend/test_recruiter.py` (7 tests, part of 24/24 passing)
- Frontend: `app/lib/api.ts` (`recruiterApi.directory()`), `app/lib/hooks.ts` (`useRecruiters`), `app/recruiters/page.tsx` (new), `app/components/Nav.tsx` (recruiter-only item), `app/profile/page.tsx` (visibility toggle + onboarding wizard)
- Middleware unchanged; role enforced at page level
