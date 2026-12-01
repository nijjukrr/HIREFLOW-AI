# Development roadmap

| Milestone | Deliverable | Dependencies |
|---|---|---|
| M0 Discovery | PRD, journeys, architecture, ERD, API, ADRs, security, evaluation plan, acceptance checks | Complete |
| M1 Foundation | Identity, organizations, RBAC, tenant isolation, job CRUD, migrations, API/web skeleton, logging, Docker/CI | Implemented; runtime verification recorded in README/reports |
| M2 Resume | Secure upload, parsing, profiles, evidence spans, versions, background retries, recruiter UI | Implemented; Redis/PostgreSQL/Docker deployment verification remains environment-dependent |
| M3 Evidence | Versioned criteria, retrieval, four-state findings, comparison, corrections | Implemented; production embedding and human-labeled benchmark remain deployment gates |
| M4 Skill gaps | Taxonomy, required/demonstrated/partial/unverified report, verification recommendations | M3 findings |
| M5 Interviews | Configuration/approval, invitation/consent, live voice, transcript, report, failure recovery | Real STT/TTS/LLM credentials, WebRTC/WebSocket |
| M6 Scheduling | Availability, time zones, idempotent conflict-safe booking, reminders, calendar adapters | OAuth credentials, transactional outbox |
| M7 Lab/Audit | Execution dashboard and reproducible benchmark lab with actual metrics | Versioned runs and licensed dataset |
| M8 Quality | Full test/security/performance suite, production images, deployment, operations, demo | All milestones |

Work is accepted in order. A milestone can be feature-flagged for development but cannot be presented as complete until its exit check in the PRD passes.

