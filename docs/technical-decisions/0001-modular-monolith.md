# ADR 0001: Modular monolith with asynchronous workers

**Status:** Accepted

Keep business modules in one FastAPI deployable and move long-running parsing/evaluation work to workers. This minimizes operational and transaction complexity, supports a clear portfolio narrative, and keeps authorization centralized. Module boundaries and versioned events preserve an extraction path if independent scaling becomes necessary. Rejected: five model-centric microservices, because they duplicate policy, increase failure modes, and do not match current scale.

