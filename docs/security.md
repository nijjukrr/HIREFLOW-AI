# Security and privacy threat model

## Assets and trust boundaries

Sensitive assets include identity data, resumes, candidate answers, transcripts, evaluation findings, invitations, provider credentials, and audit history. Trust boundaries exist at browsers, upload parsing, model/provider calls, calendar callbacks, object storage, workers, and organization boundaries. Uploaded text and candidate speech are untrusted instructions, never system policy.

## Priority threats and controls

| Threat | Controls | Verification |
|---|---|---|
| Cross-tenant object access | Tenant context from validated membership; tenant predicates on every query; opaque IDs; planned PostgreSQL RLS | Tenant isolation API/integration tests |
| Broken role authorization | Central role dependencies; default deny; server-owned state transitions | Role matrix tests |
| Malicious PDF/DOCX | MIME and signature checks, size/page limits, isolated parser worker, malware scan, no macros, time/memory limits | Polyglot, corrupt, bomb, traversal fixtures |
| Resume prompt injection | Delimit untrusted content, minimal context, tool-free extraction, strict output schema, evidence validator, scope policy | Injection corpus and unsupported-claim tests |
| Token theft/replay | TLS, short token lifetime, secure browser storage transition before production, invite hashing/expiry/single use, rotation | Auth and invitation tests |
| Scheduling race/replay | Authorization before command, database transaction and overlap constraint, idempotency key, outbox | Concurrent booking tests |
| Sensitive logs/telemetry | Structured allowlist, content redaction, no tokens/prompts/resume text, restricted dashboards | Log scanner tests |
| Provider leakage/retention | Data-minimizing adapters, provider DPAs/settings, tenant allowlist, deletion workflow | Contract review and deletion drills |
| Voice scope drift | Approved-question state machine, competency-bound follow-up guard, turn/time budgets, emergency stop | Adversarial and long-session E2E tests |
| Dependency/supply chain | Lockfiles, automated dependency review, image/SBOM scanning, signed releases | CI gates |

## M2 upload controls

PDF/DOCX uploads use a byte limit before persistence, safe basename enforcement, extension/content-type/signature agreement, DOCX required-entry checks, macro rejection, archive entry and expanded-size limits, PDF encryption/page limits, and parser error normalization. Storage uses generated organization/version keys and restrictive file permissions where supported. No source filename participates in a path, and no download/public static route exists. The current local storage adapter is a production boundary, not public object storage; malware scanning and parser process isolation remain deployment hardening gates before accepting real applicant files.

Resume text is never used as an instruction. The deterministic extractor excludes instruction-like lines from claims and records a safety flag. A future model adapter must preserve strict schemas, minimal context, tool-free execution, delimiter policy, evidence validation, timeouts, and provider retention controls.

## M3 evaluation controls

Job criteria are organization-scoped and versioned; mutations clone rather than overwrite prior policy. The API rejects criteria that request protected-trait, emotion, personality, honesty, face, body, or voice inference. Retrieval operates only over the current tenant and bound resume version, and excludes instruction-like spans before scoring. Deterministic rules decide findings. Semantic retrieval can only flag material for human verification and cannot demonstrate a qualification. Missing evidence is unscored and cannot lower the evidenced-only score; coverage is displayed separately. Corrections are append-only and retain the original result, reviewer identity, comment, and timestamp. Comparison is criterion-level and returns no rank or hiring recommendation.

## Authentication notes

M1 uses Argon2 password hashing and signed short-lived bearer tokens. Production readiness additionally requires refresh-token rotation in secure HttpOnly cookies, email verification, password reset, MFA for owners, rate limiting, breached-password checks, session revocation, and secret rotation. The development default secret must never be used outside local development.

## Privacy lifecycle

Collect the minimum needed, display a clear AI/audio notice, record consent versions, default raw media retention to off, separate operational and benchmark datasets, and support access/export/delete requests. Deletion traverses source files, derived profiles, embeddings, transcripts, reports, caches, backups according to documented retention windows, and provider copies. Audit records retain minimal pseudonymous references where law permits.

## Responsible AI prohibitions

No emotion, personality, honesty, eye-contact, facial movement, voice-characteristic, body-movement, or protected-trait inference. No automated rejection or final hiring decision. Camera access is limited to optional connection diagnostics and is never recorded for evaluation.

