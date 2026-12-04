# API specification

FastAPI generates the canonical OpenAPI document at `/openapi.json`. JSON errors use a stable `detail` message in M1 and will evolve to RFC 9457 problem details before external integrations.

## M1 routes

| Method | Route | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | No | Process health check. |
| POST | `/api/v1/auth/register` | No | Create an organization, owner, membership, and bearer token. |
| POST | `/api/v1/auth/login` | No | Authenticate and issue a short-lived token. |
| GET | `/api/v1/auth/me` | Bearer | Return current user, organization, and role. |
| GET/POST | `/api/v1/jobs` | Bearer | List tenant jobs or create one. |
| GET/PATCH/DELETE | `/api/v1/jobs/{job_id}` | Bearer | Read, update, or delete a tenant-owned job. Cross-tenant IDs return 404. |

## M2 routes

| Method | Route | Roles | Purpose |
|---|---|---|---|
| POST | `/api/v1/candidates/resumes` | Owner, admin, recruiter | Upload a PDF/DOCX, optionally as a new candidate version; returns 202 with processing state. |
| GET | `/api/v1/candidates` | Any organization member | List tenant candidates and latest resume state. |
| GET | `/api/v1/candidates/{candidate_id}` | Any organization member | Read the latest strict profile, evidence references, resume versions, failures, and processing events. |

Uploads are limited by configured byte count, verified by extension, declared media type, binary signature, and DOCX container rules. Exact duplicates in an organization return `409 duplicate_resume`. Candidate identifiers outside the current tenant return 404. Original files have no public retrieval route.

## M3 routes

| Method | Route | Roles | Purpose |
|---|---|---|---|
| GET | `/api/v1/jobs/{job_id}/criteria` | Any organization member | Read the current immutable criteria configuration. |
| POST | `/api/v1/jobs/{job_id}/criteria` | Owner, admin, recruiter | Add a criterion and create a new configuration version. |
| PATCH/DELETE | `/api/v1/jobs/{job_id}/criteria/{criterion_key}` | Owner, admin, recruiter | Change/remove a criterion by cloning the configuration into a new version. |
| POST | `/api/v1/evaluations` | Owner, admin, recruiter | Evaluate a processed candidate resume against the latest job criteria. |
| GET | `/api/v1/evaluations` | Any organization member | List tenant evaluations, optionally filtered by job/candidate. |
| GET | `/api/v1/evaluations/{evaluation_id}` | Any organization member | Read criterion findings, evidence snapshots, uncertainty, and reviews. |
| POST | `/api/v1/evaluations/compare` | Any organization member | Compare two to ten evaluated candidates criterion-by-criterion without ranking. |
| POST | `/api/v1/evaluations/{id}/assessments/{assessment_id}/reviews` | Any organization member | Append a recruiter correction/comment/verification marker. |

Criteria reject protected-trait and behavioral-inference terms. Cross-tenant identifiers return 404. A semantic-only match cannot produce a positive finding. Evaluation responses include the criteria checksum, engine/embedding versions, latency, coverage, quality counters, and original/effective states.

## Implemented M4 interview resources

`/api/v1/interviews` now provides organization-scoped session preparation, interviewer assignments,
consent history, deterministic or optional Gemini question generation, audio upload/transcription,
answer-evidence review, and versioned interview summaries. The generated OpenAPI document is the
canonical endpoint inventory.

## Candidate invitation and consent resources

Recruiter invitation management uses `/api/v1/interviews/{session_id}/invitations`, with revoke
and reissue actions below the invitation ID. Creation returns a fragment-based invitation URL once;
history responses are sanitized. Owner, admin, and recruiter roles may mutate invitations.

Candidate self-service uses the separate `/api/v1/candidate-access` namespace. Token exchange is a
POST, then interview/notice reads, invitation decision, consent decision, consent-gated WAV audio
upload at `POST /audio`, consent revocation,
and logout actions are scoped entirely from a short-lived server-side candidate session. Candidate
credentials never authorize recruiter resources. See `candidate-invitation-consent.md` for the
security model and complete endpoint list.

Persistent live progression uses `POST /candidate-access/live/start`,
`GET /candidate-access/live`, and `POST /candidate-access/live/transition`. Candidate audio
includes the server-issued active progress ID. See `live-interview-orchestration.md` for the state
machine, recovery behavior and confidentiality boundary.

## Planned stable resources

`/applications`, `/interviews/{id}/report`,
`/interviews/{id}/feedback`, `/availability`, `/bookings`, `/workflow-runs`, and
`/evaluation-runs`.

Mutating retryable endpoints will accept `Idempotency-Key`. Cursor pagination is used for candidates, audit, and execution history. Candidate join tokens are short-lived, single-purpose, hashed at rest, and never equivalent to recruiter tokens.

