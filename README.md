# HireFlow AI

### Recruitment intelligence you can explain

**Turn resumes and interviews into traceable evidence—without taking judgment away from recruiters.**

HireFlow AI gives recruiting teams one structured workspace to understand candidates, prepare better interviews and document decisions with confidence.

From resume upload to interview summary, every AI-assisted insight stays connected to its source. Recruiters can see what was demonstrated, what needs verification and what was simply **not evidenced**—then make the final call themselves.

> **AI assists. Evidence explains. Humans decide.**

## What recruiters get

| Recruiter need | HireFlow AI experience |
|---|---|
| Understand a candidate faster | Structured resume profiles with skills, experience, projects and source evidence |
| Prepare a relevant interview | Job criteria, resume evidence and skill gaps become recruiter-approved questions |
| Keep interviews consistent | Guided interview sessions with approved questions, progress and recovery |
| Review answers responsibly | Timestamped transcripts, direct evidence, related evidence and human verification |
| Create an accountable summary | Editable, versioned summaries with approval and stale-evidence warnings |
| Respect candidate choice | Explicit consent, revocation, redaction and preserved audit history |

## Why it stands out

- **Evidence, not black-box scores.** Findings link back to resume pages or interview timestamps.
- **Human review by design.** AI output remains advisory and cannot automatically reject a candidate.
- **Honest uncertainty.** Missing information is shown as “Not evidenced,” never as proof of missing ability.
- **Candidate-first privacy.** Invitation acceptance and processing consent are separate, explicit decisions.
- **One connected workflow.** Jobs, candidates, interviews, scheduling, evidence, summaries and audit history work together.
- **Built for accountability.** Revisions, approvals, consent events and automated executions remain traceable.

## The product journey

```text
Job criteria → Resume intelligence → Skill gaps → Interview preparation
     → Candidate consent → Structured interview → Transcript
     → Evidence review → Human-approved summary → Audit history
```

HireFlow AI is designed for internal recruiting teams and recruitment consultancies that want greater consistency and transparency without replacing professional judgment.

---

## Table of Contents

