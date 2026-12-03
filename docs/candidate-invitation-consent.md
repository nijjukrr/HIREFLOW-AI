# Candidate invitation and consent workflow

## Scope and decisions

Recruiter authentication remains unchanged. Candidate access is a separate, single-invitation capability and never authorizes recruiter APIs. Possession of the invitation link is the initial access check; it is not strong identity proof. Recruiters must therefore confirm the destination email instead of relying on resume-extracted contact data.

Accepting an invitation and accepting processing consent are separate actions. Declining consent does not decline the interview, alter an evaluation, or make a hiring decision. The active-consent predicate is `decision == accepted AND revoked_at IS NULL` across audio upload, transcription, answer evidence, and interview summaries.

## Token and session lifecycle

1. Creation generates 32 random bytes using `secrets.token_urlsafe(32)` and persists only a SHA-256 digest.
2. The one-time link places the raw token in the URL fragment. It is returned only by create/reissue and is absent from list responses, logs, and the notification outbox.
3. `/candidate-access/exchange` accepts the token in a POST body, locks the invitation row, changes `pending` to `redeemed`, and creates a short-lived server-side session.
4. The browser removes the fragment immediately and receives an HTTP-only, SameSite Strict cookie. State changes require a separate CSRF token and allowed origin.
5. Redeemed, expired, revoked, or replaced tokens return the same unavailable response. Reissue invalidates earlier pending/redeemed invitations and candidate sessions.
6. Logout, invitation revocation, and expiry prevent subsequent candidate access.

Token-exchange rate limiting is process-local (10 attempts per source address per minute). A shared Redis-backed limiter is recommended before horizontally scaling the API.

## Consent notice versioning

Migration `0011_candidate_invites` seeds immutable notice `interview-processing-v1`. Each candidate decision references its notice row, version, checksum, source, invitation, and attestation time. Historical consent records are backfilled as `accepted` and `recruiter_attested`; they are never represented as candidate self-service decisions. Corrections require a new notice version.

Candidate revocation reuses the existing purge/redaction workflow for private audio, transcript revisions, answer findings, and summary revisions while preserving audit records.

## API

Recruiter endpoints (owner/admin/recruiter):

- `POST /api/v1/interviews/{session_id}/invitations`
- `GET /api/v1/interviews/{session_id}/invitations`
- `POST /api/v1/interviews/{session_id}/invitations/{invitation_id}/revoke`
- `POST /api/v1/interviews/{session_id}/invitations/{invitation_id}/reissue`

Candidate endpoints use only the invitation-derived organization, candidate, and interview:

- `POST /api/v1/candidate-access/exchange`
- `GET /api/v1/candidate-access/interview`
- `POST /api/v1/candidate-access/invitation-decision`
- `GET /api/v1/candidate-access/consent-notice`
- `POST /api/v1/candidate-access/consent-decision`
- `POST /api/v1/candidate-access/consent-revocation`
- `POST /api/v1/candidate-access/logout`

## Notification outbox

Invitation and queued outbox rows commit in one transaction. The provider-neutral outbox contains the destination, template name, invitation ID, safe session metadata, status, attempts, and safe failure details. It deliberately does not contain the raw token. No delivery worker or external provider is configured, so `queued` must not be described as `sent`; development recruiters copy the one-time link from the creation response.

## Operations and rollback

Apply with `alembic upgrade head`. Downgrade with `alembic downgrade 0010_interview_configuration` only after confirming no invitation/consent data must be retained. The downgrade removes the new tables and consent extension fields; it does not alter earlier interview schemas.

PostgreSQL row-lock behavior, concurrent redemption, and migration downgrade must be verified against an isolated PostgreSQL database before production release. SQLite tests validate behavior and migration structure but are not proof of PostgreSQL concurrency semantics.

## Privacy and threat notes

- Candidate responses expose no internal IDs, resume content, evidence, scores, or other candidates.
- SameSite, HTTP-only cookies, origin checking, and CSRF tokens protect state-changing candidate requests.
- Raw tokens, session secrets, resumes, and consent request bodies must not be added to logs or analytics.
- Link forwarding remains possible; stronger identity proof (such as destination-bound OTP verification) is a future hardening option.
- Use HTTPS in production so candidate cookies are marked Secure by the environment setting.
