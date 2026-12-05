# M18.11 Runtime Acceptance Report

Date: 2026-12-04 (Asia/Calcutta)
Runtime: local Docker Desktop Linux stack
Result: **LOCAL MVP ACCEPTANCE PASSED WITH GAPS**

This is local runtime evidence, not production certification, security certification, or independent validation.

## Preflight

- Docker context `desktop-linux`, engine 29.10.1: PASS.
- PostgreSQL 17.12 and Redis: healthy; Redis returned `PONG`.
- API `/health`: HTTP 200. Frontend: HTTP 200. Celery inspect: `pong`.
- Existing database: `hireflow`, Alembic `0015_execution_audit`.
- Volumes present and preserved: `hireflow-ai_postgres_data`, `hireflow-ai_redis_data`, `hireflow-ai_resume_data`, `hireflow-ai_huggingface_cache`.
- `/health/live` and `/health/ready` exist in the uncommitted local source but return 404 from the older running API image. Deployment was not authorized.

## Synthetic runtime record set

- Run ID: `20261204124707029425`.
- Organization: `M18 Synthetic primary Org 20261204124707029425`.
- Job: `292667e3-4add-4378-a732-201c3a33f0c3`.
- Candidate: `a2c94a60-39a9-43bc-bd16-5c5083248df2`.
- Primary interview: `e5a70d3c-bfdc-4aee-b6ec-1d3dd4302a45`.
- Invitation: `79f84054-12ae-4e70-a2e7-266e7b43192f`.
- Synthetic audio: `f56a9d5e-a7d5-44dc-93e3-536a7769214d`.
- Evaluation Lab experiment: `e2419d7d-fcda-462b-90d4-74cbd6cd76b5`.

Records were retained for auditability. No existing organization or candidate was modified.

## Scenario results

| # | Scenario | Result | Runtime evidence |
|---|---|---|---|
| 1 | Authentication | PASS WITH GAP | Valid login 200, invalid login 401, unauthorized request 401. JWT expiry was not accelerated. |
| 2 | Tenant isolation | PASS | Cross-tenant job, interview and execution detail returned 404. |
| 3 | Invitations | PASS WITH GAP | Creation 201, exchange 200, replay 410, candidate session and logout 204. One-hour expiry was not awaited. |
| 4 | Consent | PASS | Notice, accept, decline, revocation and declined-processing guard verified. |
| 5 | Interview configuration | PASS | Mixed interview, criteria snapshots, deterministic generation, approvals and revision history verified. |
| 6 | Live interview | PASS | Start, invalid-retry guard, recovery, retry, skip and progression verified. |
| 7 | Audio/transcription | PASS | Synthetic WAV accepted; Celery/Whisper Tiny completed; one segment created, approved and linked. |
| 8 | Answer evidence | PASS | Deterministic analysis, retrieval and human review completed. Focused tests cover direct, related, negated and human-verification behavior. |
| 9 | Interview summary | PASS | Generate, edit, separate approval, revision preservation and stale-state update verified. |
| 10 | Scheduling | PASS | Two slots, candidate visibility, booking, idempotent retry, reschedule and cancellation verified. |
| 11 | Evaluation Lab | PASS | Synthetic experiment persisted and completed with dataset checksum and metrics. |
| 12 | Execution Audit | PASS | Listing, detail, pagination bound, tenant isolation and credential absence verified. |
| 13 | Revocation/redaction | PASS | Audio became `purged_on_revocation`; transcript and derived evidence were redacted while audit history remained. |
| 14 | Notification outbox | PASS WITH GAP | Runtime invitation queued with no real delivery. Four mocked-provider tests cover claiming, retries, lease recovery and failure. No live SMTP test. |

## Evaluation evidence

The synthetic 20-case benchmark reported accuracy/macro F1 `1.0`, overall retrieval precision `0.8421`, recall `1.0`, F1 `0.9143`, human-verification recall `1.0`, unsupported-claim rate `0`, and a persisted dataset checksum. These are fixture results, not real-world model-performance claims.

## Browser evidence

- Mocked critical Playwright suite: 6/6 passed.
- Live-stack recruiter navigation: 3/3 passed at 375, 768 and 1440 pixels.
- Live routes checked: dashboard, jobs, candidates, interviews, scheduling, Evaluation Lab, Execution Audit and interview detail.
- No page-level horizontal overflow was observed.

## Gaps

- Token/session expiration remains covered by automated tests rather than a one-hour live wait.
- Live SMTP delivery was deliberately not attempted.
- Reviewer-role mutations are primarily covered by backend tests; the runtime synthetic accounts were owners.
- The running images predate the local liveness/readiness implementation.

## Safety confirmation

No real email was sent. No migration ran against the existing database. No existing record was deleted. No deployment, commit or push occurred. All four existing volumes were preserved.

## Final operational observation — 2026-12-05

After acceptance and browser checks had passed, a final health check found PostgreSQL, Redis, API, frontend and worker all stopped with exit code 255 at the same recent time. Docker engine 29.10.1 remained available and all four volumes remained present. No automatic restart was attempted because startup requires separate authorization. This does not invalidate the earlier captured workflow results, but the local application is not currently running.