- [Overview](#overview)
- [What Recruiters Get](#what-recruiters-get)
- [Why It Stands Out](#why-it-stands-out)
- [The Product Journey](#the-product-journey)
- [Why HireFlow AI?](#why-hireflow-ai)
- [Core Features](#core-features)
- [How It Works](#how-it-works)
- [Platform Architecture](#platform-architecture)
- [Technology Stack](#technology-stack)
- [AI and Machine Learning](#ai-and-machine-learning)
- [Security and Privacy](#security-and-privacy)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Environment Configuration](#environment-configuration)
- [Running the Application](#running-the-application)
- [Testing and Quality Assurance](#testing-and-quality-assurance)
- [Demo Workflow](#demo-workflow)
- [Known Limitations](#known-limitations)
- [Future Roadmap](#future-roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

Recruiting teams often move between applicant records, resume notes, interview documents, transcripts and spreadsheets. Context gets lost, interview quality varies and it becomes difficult to explain how evidence shaped a decision.

HireFlow AI connects that work into one evidence-led journey:

1. Define what the role requires.
2. Upload and structure candidate information.
3. Compare available evidence with job criteria.
4. Prepare focused, recruiter-approved interview questions.
5. Capture candidate consent and conduct a structured interview.
6. Review transcripts and evidence with human oversight.
7. Approve a traceable interview summary.
8. Preserve the history needed for accountability.

The result is not an automated hiring decision. It is a clearer, more consistent foundation for a human one.

## Why HireFlow AI?

HireFlow AI is built around five principles:

| Principle | Description |
|---|---|
| Explainability | Insights should be traceable to supporting evidence. |
| Human oversight | AI does not independently make hiring decisions. |
| Candidate privacy | Consent and data protection are integral to interview workflows. |
| Transparency | Missing evidence is not interpreted as missing capability. |
| Accountability | Important actions and automated executions are auditable. |

The platform is designed for organizations seeking a more consistent and transparent recruitment process while keeping recruiters accountable for the final decision.

---

## Core Features

### 1. Recruitment and Candidate Management

- Organization-scoped recruitment workspaces.
- Job creation and management.
- Structured job evaluation criteria.
- Candidate profile management.
- Resume upload and processing.
- Evidence extraction and candidate information management.
- Candidate-specific recruitment workflows.

### 2. Skill Gap Intelligence

HireFlow AI provides evidence-based skill-gap insights by connecting candidate evidence with job requirements.

Capabilities include:

- Job criteria and candidate evidence comparison.
- Skill-gap identification.
- Supporting evidence visibility.
- Human review workflows.
- Stale-result detection.
- Traceable evaluation information.

A missing evidence result is explicitly treated as **Not evidenced**, rather than proof that a candidate lacks the skill.

### 3. Interview Management

Recruiters can configure interviews using:

- Technical interviews.
- Behavioral interviews.
- Competency-based interviews.
- Mixed interview formats.
- Configurable difficulty levels.
- Selected competency scopes.
- Follow-up question limits.

The platform supports deterministic and AI-assisted interview question generation, question revisions and approval workflows.

### 4. Candidate Invitations and Consent

The candidate invitation workflow supports:

- Secure invitation tokens.
- Invitation expiry and revocation.
- Token replay protection.
- Candidate session authentication.
- Explicit consent acceptance and decline.
- Consent revocation.
- Versioned consent notices.
- Auditable consent decisions.

Invitation and consent decisions are maintained as distinct workflow events.

### 5. Live Interview Orchestration

The interview orchestration system provides:

- Persistent interview runs.
- Approved question snapshots.
- Ordered question progression.
- Question activation and completion.
- Question skipping.
- Recovery from interrupted interview steps.
- Server-side progression validation.
- Candidate-specific interview access.

The system preserves interview progression and recovery information.

### 6. Audio Processing and AI Transcription

HireFlow AI supports WAV-based interview audio processing.

Features include:

- Browser audio recording workflow.
- WAV upload.
- Private audio storage.
- Duplicate upload detection.
- Asynchronous transcription processing.
- Whisper-based transcription.
- Transcript segments and revisions.
- Transcript editing and approval.
- Transcript-to-question linking.

The synthetic WAV upload and Whisper processing pipeline have been verified.

Physical microphone capture should be independently tested in the target browser and device environment.

### 7. Answer Evidence Intelligence

The platform analyzes approved interview transcript segments and connects them to interview questions and evaluation criteria.

Capabilities include:

- Direct evidence identification.
- Related evidence identification.
- Semantic retrieval signals.
- Negation and contradiction handling.
- Human verification requirements.
- Evidence review workflows.
- Traceable findings.
- Consent-aware redaction.

Semantic similarity is used as a retrieval signal, not as a validated measure of candidate competency.

### 8. Interview Summaries and Assessment Intelligence

HireFlow AI supports structured interview summaries with:

- Evidence-linked summaries.
- Summary revisions.
- Human editing.
- Approval workflows.
- Stale summary warnings.
- Revision history.
- Consent-aware redaction.

Interview completion and summary approval are separate workflow states.

### 9. Scheduling Intelligence

Scheduling functionality includes:

- Recruiter availability management.
- Candidate-visible interview slots.
- Booking confirmation.
- Rescheduling.
- Cancellation.
- Interview completion.
- Reminder workflows.
- Time-zone-aware scheduling.
- Idempotent booking operations.
- Notification outbox integration.

UTC is used for persisted scheduling timestamps, with IANA time-zone handling for display and scheduling operations.

### 10. Evaluation Lab

The Evaluation Lab provides a structured environment for recording and reviewing evaluation experiments.

Capabilities include:

- Persistent evaluation experiments.
- Evaluation run history.
- Dataset metadata and checksums.
- Configuration tracking.
- Performance metrics.
- Execution latency.
- Artifact tracking.
- Failure persistence.
- Organization-scoped access.

Synthetic evaluation results are intended for controlled testing and reproducibility, not as proof of production hiring accuracy.

### 11. Execution Audit

The Execution Audit interface provides visibility into supported automated execution activity.

It includes:

- Execution history.
- Execution summaries.
- Execution details.
- Organization-scoped access.
- Pagination.
- Sensitive information redaction.
- Failure visibility.

Specialized business audit histories remain authoritative for workflows that are not fully projected into the common execution index.

---

## How It Works

The HireFlow AI workflow follows a structured recruitment lifecycle.

```mermaid
flowchart TD
    A[Organization Setup] --> B[Create Job]
    B --> C[Define Evaluation Criteria]
    C --> D[Add Candidate]
    D --> E[Upload and Process Resume]
    E --> F[Skill Gap Intelligence]
    F --> G[Configure Interview]
    G --> H[Generate and Approve Questions]
    H --> I[Send Candidate Invitation]
    I --> J[Candidate Consent]
    J --> K[Live Interview]
    K --> L[Audio Upload]
    L --> M[Whisper Transcription]
    M --> N[Transcript Review]
    N --> O[Answer Evidence Analysis]
    O --> P[Human Evidence Review]
    P --> Q[Generate Interview Summary]
    Q --> R[Human Summary Approval]
    R --> S[Audit and History]
```

### Consent revocation workflow

Candidate privacy is enforced throughout the interview lifecycle.

```mermaid
flowchart TD
    A[Candidate Grants Consent] --> B[Interview Processing]
    B --> C[Audio and Transcript]
    C --> D[Evidence and Summary]
    D --> E{Consent Revoked?}
    E -->|No| F[Continue Permitted Workflow]
    E -->|Yes| G[Stop Further Processing]
    G --> H[Purge Audio]
    H --> I[Redact Transcript Revisions]
    I --> J[Redact Evidence Findings]
    J --> K[Redact Summary History]
    K --> L[Preserve Consent and Audit History]
```

---

## Platform Architecture

HireFlow AI uses a containerized application architecture.

```mermaid
flowchart TB
    U[Recruiter / Candidate Browser]

    subgraph FRONTEND
        F[React Frontend]
        N[Nginx]
    end

    subgraph BACKEND
        A[FastAPI Application]
        C[Celery Worker]
    end

    subgraph DATA
        P[(PostgreSQL)]
        R[(Redis)]
        S[Private Resume and Audio Storage]
    end

    subgraph AI
        E[Embedding Models]
        W[Whisper Transcription]
        G[Optional Gemini Provider]
    end

    U --> N
    N --> F
    F --> A
    A --> P
    A --> R
    A --> S
    A --> C
    C --> R
    C --> P
    C --> S
    C --> W
    A --> E
    A -. Optional .-> G
```

### Architecture components

| Component | Responsibility |
|---|---|
| React frontend | Recruiter and candidate interfaces |
| Nginx | Frontend serving and reverse proxy |
| FastAPI | Application APIs and business logic |
| PostgreSQL | Persistent application data |
| Redis | Queue and supporting coordination |
| Celery | Asynchronous background processing |
| Private storage | Resume and interview audio files |
| AI services | Embedding, transcription and optional LLM processing |

The application uses organization-scoped data access and role-based permissions across supported workflows.

---

## Technology Stack

| Category | Technology |
|---|---|
| Frontend | React |
| Language | TypeScript |
| Build tool | Vite |
| Styling | Tailwind CSS |
| Backend | Python |
| API framework | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Background processing | Celery |
| Queue and coordination | Redis |
| Containers | Docker |
| Reverse proxy | Nginx |
| Embeddings | BAAI BGE Small, optional MiniLM adapter |
| Speech transcription | OpenAI Whisper Tiny |
| Optional LLM provider | Google Gemini |

---

## AI and Machine Learning

HireFlow AI uses specialized AI components for retrieval and transcription.

### Embedding models

**BAAI/bge-small-en-v1.5**

Used for semantic embedding and evidence retrieval.

**sentence-transformers/all-MiniLM-L6-v2**

An available model adapter for embedding comparison and evaluation workflows. Live inference must be verified in the target environment before claiming it is operational.

### Speech recognition

**openai/whisper-tiny**

Used for interview audio transcription.

The application processes supported WAV audio through an asynchronous transcription workflow.

### Optional LLM integration

**Google Gemini**

A provider-neutral integration is available for AI-assisted question generation and related supported workflows.

Gemini is disabled by default and requires valid configuration before live generation can be used.

### Responsible AI principles

HireFlow AI does not use AI to infer:

- Personality.
- Honesty.
- Emotion.
- Gaze or facial behavior.
- Intelligence.
- Confidence.
- Accent-based capability.
- Protected characteristics.

AI-generated insights are intended to support human review, not replace it.

---

## Security and Privacy

Security and privacy are foundational to HireFlow AI.

### Application security

- Organization-scoped data access.
- Role-based authorization.
- Candidate-specific authenticated sessions.
- Invitation expiry and revocation.
- Token replay protection.
- CSRF and origin validation.
- Secure cookie handling.
- Request identification and audit events.
- Sensitive data redaction.

### Data protection

- Private resume and audio storage.
- Explicit candidate consent.
- Consent revocation enforcement.
- Audio purge on revocation.
- Transcript revision redaction.
- Evidence finding redaction.
- Summary history redaction.
- Preservation of consent and audit history.

### Human oversight

- AI-generated findings are reviewable.
- Interview summaries require human approval.
- Evidence can be marked for human verification.
- Missing evidence is not automatically treated as a negative evaluation.
- Hiring decisions remain with authorized human decision-makers.

---

## Project Structure

The repository is organized into frontend, backend, infrastructure, tests and documentation.

```text
HIREFLOW-AI/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── services/
│   │   ├── tasks.py
│   │   ├── invitations/
│   │   ├── evaluations/
│   │   └── ...
│   │
│   ├── tests/
│   ├── alembic/
│   ├── Dockerfile
│   └── ...
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── ...
│   │
│   ├── public/
│   ├── package.json
│   └── ...
│
├── docs/
│   ├── DEMO_READINESS_REPORT.md
│   ├── INTERVIEW_WORKFLOW_LIVE_DEMO.md
│   ├── INTERVIEW_WORKFLOW_USER_GUIDE.md
│   ├── INTERVIEW_WORKFLOW_TEST_RESULTS.md
│   ├── MVP_READINESS_AND_RUNBOOK.md
│   ├── PILOT_ONBOARDING_GUIDE.md
│   ├── KNOWN_LIMITATIONS.md
│   └── ...
│
├── ops/
│   └── ...
│
├── compose.yaml
├── compose.production.yaml
├── Caddyfile.example
├── .env.example
└── README.md
```

The tree is representative. Refer to the repository for the complete current directory structure.

---

## Getting Started

### Prerequisites

Install the following:

- Git
- Docker Desktop
- Docker Compose v2
- Windows 11, Linux or macOS
- Adequate memory and disk resources for containerized services

Docker Desktop must be running with its Linux engine enabled.

### 1. Clone the repository

```bash
git clone https://github.com/nijjukrr/HIREFLOW-AI.git

cd HIREFLOW-AI
```

### 2. Configure environment variables

Create a local environment file using the repository template.

PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Review every required variable before starting services.

Use strong, unique secrets. Never commit `.env` files or production credentials.

### 3. Start the application

```bash
docker compose up -d --build
```

This command builds and starts services defined in the Compose configuration.

For an existing environment, review the current containers and volumes before using any startup or rebuild command.

### 4. Apply database migrations

For a new, isolated development environment:

```bash
docker compose run --rm migrate
```

This runs the configured Alembic migration process.

**Important:** Do not run migrations against an existing database or production environment without reviewing the migration plan, backup and explicit authorization.

### 5. Check service status

```bash
docker compose ps
```

Inspect logs:

```bash
docker compose logs -f api
```

Other service logs:

```bash
docker compose logs -f worker
docker compose logs -f web
docker compose logs -f db
docker compose logs -f redis
```

### 6. Access the application

The development configuration uses these default local ports:

| Service | Address |
|---|---|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| API health | http://localhost:8000/health |
| API readiness | http://localhost:8000/health/ready |

The actual ports depend on the active Compose configuration.

---

## Environment Configuration

The environment configuration controls application behavior and external integrations.

Important configuration areas include:

| Area | Purpose |
|---|---|
| Application settings | Runtime environment and application behavior |
| Database | PostgreSQL connection |
| Redis | Queue and coordination connection |
| Authentication | JWT and session security |
| Storage | Private resume and audio storage |
| AI providers | Embedding, transcription and optional Gemini |
| Email | Optional SMTP notification delivery |
| CORS and trusted hosts | Allowed frontend origins and hosts |
| Database pooling | Connection pool sizing |

Use `.env.example` as the source of truth for exact variable names and required values.

Do not publish real credentials in documentation, screenshots or source control.

---

## Testing and Quality Assurance

HireFlow AI includes backend tests, frontend tests, production build validation and browser-based workflow checks.

### Backend

```bash
ruff check backend
```

Run the backend test suite using the repository's configured test environment:

```bash
pytest backend/tests -q
```

### Frontend

```bash
cd frontend

npm install

npm test

npm run build
```

### Browser testing

Use the configured Playwright test suite to verify critical recruiter and candidate workflows.

Recommended verification areas:

- Authentication and organization isolation.
- Job and criteria management.
- Candidate resume processing.
- Skill-gap intelligence.
- Interview creation.
- Question approval.
- Candidate invitations.
- Consent management.
- Interview progression.
- Transcription.
- Evidence review.
- Summary approval.
- Consent revocation.
- Scheduling.
- Evaluation Lab.
- Execution Audit.

### Reported verification results

The latest reported project verification included:

| Check | Reported result |
|---|---|
| Ruff | Passed |
| Focused backend tests | 29 passed |
| Frontend tests | 40 passed |
| Production build | Passed |
| Interview creation | Passed |
| Candidate workflow | Passed |
| Whisper transcription | Passed |
| Evidence review | Passed |
| Summary approval | Passed |
| Consent revocation and redaction | Passed |

These are reported results from the completed demonstration, not a guarantee that every environment will produce identical results.

---

## Demo Workflow

A complete synthetic interview demonstration can follow this sequence:

1. Log in as a recruiter.
2. Create an organization job.
3. Define evaluation criteria.
4. Add a synthetic candidate.
5. Upload a synthetic resume.
6. Review candidate skill-gap insights.
7. Configure an interview.
8. Generate and approve interview questions.
9. Create a candidate invitation.
10. Open the candidate invitation.
11. Review and accept consent.
12. Start the interview.
13. Progress through questions and demonstrate skipping.
14. Upload a synthetic WAV recording.
15. Process the recording using Whisper.
16. Review and approve the transcript.
17. Link transcript segments to interview questions.
18. Analyze answer evidence.
19. Complete human evidence review.
20. Generate and approve the interview summary.
21. Demonstrate consent revocation on the intended synthetic session.
22. Verify audio purge and redaction of transcript, evidence and summary content.
23. Inspect preserved consent and audit history.

Use synthetic data for demonstrations.

The physical microphone workflow requires separate manual verification on a real browser and device.

---

## Known Limitations

The following points should be considered when deploying or demonstrating HireFlow AI:

1. Google Gemini is disabled by default and requires provider credentials and configuration.
2. Live inference for every supported embedding adapter must be verified independently.
3. Physical microphone recording should be tested manually in the intended browser environment.
4. SMTP delivery requires a configured and authorized email provider.
5. Queued notifications do not imply that an email has actually been delivered.
6. Docker Desktop stability should be monitored in local development environments where engine shutdowns have occurred.
7. Synthetic evaluation metrics do not establish real-world recruitment accuracy or fairness.
8. Production deployment requires HTTPS, production secrets, external monitoring, backup verification and operational readiness checks.
9. The development environment must not be used as a substitute for a properly secured production environment.

See `docs/KNOWN_LIMITATIONS.md` and the operational runbooks for additional details.

---

## Future Roadmap

Potential future improvements include:

- Production staging and deployment automation.
- Expanded email delivery monitoring.
- Stronger operational observability.
- Automated backup verification and restore drills.
- Expanded multi-organization administration.
- Additional embedding model benchmarking.
- Improved candidate experience and accessibility.
- Manual microphone verification across supported browsers.
- Controlled design-partner pilot feedback.
- Internationalization and broader regional support.

Development priorities should remain focused on reliability, explainability, privacy and recruiter usability.

---

## Contributing

Contributions are welcome.

Before contributing:

1. Review the existing architecture.
2. Follow the established code conventions.
3. Add tests for new behavior.
4. Preserve organization-level isolation.
5. Respect consent and data redaction rules.
6. Avoid introducing unverified AI claims.
7. Update relevant documentation.

For significant changes, discuss the proposed approach before implementation.

---

## License

The project's license should be specified by the repository owner.

Until a license is added to the repository, all rights are reserved by default. Do not assume that the project is open-source or that its code may be redistributed commercially.

---

## Project Vision

HireFlow AI is built around a simple belief:

**Recruitment intelligence should make hiring more explainable, not less human.**

By connecting candidate information, interview conversations and traceable evidence, HireFlow AI aims to help recruiters make more structured and accountable decisions while respecting candidate privacy and human judgment.

---

**HireFlow AI**

*Evidence-led recruitment. Human-reviewed insights. Candidate-first interviews.*

