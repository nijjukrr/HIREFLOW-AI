# ADR 0005: Evidence-only resume extraction and private storage boundary

**Status:** Accepted

M2 stores source files behind a private storage interface using generated tenant/version keys and exposes only structured, authorized profile APIs. Local filesystem storage is the development adapter; an encrypted private object-store adapter can replace it without changing domain services.

The initial extractor is deterministic because it can be tested end to end without credentials and cannot invent unsupported qualifications. Every persisted field carries an exact snippet, source page or DOCX logical page, offsets, and uncertainty. Model-produced profiles may be added through the established provider boundary only when strict schema and evidence validation pass. Resume instructions are untrusted data and never control extraction behavior.

Celery/Redis owns production background dispatch. Processing state and attempts live in PostgreSQL, not Redis, so retries and failures remain auditable. Transient failures retry at most three times; malformed/encrypted/empty documents fail permanently without wasteful retries.
