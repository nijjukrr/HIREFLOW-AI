# ADR 0006: Deterministic evidence evaluation with bounded semantic retrieval

**Status:** Accepted — 1 December 2026

## Decision

Evaluate candidates against immutable, recruiter-authored criteria versions. Exact and explicitly configured related-term rules decide positive findings. A versioned embedding adapter retrieves additional context, but a semantic-only match is never proof and must return `requires_human_verification`. Every positive finding cites an immutable evidence snapshot. Missing evidence is unscored; a separate coverage measure prevents a superficially precise score from hiding unknowns.

Reviewer corrections append audit records and preserve both original and effective states. Candidate comparison presents criterion-level differences and never ranks or recommends candidates.

## Consequences

The production adapter targets `sentence-transformers/all-MiniLM-L6-v2`; it is an optional dependency because it downloads a large model/runtime. A deterministic token-hash fallback keeps CI stable and is stored under a distinct model ID. The production adapter remains an infrastructure dependency to install and benchmark, and the fallback is not a production semantic model. The rules are explainable but require disciplined recruiter-authored terms. Database storage increases because evidence snippets are snapshotted for historical traceability.
