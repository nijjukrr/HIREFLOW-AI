# Database design

All organization-owned rows carry `organization_id`; composite indexes begin with it. API queries require tenant context, and PostgreSQL row-level security is planned as production defense in depth. Mutable domain records retain version or audit history. Times are stored as UTC instants with IANA time-zone identifiers alongside scheduling inputs.

```mermaid
erDiagram
  ORGANIZATION ||--o{ MEMBERSHIP : has
  USER ||--o{ MEMBERSHIP : joins
  ORGANIZATION ||--o{ JOB : owns
  JOB ||--o{ JOB_CRITERIA_VERSION : defines
  ORGANIZATION ||--o{ CANDIDATE : owns
  CANDIDATE ||--o{ RESUME_DOCUMENT : uploads
  RESUME_DOCUMENT ||--o{ RESUME_VERSION : versions
  RESUME_VERSION ||--o{ EVIDENCE_SPAN : contains
  RESUME_VERSION ||--o{ CANDIDATE_PROFILE_VERSION : yields
  JOB_CRITERIA_VERSION ||--o{ EVALUATION_RUN : evaluates
  CANDIDATE ||--o{ EVALUATION_RUN : receives
  EVALUATION_RUN ||--o{ CRITERION_FINDING : contains
  CRITERION_FINDING }o--o{ EVIDENCE_SPAN : cites
  CANDIDATE ||--o{ INTERVIEW_SESSION : attends
  JOB ||--o{ INTERVIEW_SESSION : scopes
  INTERVIEW_SESSION ||--o{ INTERVIEW_QUESTION : approves
  INTERVIEW_SESSION ||--o{ INTERVIEW_TURN : records
  INTERVIEW_SESSION ||--o| INTERVIEW_REPORT : produces
  INTERVIEW_SESSION ||--o| BOOKING : schedules
  ORGANIZATION ||--o{ WORKFLOW_RUN : observes
  WORKFLOW_RUN ||--o{ TASK_RUN : contains
  ORGANIZATION ||--o{ AUDIT_EVENT : records
```

## Integrity rules

- Original document hash plus organization ID detects duplicates; a candidate may retain several document versions.
- Evidence spans store document version, page, character offsets, and a short immutable excerpt hash.
- Findings use `demonstrated`, `partially_demonstrated`, `not_evidenced`, or `requires_human_verification`; `not_evidenced` means the submitted material did not support the criterion, never that the person lacks it.
- Every evaluation references immutable criteria, prompt, provider/model, schema, taxonomy, retrieval, and application versions.
- Corrections append records with actor, reason, before/after values, and timestamp.
- Booking uniqueness and overlap exclusion are enforced transactionally, not by model output.
- Audit events are append-only, contain actor/action/resource/result/request ID, and exclude resume/transcript bodies.

## Implemented schema

M1 implements `organizations`, `users`, `memberships`, and `jobs`. M2 adds `candidates`, `resume_documents`, immutable `resume_versions`, `candidate_profile_versions`, `evidence_spans`, and `resume_processing_events`. M3 adds `evaluation_configurations`, `evaluation_criteria`, `candidate_evaluations`, `criterion_assessments`, `assessment_evidence`, and append-only `assessment_reviews`. Criteria versions carry a canonical SHA-256 checksum. Evaluations bind job, candidate, resume version, criteria version, engine version, embedding model, latency, coverage, and quality counters. Evidence is copied into an immutable evaluation snapshot so later profile changes cannot silently rewrite historical findings. Alembic owns schema change. SQLite is supported only for fast local tests; PostgreSQL is the deployment database.

