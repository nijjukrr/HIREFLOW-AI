# Live interview orchestration

M7 adds persistent, invitation-scoped candidate progression on top of approved interview
questions and the existing consent, private audio, transcription, evidence and summary pipeline.
It does not generate questions during an interview and does not expose evidence states, scores,
resume evidence, recruiter notes or rubrics to candidates.

## State model

`interview_live_runs` contains one run per invitation. A run is `in_progress`,
`recovery_required` or `completed`. It snapshots interview type, difficulty, competency IDs,
follow-up limit and the approved-question count at start.

`interview_question_progress` snapshots the approved revision ID and text in configured order.
Question states are `pending`, `active`, `answered`, `skipped` and `recovery_required`. Exactly one
question is active or requires recovery while a run is unfinished. Pending question text is not
returned to the candidate before it becomes active.

Valid candidate transitions are:

- start: no run to `in_progress`, with the first approved question active;
- recording failure: `active` to `recovery_required`;
- retry: `recovery_required` to `active`;
- confirmed upload: `active` to `answered`, then activate the next question;
- skip: `active` or `recovery_required` to `skipped`, then activate the next question;
- final answer/skip: run to `completed` and interview session to `completed`.

Invalid, stale, future-question and repeated transitions return conflict or not-found responses.
Database constraints allow one run per invitation, one progress row per question and position, and
one progress binding per audio asset.

## Candidate API

All endpoints use the invitation-scoped HttpOnly cookie. Mutations also require the candidate CSRF
token and an allowed origin.

- `POST /api/v1/candidate-access/live/start`
- `GET /api/v1/candidate-access/live`
- `POST /api/v1/candidate-access/live/transition`
- `POST /api/v1/candidate-access/audio` with `progress_id` and WAV `file`

Starting requires an accepted invitation, active candidate consent, a recruiter-ready session, and
approved current revisions for every configured question. Start is idempotent. Audio submission
locks and validates the invitation-derived run and active progress row; it never trusts a
candidate-provided session, organization or question ID.

## Recovery and consent

The browser records only after an explicit Start action and encodes mono PCM WAV locally. A denied
or unavailable microphone and an unconfirmed upload move the current question into persistent
recovery. Candidates can retry or skip. Refresh and reconnect restore server state.

The server never assumes an upload succeeded before its transaction commits. Answer progression
and the audio-asset row commit together. Duplicate or stale submissions are rejected. Existing
consent checks run before validation and again under the interview-session lock. Revocation blocks
status, transition and audio endpoints and retains the existing deletion/redaction workflow.

## Migration

Migration `0012_live_orchestration` is reversible and has no destructive backfill. Apply only after
review with `alembic upgrade head`; downgrade one revision with
`alembic downgrade 0011_candidate_invites`. No migration was applied to the existing local
PostgreSQL database during implementation.

## Tests and limitations

Normal local tests use synthetic data and SQLite. The guarded PostgreSQL suite validates the full
migration chain when `TEST_POSTGRES_URL` names an isolated test database and
`TEST_POSTGRES_ISOLATED=1`. PostgreSQL row-lock scheduling, live Redis/Celery, real microphone
hardware, upload interruption after server commit, and multi-tab candidate behavior remain runtime
verification items. PCM capture currently uses the broadly supported but deprecated Web Audio
`ScriptProcessorNode`; an AudioWorklet is a future compatibility improvement.
