# Implementation log

## 3 December 2026 — Project completion audit started

- Audited Git state, backend/frontend modules, migrations, routes, tests, Compose, CI and documentation.
- Confirmed the repository is on `main` at `da940b717c209f6201606e5b713b3814028b46a2` and was clean at audit start.
- Re-ran backend Ruff and pytest, frontend Vitest and production build, and the 20-case evidence benchmark.
- Validated Compose and inspected running service/container/volume state without rebuilding or restarting anything.
- Classified implemented, tested and verified status in `PROJECT_COMPLETION_AUDIT.md`.
- Selected durable M3 browser-E2E coverage as the first unfinished priority.

## 3 December 2026 — M3 browser verification gate

- Added Playwright configuration and an entirely synthetic recruiter journey.
- Covered evidence comparison without ranking, evidence citation visibility, append-only recruiter correction and the resulting Skill Gap Intelligence state.
- Added the E2E command to the frontend package and GitHub Actions frontend job.
- Corrected the API specification so implemented skill-gap and interview resources are no longer listed as planned.
- The managed Chromium download failed locally because of CDN `ECONNRESET`/gateway errors; the same Chromium project passed against the installed Chrome channel: 1 test passed.
- A fresh live BGE attempt could not run: Docker was unavailable and the host lacks the optional semantic dependency. The provider produced the expected explicit loading error and did not fall back.

## 3 December 2026 — M4 interview configuration

- Added reversible migration `0010_interview_configuration` with conservative defaults for existing sessions.
- Added explicit interview type, difficulty, stable competency keys and maximum follow-up count to session create/update/read contracts.
- Validated competency keys against the immutable criteria snapshot and rejected unrelated identifiers.
- Scoped deterministic/Gemini preparation plans to the selected competencies and included configuration in the reproducibility checksum.
- Added recruiter controls for type, difficulty, criteria selection and follow-up limits.
- Added backend and frontend regression coverage.
- Ruff passed; backend suite passed with 90 tests and 2 opt-in skips; 27 frontend tests, production build and the Playwright M3 journey passed.
- Migration 0010 was verified against the SQLite Alembic chain but not applied to PostgreSQL because Docker was unavailable.

All results in this log are local results unless explicitly identified otherwise.

## 4 December 2026 — M6 security and reliability hardening

- Preserved the uncommitted M3–M5 and candidate-invitation work. The pass began on `da940b7`;
  while verification was in progress the branch advanced externally to `3382b29`, matching
  `origin/main`. No commit or push was performed as part of this M6 work.
- Added an atomic Redis-backed candidate-token exchange limiter with hashed keys, key expiry,
  configurable limits and a bounded local fallback for Redis outages.
- Serialized invitation creation, revocation and reissue on interview-session rows and retained
  invitation-row locking for one-time redemption.
- Added opt-in isolated-PostgreSQL migration and separate-connection concurrency tests. They were
  not executed because Docker/PostgreSQL was unavailable.
- Serialized final audio-upload consent checks with consent decline/revocation, while preserving the
  existing pre-inference and pre-persistence transcription guards.
- Added bounded Celery transcription retries and made completed transcription tasks idempotent.
- Allowed reviewers to read sanitized invitation history while retaining mutation restrictions.
- Replaced invitation-history relationship iteration with eager-loaded, ordered queries to avoid
  notification/notice N+1 queries.
- Sanitized externally supplied request IDs before logging or storing them in audit events.
- Expanded cookie, origin, CSRF, expiry, rollback, tenant-scope, session-revocation, Redis-fallback,
  migration-schema and consent-gating tests.
- Final local gates: Ruff passed; backend 100 passed and 3 opt-in/environment tests skipped;
  frontend 30 passed; production build passed; five Playwright journeys passed; Compose parsed.
- No container, service, persistent volume or existing database was modified.

## 4 December 2026 — Completion audit refresh and M3 comparison harness

- Reconciled the master completion roadmap with the current codebase and updated the audit base to
  `3382b29` while preserving all uncommitted M6 work.
- Refactored the synthetic benchmark so any explicit embedding provider can be evaluated on the
  identical versioned gold set.
- Added an opt-in BGE/MiniLM comparison command that records model IDs, dataset version, execution
  time, configuration and metrics without selecting candidates or declaring a model winner.
- Added deterministic regression tests for comparison metadata and provider-count validation.
- Ruff, 17 focused benchmark/embedding tests and the full 102-test backend suite passed;
  deterministic benchmark metrics remained unchanged. Three environment/opt-in tests were skipped.
- Attempted the real comparison on the host. It stopped with the intended actionable error because
  `sentence-transformers` is absent; no fallback or fabricated metrics were produced.

## 4 December 2026 — Candidate voice-interview foundation

- Added invitation-scoped candidate WAV submission protected by the existing HttpOnly candidate
  session, CSRF/origin checks, accepted invitation and active candidate consent.
- Extracted shared private audio persistence so recruiter and candidate uploads retain identical
  validation, duplicate protection, private storage and bounded transcription processing.
- Added browser microphone capture that starts only on an explicit candidate action, creates PCM
  WAV locally and exposes clear recording, upload, success and error states.
- Added backend consent-gate and successful candidate transcription coverage plus frontend tests
  for consent-dependent recorder visibility and correct multipart submission.
- Final gates for this increment: Ruff passed; backend 102 passed with 3 explicit skips; frontend
  32 passed; the production build passed with the existing bundle-size advisory.
- Real microphone/device and container-worker verification remain outstanding.

## 4 December 2026 — M7 live interview orchestration

- Added reversible migration `0012_live_orchestration` with one invitation-scoped live run and
  immutable approved-revision progress snapshots.
- Added server-authorized start, resume and transition APIs with ordered question delivery, future
  question redaction, valid-state enforcement and audit events.
- Bound candidate audio to the active progress row in the same database transaction that marks the
  question answered and advances the run.
- Added persistent recovery, retry and skip behavior for microphone and upload failures.
- Added candidate progress, question, completion and recovery UI without exposing recruiter-only
  evidence, scores, notes or rubrics.
- Added migration, eligibility, ordering, invalid transition, refresh, recovery, completion,
  duplicate submission and microphone-denial tests using synthetic data.
- Final local gates: Ruff passed; backend 103 passed with 3 explicit skips; frontend 34 passed;
  production build passed; all 6 Playwright journeys passed serially. The first six-worker browser
  run hit local setup/navigation timeouts, while the new M7 journey itself passed in both runs.
- No migration, deployment, container restart, database reset or volume operation was performed.

