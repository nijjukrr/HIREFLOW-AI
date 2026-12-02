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

### Semantic embeddings

Install the optional semantic runtime alongside development tools:

```bash
python -m pip install -e ".[dev,semantic]"
```

The semantic extra uses Sentence Transformers 6.3+, whose published package metadata supports the repository's Python 3.14 development runtime.

The default configuration is:

```dotenv
EMBEDDING_PROVIDER=bge
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
EMBEDDING_DEVICE=cpu
```

MiniLM remains available:

```dotenv
EMBEDDING_PROVIDER=minilm
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DEVICE=cpu
```

Offline deterministic tests must opt in explicitly:

```dotenv
EMBEDDING_PROVIDER=hash
EMBEDDING_MODEL=deterministic-token-hash-embedding-v1
EMBEDDING_DEVICE=cpu
```

Creating the provider does not import Sentence Transformers or download a model. The first semantic embedding request downloads the configured model when it is absent from the Hugging Face cache. To download BGE deliberately before starting the service:

```bash
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5', device='cpu')"
```

Subsequent execution can use the local Hugging Face cache offline. Configure the standard Hugging Face cache environment variables when the cache must live on a persistent volume. A missing dependency, inaccessible model, or invalid model output raises an actionable error; production never falls back silently. The provider is cached per provider/model/device configuration, so a process loads one model instance rather than one per request. Model initialization and inference calls are lock-protected for safe shared use within the process; batch embedding is a future optimization.

### Optional PDF OCR

Native PDF extraction always runs first. OCR is attempted only for pages below
`OCR_MIN_CHARS_PER_PAGE` and only when `OCR_ENABLED=true`. PyMuPDF OCR requires Tesseract and the
configured language data on the host. OCR-derived pages are labeled `pdf_ocr_page`; failures are
normalized and never replace usable native text.

For Docker, build the API and worker with Tesseract only when OCR is required:

```bash
docker compose build --build-arg INSTALL_OCR=true api worker
```

OCR remains disabled until explicitly configured. The normal image build never downloads a BGE
model or runs OCR.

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

## Optional Gemini interview questions

Gemini question generation uses the official google-genai SDK from the gemini project extra.
It is disabled by default. Configure GEMINI_ENABLED=true, GEMINI_API_KEY, GEMINI_MODEL,
GEMINI_TIMEOUT_SECONDS (default 30), and GEMINI_MAX_OUTPUT_TOKENS (default 2048). The model name is
deliberately configuration-only. Normal tests mock the provider and make no external calls. Run the
optional live structured-output smoke test with credentials configured:

    RUN_LIVE_GEMINI_TEST=1 python -m pytest -q -m live_gemini backend/tests/test_live_gemini.py

