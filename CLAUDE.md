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
