# System architecture

## Decision

Use a modular monolith with an asynchronous worker boundary. FastAPI owns authorization and business rules; functional modules share versioned domain contracts, PostgreSQL transactions, an audit writer, and replaceable providers. This is easier to reason about and demonstrate than premature microservices while retaining extraction, evaluation, interview, and scheduling boundaries that can be separated later.

```mermaid
flowchart LR
  Browser[React recruiter/candidate clients] --> API[FastAPI modular monolith]
  API --> Auth[Identity, organizations, RBAC]
  API --> Jobs[Jobs and criteria]
  API --> Resume[Resume intelligence]
  API --> Evidence[Evidence and skill gaps]
  API --> Interview[Interview orchestration]
  API --> Schedule[Scheduling]
  Resume --> Queue[(Redis queue)]
  Evidence --> Queue
  Interview --> Voice[STT / LLM / TTS adapters]
  Schedule --> Calendar[Calendar adapters]
  Queue --> Worker[Python workers]
  API --> DB[(PostgreSQL)]
  Worker --> DB
  API --> Object[(Private object storage)]
  Worker --> Object
  API --> Audit[Append-only audit and execution records]
```

## Backend modules

- `identity`: users, organizations, memberships, roles, invitations, retention policy.
- `jobs`: vacancies, requirements, criteria, weights, and criteria versions.
- `resumes`: upload validation, documents, extraction runs, profiles, evidence spans, versions.
- `evaluations`: retrieval, deterministic criteria evaluation, four-state findings, comparisons, corrections.
- `skills`: normalized taxonomy, equivalence/proficiency rules, gaps, and assessment suggestions.
- `interviews`: configuration, approval, questions, turns, transcripts, reports, feedback, bounded real-time state machine.
- `scheduling`: availability, bookings, conflicts, time zones, reminders, calendar outbox.
- `ai_runtime`: provider interfaces, prompt registry, schema validation, timeouts, budgets, retry policy, injection defenses.
- `observability`: workflow/task execution, provider/model/prompt/criteria versions, validation, usage, latency, cost, error, and audit records.

### M3 implementation

The `evaluations` module now contains four explicit boundaries: immutable criteria versioning, a replaceable embedding provider, tenant/resume-scoped evidence retrieval, and deterministic assessment rules. API responses expose the criteria checksum plus engine and embedding versions. An evaluation snapshots citations and stores original findings; recruiter reviews append effective-state corrections. Semantic retrieval is subordinate to deterministic rules and cannot independently establish a qualification.

#### M3.1 embedding providers

`BAAI/bge-small-en-v1.5` is the default 384-dimensional semantic provider. Criteria use the exact BGE query instruction while evidence spans are embedded without that instruction. `sentence-transformers/all-MiniLM-L6-v2` remains selectable for compatibility, and the deterministic hash provider is reserved for explicit offline/test configuration. All transformer models load lazily on CPU by default and are cached per process and configuration.

Evaluations persist the embedding model identifier, but HireFlow currently computes retrieval vectors on demand and does not persist an embedding index. Changing providers therefore requires no database migration or stored-vector regeneration today. Any future persisted index must be partitioned/versioned by provider and model and regenerated when either changes.

### M2 implementation

`POST /candidates/resumes` validates a bounded in-memory upload before it receives a private opaque storage key. The API commits candidate/document/version metadata and a queued event, then dispatches a Celery task. API and worker share the same non-public storage mount. The worker transitions `queued -> processing -> completed|failed`, records every attempt, retries transient failures with bounded exponential delay, and validates the resulting profile against a strict Pydantic schema before persistence. Permanent parser/schema failures do not retry.

The first extractor is deterministic and evidence-only. It recognizes explicit contact and section data, never calls tools or executes resume instructions, and persists no claim without an exact source snippet and page/logical-page reference. The provider boundary remains ready for a structured Gemini adapter, but an unconfigured external model is not required or represented as verified.

Modules call application services rather than another module's database tables directly. Provider outputs become untrusted DTOs, are schema-validated, and pass deterministic policy checks before persistence.

## Data flow: evidence evaluation

1. Immutable resume text and page spans are extracted in a background job.
2. Structured profile candidates are schema-validated and linked to source spans with confidence/uncertainty.
3. Criteria version and embedding/retrieval versions are frozen for a run.
4. Retrieval returns candidate spans; deterministic rules and a structured model classification produce a provisional state.
5. A validator rejects unsupported claims, checks citations, and converts ambiguous cases to `requires_human_verification`.
6. The recruiter sees evidence, method, versions, uncertainty, and can correct the finding without overwriting the original.

## Real-time interview state machine

`configured -> approved -> invited -> consented -> ready -> live <-> paused -> ended -> processing -> reviewed`.

WebRTC carries low-latency media where the selected provider supports it; WebSocket carries authenticated control events, partial/final transcripts, timers, and status. The server remains authoritative for approved questions, elapsed time, transition validity, and audit events. Follow-ups must reference an approved competency and pass a scope guard. Reconnection uses a session sequence number and resumable turn cursor. Raw media is discarded unless tenant policy plus explicit consent enables retention.

## Deployment topology

The initial deployment uses a web container, API container, worker container, PostgreSQL, Redis, and private S3-compatible storage behind TLS. Production separates migration jobs, runs containers as non-root, uses managed secrets, encrypts storage, applies backups/PITR, and restricts network paths. OpenTelemetry-compatible traces and structured logs feed a monitoring platform; sensitive content is redacted at source.

## Scaling path

Scale stateless API and worker replicas first. Partition task queues by latency class. Add PgBouncer and object CDN only when measurements justify them. Extract interview media orchestration or document processing into services only when independent scaling, failure isolation, or team ownership provides a demonstrated advantage.

