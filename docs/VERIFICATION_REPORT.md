# Verification report

Last updated: 3 December 2026

## Current verified baseline

| Check | Result |
| --- | --- |
| Backend lint | PASS — Ruff reported `All checks passed!` |
| Backend tests | PASS — 90 passed, 2 skipped |
| Frontend tests | PASS — 27 passed across 11 files |
| Frontend build | PASS — TypeScript and Vite; 1,841 modules transformed |
| Playwright M3 E2E | PASS — 1 synthetic recruiter evidence journey in local Chrome |
| Evidence benchmark | PASS — 20 cases; overall retrieval F1 0.9143; state accuracy 1.0 |
| Compose validation | PASS |
| PostgreSQL | Healthy running container |
| Redis | Healthy running container |
| FastAPI | Healthy running container |
| Celery | Running container |
| Frontend | Healthy running container |
| Persistent volumes | PostgreSQL, Redis, resumes and Hugging Face cache present |

## Important boundaries

- Two live-provider tests are intentionally skipped by the normal backend suite.
- No Docker image was rebuilt in this audit.
- No migration was applied and no database or volume was reset.
- The synthetic benchmark is a regression tool, not a production hiring-accuracy claim.
- Live Gemini was not called.
- Live BGE was not freshly verified on 3 December: Docker was unavailable and the host lacks `sentence-transformers`. The earlier 2 December container result remains documented separately.
- Alembic migration 0010 upgrades successfully in the automated SQLite migration-chain test; it has not been applied to local PostgreSQL.
- Browser-E2E is now part of the repository and CI. A live API/database/worker browser journey remains future work.
- Local pinned-Chromium download was blocked by CDN reset/gateway errors; installed Chrome completed the test.

