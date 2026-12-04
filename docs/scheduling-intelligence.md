# M8 Scheduling Intelligence

M8 reuses interview sessions, invitation-scoped candidate access, organization tenancy, recruiter RBAC, request audit identifiers, and the provider-neutral notification outbox.

## Persistence and integrity

- `interview_availability_slots` stores UTC instants plus the selected IANA time-zone identifier.
- `interview_bookings` preserves confirmed, rescheduled, cancelled, and completed records instead of overwriting history.
- `interview_booking_events` records actors, request identifiers, safe details, and hashed idempotency keys.
- Partial unique indexes prevent more than one active booking for either a slot or an interview session. Service transactions also lock the session, slot, and current booking on PostgreSQL.
- Migration `0013_scheduling` is reversible and follows `0012_live_orchestration`.

## Access and notifications

Recruiter endpoints are organization-scoped and require owner, admin, or recruiter role for mutations. Candidate endpoints reuse the HttpOnly invitation session, CSRF validation, invitation acceptance, expiry, and revocation checks. Booking confirmation never grants recording consent.

Confirmation, rescheduling, cancellation, and reminder operations enqueue `NotificationOutbox` records. A queued record is not evidence of email delivery; no provider is added by M8.

## Verification limitations

SQLite tests cover authorization, idempotency, history, time-zone validation, queued notifications, and the same uniqueness predicates used in local tests. PostgreSQL `FOR UPDATE` and concurrent transaction behavior require the guarded Docker/PostgreSQL suite. The migration must not be applied to an existing environment without separate approval.
