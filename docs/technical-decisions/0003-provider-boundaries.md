# ADR 0003: Replaceable AI, speech, and calendar providers

**Status:** Accepted

Application ports define structured LLM generation, embeddings, STT, TTS, object storage, and calendar operations. Adapters expose provider/model/version and normalized usage/error metadata. Domain services remain provider-neutral and apply validation, authorization, timeouts, retries, budgets, and idempotency outside adapters. Gemini is the initial language provider, but no domain model imports its SDK.

