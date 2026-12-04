# Execution audit architecture

M10 adds a common, organization-scoped execution index without replacing workflow-specific audit history. A workflow execution represents observed automated work; its immutable timeline events describe transitions and attempts. Human review and approval records remain their existing business audit records and are not mislabeled as automated executions.

The common record stores workflow identity, safe related identifiers, actor type, validated request/task correlation ID, status, timestamps, duration, retry count, optional parent execution, failure category, sanitized error summary, and provider/model provenance. Raw resumes, audio, transcripts, prompts, credentials, tokens, and arbitrary nested payloads are rejected or redacted by the instrumentation helper.

Current common instrumentation covers Evaluation Lab runs and non-eager Celery resume-processing attempts. Existing authoritative histories remain available for resume processing, interview audio/transcription, invitations, scheduling, notifications, question generation, answer evidence, summaries, and human reviews, but those workflows are not yet all projected into the common dashboard. No historical execution rows are fabricated or backfilled.

`GET /api/v1/execution-audit` supports bounded pagination, workflow/status filters, validated date ranges, and exact execution/correlation-ID search. Summary and detail endpoints are tenant-scoped. Migration `0015_execution_audit` is reversible and must not be applied to an existing PostgreSQL environment without approval.

The dashboard is operational visibility, not a hiring-decision interface. Default retention remains the existing database retention policy; M10 performs no deletion.
