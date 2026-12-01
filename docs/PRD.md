# Product requirements

## Product promise

HireFlow AI gives recruitment teams reviewable intelligence with explicit evidence, uncertainty, and human control. The portfolio demonstration follows a focused path: create a job, upload synthetic resumes, inspect structured profiles, compare evidence to criteria, approve an interview, conduct a controlled voice session, and review the report and audit trail.

## Users and jobs to be done

- **Organization owner:** establish a tenant, manage access, retention, providers, and policy.
- **Recruiter:** define a role, review candidates, approve interview scope, schedule sessions, and record a human decision.
- **Reviewer/hiring manager:** inspect evidence and rubrics, correct findings, and leave feedback without administering the tenant.
- **Candidate:** receive a secure invitation, consent to AI/audio processing, test a microphone, complete an approved interview, and request appropriate data handling.

## Functional scope

1. Resume Intelligence: secure PDF/DOCX ingestion, versioning, extraction, source snippets, uncertainty, and retryable background processing.
2. Evidence Evaluation: configurable criteria and weights, deterministic rules plus semantic retrieval, four evidence states, comparisons, and human review.
3. Skill Gap Intelligence: taxonomy-backed required/demonstrated/partial/unverified distinctions and assessment recommendations.
4. Interview Intelligence: recruiter-approved questions and rubric, scoped live voice conversation, transcript, recovery, report, excerpts, corrections, and feedback.
5. Scheduling Intelligence: availability, time zones, conflicts, idempotent booking, reminders, rescheduling, and calendar adapters.
6. Evaluation Lab and Audit: versioned prompts/models/criteria, measured benchmark results, costs, latency, retries, errors, and validation outcomes.

## User journeys

### Recruiter evaluation journey

1. Register an organization and create a job.
2. Define criteria, weights, and acceptable evidence.
3. Upload one or more synthetic resumes and monitor processing.
4. Inspect the extracted profile beside page-referenced source text.
5. Run evaluation and inspect each criterion's state, evidence, uncertainty, and method.
6. Correct findings, compare candidates, and choose next steps. The system does not reject candidates.

### Controlled interview journey

1. Select a job and candidate, interview type, difficulty, competencies, and duration.
2. Generate questions and rubrics; edit and approve the final scope.
3. Candidate opens a short-lived invitation, reads the notice, consents, and tests audio.
4. The system asks only approved questions or bounded follow-ups, shows connection/timer/transcript state, and supports pause/end.
5. Recruiter reviews excerpts, rubric assessments, uncertainty, corrections, and the audit trace.

## Acceptance criteria by milestone

| Milestone | Exit check |
|---|---|
| M0 | Required design documents exist; scope, exclusions, risks, and measurable acceptance checks are explicit. |
| M1 | Migrations apply; registration/login work; tenant A cannot read tenant B data; frontend reaches the real API; CI runs checks. |
| M2 | Valid PDF/DOCX upload-to-profile flow works; invalid/corrupt/duplicate inputs and retry exhaustion are tested. |
| M3 | Every finding has one of four states, evidence or an explicit no-evidence reason, method/version metadata, and human correction. |
| M4 | Required, demonstrated, partial, and unverified skills remain distinct; recommended verification steps are traceable. |
| M5 | Approved 15/30/45 minute voice flow passes live-provider and failure/reconnection tests; consent is recorded; raw audio is off by default. |
| M6 | Concurrent duplicate booking and time-zone/conflict cases are tested; model output cannot directly book. |
| M7 | Dashboard is populated from actual execution records; Evaluation Lab reports only reproducible dataset runs. |
| M8 | Unit/integration/E2E/security/performance suites pass; Docker and deployment smoke tests pass; docs and demo are current. |

## Explicit exclusions

Automated rejection, final hiring recommendations, emotion/personality/honesty/confidence inference, face/body/voice-characteristic scoring, eye-contact scoring, and default raw audio/video storage are prohibited. Camera use, if ever added, is diagnostics only.

## Non-functional requirements

- Tenant ownership on every organization record and defense-in-depth authorization at API and repository layers.
- P95 interactive API target below 400 ms excluding external providers; long tasks are asynchronous.
- Idempotency for uploads, retries, provider callbacks, and bookings.
- Structured logs and traces must not contain resume text, transcripts, tokens, or secrets.
- WCAG 2.2 AA target, keyboard operation, visible focus, reduced-motion support, and responsive layouts.
- Retention and deletion controls apply to derived data and provider copies, not only uploaded files.

