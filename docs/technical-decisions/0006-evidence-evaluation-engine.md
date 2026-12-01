# ADR 0006: Deterministic evidence evaluation with bounded semantic retrieval

**Status:** Accepted — 1 December 2026

## Decision

Evaluate candidates against immutable, recruiter-authored criteria versions. Exact and explicitly configured related-term rules decide positive findings. A versioned embedding adapter retrieves additional context, but a semantic-only match is never proof and must return `requires_human_verification`. Every positive finding cites an immutable evidence snapshot. Missing evidence is unscored; a separate coverage measure prevents a superficially precise score from hiding unknowns.

Reviewer corrections append audit records and preserve both original and effective states. Candidate comparison presents criterion-level differences and never ranks or recommends candidates.

## Consequences

The production adapter targets `BAAI/bge-small-en-v1.5`; it is an optional dependency because it downloads a large model/runtime. MiniLM remains explicitly selectable for compatibility. A deterministic token-hash provider keeps CI stable when explicitly configured and is stored under a distinct model ID; it is never a silent production fallback. The production adapter remains an infrastructure dependency to install and benchmark. The rules are explainable but require disciplined recruiter-authored terms. Database storage increases because evidence snippets are snapshotted for historical traceability.
