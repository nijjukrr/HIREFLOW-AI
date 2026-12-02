# ADR 0007: Human-reviewed interview question providers

**Status:** Accepted

Interview preparation uses a domain-owned planner and replaceable providers. Deterministic rules
remain the default. Gemini is optional, disabled by default, receives only criterion metadata and
bounded evidence snippets, and cannot access the database, files, tenant context, or application
configuration. Provider output is parsed through a strict, extra-forbidden schema and every
criterion, evidence ID, and evidence state is checked against the authorized immutable snapshot.

Provider failures are visible. Deterministic fallback occurs only when a recruiter explicitly
requests it and is recorded with the requested provider, actual provider, and reason. Generated
questions always begin as proposed revisions and require human approval. The run records input and
output checksums, provider/model, schema and prompt versions, latency, usage when available, and
validation status. A Gemini input checksum provides idempotency but does not imply deterministic
model output.
