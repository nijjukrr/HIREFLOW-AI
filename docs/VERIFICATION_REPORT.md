# Verification report

Last updated: 4 December 2026

## M6 security and reliability verification

The M6 pass began against branch `main` at `da940b717c209f6201606e5b713b3814028b46a2`.
During verification, the repository advanced externally to
`3382b29ecf10e5a32917028b01e7c3def51bb922` (matching `origin/main`); the remaining
uncommitted M6 hardening changes were preserved and verified against that final base.

| Area | Status | Evidence and boundary |
| --- | --- | --- |
| Recruiter JWT, membership and role checks | VERIFIED | Existing authorization tests plus invitation reviewer/mutation tests pass. Candidate cookies do not authorize recruiter endpoints. |
| Token generation and digest-only storage | VERIFIED | `secrets.token_urlsafe(32)`, SHA-256 persistence, sanitized responses/outbox and replay tests pass. |
| Candidate session cookie | VERIFIED | Tests confirm HTTP-only, SameSite Strict, scoped path and production Secure flag. Expiry, logout and invitation-revocation rejection pass. |
| CSRF and origin protection | VERIFIED | State changes require a digest-checked CSRF token; untrusted origins and incorrect tokens are rejected. |
| Tenant and candidate isolation | VERIFIED | Cross-tenant list/revoke returns safe 404; query/request-ID changes cannot alter invitation-derived candidate scope. |
| Invitation transaction serialization | PARTIALLY VERIFIED | Session-row and invitation-row locks are implemented. SQLite behavior and rollback tests pass; PostgreSQL concurrency was not executed. |
| Consent and processing gates | VERIFIED in automated tests | Invitation acceptance remains separate from consent. Decline/revoke blocks upload; revocation purges/redacts audio, transcript, findings and summaries. |
| Mid-transcription revocation | VERIFIED in automated tests | Worker checks consent before inference and again before persistence; the synthetic mid-flight revocation test discards output. |
| Upload versus revocation race | PARTIALLY VERIFIED | Final consent check and audio commit now serialize with decline/revocation on the interview-session row. PostgreSQL transaction scheduling was not exercised. |
| Shared exchange rate limiting | PARTIALLY VERIFIED | Atomic Redis Lua counter and cross-instance fake-Redis test pass. Live Redis execution was unavailable; outage fallback is deliberately per-process. |
| Notification outbox | PARTIALLY VERIFIED | Transactional creation and safe payload pass. No delivery worker, encrypted link handoff or retry processor exists. Queued is not treated as sent. |
| Audit events and correlation IDs | VERIFIED in automated tests | Invitation/consent events store notice provenance and sanitized request IDs. Token/session secrets are not logged. |
| Migration 0011 on SQLite | VERIFIED | Full upgrade, schema/index/checksum assertions and downgrade to 0010 pass. |
| Migration 0011 on PostgreSQL | NOT VERIFIED | Docker engine was unavailable. The opt-in isolated test suite was added but skipped. |
| Concurrent PostgreSQL redemption/reissue | NOT VERIFIED | Separate-connection tests were added and guarded to require an explicitly named isolated test database. They did not run. |
| Transcription retry/idempotency | TESTED | Completed tasks return without duplicate persistence; Celery failures now use bounded exponential retries. No live worker failure was exercised. |
| Invitation history query behavior | TESTED | Sanitized history uses ordered eager loading for notice and notification relationships. No production-scale query benchmark was run. |
| Health/readiness | PARTIALLY VERIFIED | API liveness endpoint and Compose health checks exist. There is no dependency-aware API readiness endpoint. |
| Database pool configuration | PARTIALLY VERIFIED | `pool_pre_ping` is enabled; pool sizing/timeouts use SQLAlchemy defaults and need load-informed production settings. |
| Frontend bundle | PARTIALLY VERIFIED | Production build passes; the main bundle remains above Vite's 500 kB advisory threshold. |

### M6 environment boundary

- `docker compose config` can be parsed, but Docker Desktop's Linux engine is unavailable.
- No container was started, rebuilt or restarted.
- No migration was applied to the existing PostgreSQL database.
- No database, resume, audio file or Docker volume was deleted, reset or recreated.
- Redis-backed behavior and PostgreSQL locks remain runtime-unverified despite deterministic unit and
  opt-in integration coverage.

### M6 quality gates

| Check | Actual result |
| --- | --- |
| Backend lint | PASS — `python -m ruff check backend` reported `All checks passed!` |
| Backend tests | PASS — 100 passed, 3 skipped in 19.16 seconds |
| Frontend tests | PASS — 30 passed across 12 files |
| Frontend build | PASS — 1,843 modules transformed; 540.72 kB main bundle warning remains |
| Browser E2E | PASS — 5 Playwright journeys passed in 19.7 seconds using installed Chrome |
| Compose parsing | PASS — `docker compose config --quiet` exited 0 |
| Docker runtime | NOT VERIFIED — Docker Desktop Linux engine pipe was unavailable |
| Secret-pattern scan | PASS — no common private-key or provider-token patterns found |
| Diff whitespace check | PASS — `git diff --check` found no whitespace errors |

The three backend skips are the explicitly isolated PostgreSQL M6 suite, live BGE, and live
Gemini. None was silently replaced with a mock integration result.

### M6 production blockers

1. Run migration 0011 upgrade/downgrade/re-upgrade and concurrency tests against a disposable
   PostgreSQL database.
2. Exercise the Redis Lua limiter against the real Compose Redis service and multiple API workers.
3. Add a real outbox dispatcher with encrypted/single-use invitation delivery material, bounded
   retries and provider delivery receipts before claiming email delivery.
4. Add dependency-aware readiness and set database pool limits using measured concurrency.
5. Load-test invitation listing, candidate exchange and audio upload before commercial traffic.
6. Resolve or explicitly accept the frontend bundle-size warning.

## M7 live interview orchestration verification

| Area | Status | Evidence and boundary |
| --- | --- | --- |
| Persistent run and question progression | TESTED | SQLite migration and synthetic API tests cover start, ordering, restore, recovery, retry, skip and completion. |
| Approved-question confidentiality | TESTED | Start snapshots only approved current revisions; pending question text and recruiter evidence fields are absent from candidate responses. |
| Candidate audio progression | TESTED | Audio asset and answered-question advancement commit together; stale and duplicate submissions return conflicts. |
| Consent and invitation enforcement | TESTED | Unaccepted invitations and inactive consent cannot start, transition or upload. Existing revocation/session invalidation tests pass. |
| Browser candidate workflow | VERIFIED with mocked APIs | Installed Chrome rendered start/current-question/progress/recording controls at 375px without overflow. Six Playwright journeys passed serially. |
| Real microphone and network interruption | NOT VERIFIED | Unit UI tests cover permission denial and recovery; physical microphone and disrupted network were not exercised. |
| Migration 0012 on SQLite | VERIFIED | Upgrade to head, schema assertions, downgrade to 0011 and downgrade through 0010 pass. |
| Migration 0012 on PostgreSQL | NOT VERIFIED | Docker Desktop Linux engine remained unavailable; no existing database was modified. |
| Redis/Celery/container processing | NOT VERIFIED | No service was rebuilt or restarted and no volume was touched. |

## Historical pre-M6 baseline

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

