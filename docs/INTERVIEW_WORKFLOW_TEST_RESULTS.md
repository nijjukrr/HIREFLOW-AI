# Interview Workflow Test Results

Date: 2026-12-05 (Asia/Calcutta)

## Environment

- Docker context: `desktop-linux`
- PostgreSQL: existing `hireflow-ai-db-1`; database `hireflow`
- Alembic revision: `0015_execution_audit`
- Redis: `PONG`
- API health: HTTP 200
- Frontend: HTTP 200
- Celery: one worker returned `pong`
- Persistent volumes preserved: PostgreSQL, Redis, resume and Hugging Face cache

## Automated quality gates

| Check | Result |
| --- | --- |
| `python -m ruff check backend` | PASS — All checks passed |
| Focused backend interview suite | PASS — 29 tests across session, invitation, notification, audio, evidence and summary modules |
| `npm test -- --run` | PASS — 15 files, 40 tests |
| `npm run build` | PASS — 1,850 modules transformed; build completed in 9.66 s |

The frontend build reported a non-blocking warning that the primary JavaScript chunk is larger than 500 kB after minification.

## Live browser and runtime results

| Scenario | Result |
| --- | --- |
| Recruiter login and navigation | PASS |
| Live interview-session creation | PASS — POST returned 201 and row persisted |
| Correct organization ownership | PASS |
| Competency selection persistence | PASS |
| Question generation and revisions | PASS |
| Invitation and consent separation | PASS |
| Candidate question progression | PASS |
| Candidate browser microphone | BLOCKED by the automation browser permission environment |
| Synthetic WAV/Whisper transcription | PASS |
| Transcript approval/linkage | PASS |
| Direct evidence | PASS |
| Semantic-only evidence routed to verification | PASS |
| Human review decisions | PASS |
| Summary generation/edit/approval | PASS |
| Summary stale warning | PASS |
| Consent revocation | PASS |
| Audio deletion and transcript redaction | PASS |
| Evidence and all summary revisions redacted | PASS |
| Browser console warnings/errors during final verification | PASS — none captured |

## Revocation database evidence

- Consent decision is `revoked` with timestamp and reason.
- Audio asset status is `purged_on_revocation`; `storage_key` is cleared and `purged_at` is populated.
- Audio event history contains queued, processing, completed and purge events.
- Both transcript segments and every transcript revision contain `[REDACTED]` and redacted status.
- Both answer findings contain `[REDACTED]` with redaction timestamps.
- Summary redaction created revision 4; revisions 1–4 all contain `[REDACTED]`, empty structured payloads and redacted status.
- Invitation audit history preserves creation, redemption, acceptance, consent acceptance, interview start and both question skips.

## Files changed by this mission

Only documentation was added:

- `docs/INTERVIEW_CREATION_ROOT_CAUSE.md`
- `docs/INTERVIEW_WORKFLOW_LIVE_DEMO.md`
- `docs/INTERVIEW_WORKFLOW_USER_GUIDE.md`
- `docs/INTERVIEW_WORKFLOW_TEST_RESULTS.md`

No application source, migration, container, image, volume or configuration was changed.

## Remaining defects and limitations

1. Docker Desktop's Linux backend stopped repeatedly with the same engine-level symptom. The initiating cause remains unproven and is the main live-demo reliability risk.
2. The automation browser could not surface a microphone permission control; live candidate recording was replaced with a disclosed synthetic WAV through the supported recruiter upload path.
3. Invitation expiry was not accelerated and transcription failure was not forced in the persistent environment.
4. Gemini remained disabled. BGE-backed semantic retrieval was observed through the running application, but Gemini functionality was not claimed.

## Final classification

**PASS WITH OPERATIONAL RISK.** The application workflow passed live from session creation through revocation/redaction. Docker Desktop stability must be addressed or actively managed before relying on an uninterrupted presentation.
