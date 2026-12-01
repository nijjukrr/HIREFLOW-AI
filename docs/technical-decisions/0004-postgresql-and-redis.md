# ADR 0004: PostgreSQL source of truth and Redis for ephemeral coordination

**Status:** Accepted

PostgreSQL owns relational state, tenant integrity, audit metadata, scheduling transactions, and vector retrieval only when measured need justifies pgvector. Redis carries queues, short-lived coordination, and rate limits; it is never the authoritative store for interviews or bookings. SQLite is limited to local tests and cannot validate PostgreSQL concurrency or row-level security.

