# Coding Standards

## SQLModel Relationship Pattern

### Avoid Bidirectional Forward References

**Problem**: SQLModel/SQLAlchemy relationships with bidirectional `back_populates` and forward references (`from __future__ import annotations`) cause `KeyError: "list['ModelName']"` at import time due to eager resolution of forward references.

**Root Cause**: When both sides of a relationship use `Relationship(back_populates=...)` with forward reference type hints (e.g., `list["ChildModel"]`), SQLAlchemy's class registry tries to resolve both sides simultaneously, but the forward reference string isn't yet registered.

**Solution**: Use **unidirectional relationships** — keep `back_populates` only on the "one" side (parent), omit it on the "many" side (children).

```python
# ❌ BAD - Causes KeyError at import
class Parent(SQLModel, table=True):
    children: list["Child"] = Relationship(back_populates="parent")


class Child(SQLModel, table=True):
    parent: "Parent" = Relationship(back_populates="children")


# ✅ GOOD - Unidirectional, only parent has back_populates
class Child(SQLModel, table=True):
    parent_id: int | None = Field(default=None, foreign_key="parent.id")
    parent: "Parent" = Relationship()  # No back_populates


class Parent(SQLModel, table=True):
    children: list["Child"] = Relationship(back_populates="parent")
    # Or use sa_relationship_kwargs for lazy loading:
    # children: list["Child"] = Relationship(
    #     back_populates="parent",
    #     sa_relationship_kwargs={"lazy": "selectin"}
    # )
```

**Key Rules**:
1. Define child models **before** parent models (topological order)
2. Add `back_populates` **only on the parent side** (the "one" in one-to-many)
3. On the child side, use `Relationship()` without `back_populates`
4. Use explicit `foreign_key` on the child's FK column
5. For lazy loading control, use `sa_relationship_kwargs={"lazy": "selectin"}` on the parent side

**When You Need Bidirectional Access**:
- Query children via `parent.children` (works with unidirectional)
- Query parent via `child.parent` (works with unidirectional — the FK is on child)
- Don't need `parent.children` AND `child.parent` to both be bidirectional in the ORM sense

**Example from Career Vault** (`backend/models.py`):
```python
# Child models defined FIRST
class Education(SQLModel, table=True):
    profile_id: int | None = Field(default=None, foreign_key="user_profile.id")
    profile: "UserProfile" = Relationship()  # No back_populates


class Certification(SQLModel, table=True):
    profile_id: int | None = Field(default=None, foreign_key="user_profile.id")
    profile: "UserProfile" = Relationship()  # No back_populates


# Parent model defined LAST
class UserProfile(SQLModel, table=True):
    education: list[Education] = Relationship(back_populates="profile")
    certifications: list[Certification] = Relationship(back_populates="profile")
```

---

## Ruff / Linting

- Line length: 100 characters
- Run `ruff check . && ruff format --check .` before committing
- Pre-commit hooks enforce this automatically
- Per-file ignores for E501 (line too long) configured in `pyproject.toml` for:
  - Alembic migrations (generated)
  - SQL query strings
  - CSS/HTML template strings
  - Mock test data

---

## Python Style

- Use `StrEnum` instead of `class X(str, Enum)` (Python 3.11+)
- Use `|` union syntax instead of `Optional[]` / `Union[]`
- Use `list[]`, `dict[]` instead of `List[]`, `Dict[]`
- Google-style docstrings
- Type hints on all public functions

---

## Testing

- Mock `AsyncSession` in `conftest.py` must be updated when adding new models
- Use `pytest-asyncio` for async tests
- Run full test suite: `pytest -v`

---

## Role-Based Access Control

Chain FastAPI dependencies for authorization instead of duplicating role checks in each endpoint:

```python
async def require_recruiter(
    current_user: UserTable = Depends(require_verified_user),
) -> UserTable:
    if current_user.role != "recruiter":
        raise HTTPException(status_code=403, detail="Recruiter access required")
    return current_user
```

- `require_verified_user` depends on `get_current_user` (session cookie auth)
- `require_recruiter` depends on `require_verified_user` (adds role check)
- Always raise `HTTPException(status_code=403)` for authorization failures (never 404)

## Public vs Private Response Schemas

Use separate schemas for different audiences to avoid leaking private data:

```python
class PublicProfileResponse(BaseModel):
    # Safe for recruiter directory — excludes email/phone
    id: UUID
    user_id: UUID
    full_name: str | None = None
    headline: str | None = None
    ...


class UserProfileResponse(UserProfileBase):
    # Owner-only — includes email/phone
    id: UUID
    created_at: datetime
    updated_at: datetime
```

- Use `PublicProfileResponse` for endpoints accessible by other users (e.g., recruiter directory)
- Use `UserProfileResponse` for owner-only endpoints (e.g., `GET/PATCH /api/v1/profile`)
- Never expose `email` or `phone` in public-facing schemas
