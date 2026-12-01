# Development guide

## Repository layout

- `frontend/`: React recruiter interface.
- `backend/app/`: FastAPI API, domain code, persistence, and provider boundaries.
- `backend/alembic/`: database migration history.
- `backend/tests/`: API and tenant isolation tests.
- `backend/app/resumes/`: upload validation, private storage, parsing, extraction, orchestration, and worker services.
- `docs/`: product, architecture, security, evaluation, and decisions.

## Configuration

Copy `.env.example` to `.env`. Use a random 32+ byte `SECRET_KEY`. Production requires PostgreSQL; the SQLite default exists for first-run convenience only. Never commit credentials or candidate content.

Set `PRIVATE_STORAGE_ROOT` to a directory mounted by both API and worker. Use `TASK_ALWAYS_EAGER=true` only for tests or single-process development. Normal operation requires Redis and `celery -A backend.app.tasks.celery_app worker --loglevel=INFO`.

## Commands

```bash
python -m pip install -e ".[dev]"
alembic upgrade head
uvicorn backend.app.main:app --reload
pytest
ruff check backend
```

```bash
cd frontend
npm ci
npm run dev
npm run build
```

## Change rules

Add an Alembic migration for schema changes. Scope every organization query. Store AI prompt/schema/provider versions with outputs. Add tests for success, boundary, failure, and cross-tenant behavior. Do not log candidate content. Document architectural changes as ADRs and actual benchmark runs in a reproducible results artifact.

