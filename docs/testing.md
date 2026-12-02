# Verification record

## M2 baseline - 1 December 2026

Before M2 changes:

- Backend: 7 tests passed; 95% statement coverage.
- Backend Ruff: passed.
- Frontend: 2 tests passed.
- Frontend TypeScript/Vite production build: passed.
- npm audit: zero reported vulnerabilities.
- Docker was not installed; no Docker, Redis, or PostgreSQL runtime was available.

No functional M0/M1 defect was present in the automated baseline. Generated TypeScript build artifacts were not ignored; M2 added ignore rules. The browser E2E run later identified a reactive authentication-state defect after login, which was fixed and covered by a frontend regression test.

## M3 baseline - 1 December 2026

Before M3 changes: backend 32 tests passed at 90% statement coverage, Ruff passed, frontend 6 tests across 3 files passed, the TypeScript/Vite build passed, and npm audit reported zero vulnerabilities. Docker, Redis, and PostgreSQL were unavailable.

## M2 verification - 1 December 2026

- Backend: 32 tests passed; 90% statement coverage.
- Frontend: 6 tests across 3 files passed.
- Ruff: passed.
- TypeScript/Vite production build: passed.
- npm audit: zero reported vulnerabilities.
- Alembic: upgrade to head, schema drift check, and downgrade to base passed on SQLite.
- Background worker: a real Celery worker with an in-memory broker processed a queued resume successfully; dispatch and bounded-failure paths also passed.
- Browser E2E: signed in, uploaded a two-page synthetic PDF through the recruiter UI, observed a completed candidate profile with skills, experience, education, projects, page references, uncertainty labels, and queued/processing/completed history. Browser console reported no warnings or errors.

Coverage includes PDF/DOCX parsing, invalid/empty/malformed inputs, strict schema rejection, evidence references, instruction-like content, duplicate detection, resume versioning, private processing, retries/failure visibility, RBAC, tenant isolation, component rendering, and upload-to-profile API flow.

## M3 verification - 1 December 2026

- Backend: 41 tests passed; 91% statement coverage.
- Frontend: 7 tests across 4 files passed.
- Ruff and TypeScript/Vite production build: passed.
- Alembic: upgrade to head, schema drift check, one-revision downgrade, and re-upgrade passed on SQLite.
- Synthetic 20-case `evaluation-gold-v1` benchmark: 0.8421 overall retrieval precision, 1.0 recall, 0.9143 F1, 1.0 state accuracy/macro F1/human-verification recall/evidence-support rate, and 0 unsupported-claim rate. This is a small CI regression set, not a real-world quality estimate.

M3 coverage includes criteria validation/versioning, normalized weights, prohibited criteria, exact and semantic-only evidence semantics, missing-evidence scoring, page/offset traceability, strict result schemas, reproducibility, review history, tenant isolation, RBAC, criterion comparison, and frontend state rendering.

Browser E2E used two synthetic candidates and verified: owner sign-in; versioned 60/40 criteria creation; private PDF and DOCX upload; completed extracted profiles; an evaluation showing Python as demonstrated with page 1 and offsets 57–91; Kubernetes as unscored/not evidenced; 100% evidenced-only score with 60% coverage; an append-only correction to human verification; review history; and a two-candidate, criterion-level comparison with no rank or recommendation. The browser console contained no application warnings or errors.

The two local E2E evaluations recorded 11.698 ms minimum, 13.170 ms mean, and 14.642 ms maximum engine latency on SQLite with the deterministic offline embedding fallback. This sample is too small for a performance claim and excludes upload/extraction and browser time.

## M3.1 embedding integration - 1 December 2026

The pre-change backend baseline was 41 passing tests at 91% coverage with Ruff passing. Frontend dependencies were absent from the fresh clone and restored with `npm ci`. After M3.1, 54 backend tests passed at 92% coverage, Ruff passed, 7 frontend tests passed, the TypeScript/Vite production build passed, and npm audit reported zero vulnerabilities. At that checkpoint, M3.1 tests mocked BGE lifecycle/output behavior and actual BGE inference was still unverified.

On 2 December 2026 the opt-in live BGE test passed on CPU in the semantic Docker image with the real
`BAAI/bge-small-en-v1.5` model. Normal CI continues to skip this marked test. Optional OCR routing,
failure handling, and provenance are unit tested; a real scanned document with system Tesseract was
not executed in this environment.

## Unverified infrastructure

Docker is not installed in the development environment. PostgreSQL migrations/constraints, Redis broker transport, multi-process shared-volume behavior, production container startup, malware scanning, production embedding/model integration, and a licensed real-world accuracy benchmark were not verified and must remain explicit deployment gates.

