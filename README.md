# HireFlow AI

HireFlow AI is an evidence-grounded recruitment intelligence platform. It helps recruiters manage jobs and candidates, review resume evidence, identify uncertainty and skill gaps, prepare recruiter-approved interviews, and audit every AI-assisted workflow. AI outputs are advisory; people retain hiring authority.

## Current milestone

- **M0 complete:** product requirements, journeys, architecture, data model, API surface, threat model, evaluation plan, roadmap, and architecture decisions.
- **M1 foundation complete:** FastAPI service, React application, organization-scoped authentication, RBAC, tenant-safe job CRUD, migrations, logging, tests, and local/CI configuration.
- **M2 Resume Intelligence implemented:** private PDF/DOCX upload, validation, immutable versions and duplicate detection, PyMuPDF/python-docx parsing, evidence-grounded profiles, uncertainty, background processing with bounded retries, processing history, and recruiter candidate views.
- **M3 Evidence Evaluation implemented:** immutable job-criteria versions, deterministic and semantic evidence retrieval, four-state findings, transparent coverage-aware scoring, traceable citations, candidate comparison, and append-only recruiter corrections.
- M4-M8 remain planned and are not represented as complete in the interface.

## Stack

React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, React Hook Form, Zod, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, Redis, Celery, PyMuPDF, python-docx, and Docker Compose.

## Local setup

Requirements: Python 3.12-3.14, Node 24+, npm 11+, and optionally Docker Desktop.

```bash
python -m venv .venv
.venv/Scripts/activate
python -m pip install -e ".[dev,semantic]"
copy .env.example .env
alembic upgrade head
uvicorn backend.app.main:app --reload
```

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. API documentation is available at `http://localhost:8000/docs` outside production.

For a PostgreSQL/Redis development environment:

```bash
docker compose up --build
```

Compose runs the Alembic migrations once before starting the API and worker. The first BGE
request downloads the model lazily into the persistent `huggingface_cache` volume.

## Verification

```bash
pytest
ruff check backend
cd frontend
npm run build
npm test
```

The API and worker must share `PRIVATE_STORAGE_ROOT`. Development can set `TASK_ALWAYS_EAGER=true`; production must keep it false and run the Celery worker. Files are never served by the web container or exposed through a public API route.

M3.1 uses [`BAAI/bge-small-en-v1.5`](https://huggingface.co/BAAI/bge-small-en-v1.5) as the default semantic retrieval model. Install it with `python -m pip install -e ".[semantic]"`. BGE is lazy-loaded on first retrieval, runs on CPU by default, produces normalized 384-dimensional vectors, and uses its required search prefix for criteria queries only. MiniLM and deterministic hash providers remain explicitly selectable. No provider silently replaces a configured provider after a load failure, and semantic similarity is never proof of candidate capability.

See [development guide](docs/development-guide.md), [architecture](docs/architecture.md), [security model](docs/security.md), [verification record](docs/testing.md), and [roadmap](docs/roadmap.md).

## Responsible AI boundary

HireFlow does not infer personality, honesty, emotion, confidence, or suitability from face, body, or voice characteristics. Missing evidence is never treated as evidence of absence, and no model can reject a candidate or execute authorization-sensitive scheduling.

