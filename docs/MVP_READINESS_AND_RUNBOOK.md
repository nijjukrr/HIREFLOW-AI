# HireFlow AI — Deployment Runbook, Pilot Guide & MVP Readiness (M15–M17)

## 1. Architecture & Docker Services
- **Backend (`api`):** FastAPI + SQLAlchemy 2 + Alembic (`0015_execution_audit`, 47 application tables) on port `8000`.
- **Worker (`worker`):** Celery 5 worker consuming Redis queues for resume parsing, Whisper CPU transcription, and background tasks.
- **Database (`db`):** PostgreSQL 17 (`postgres:17-alpine`, internal Docker network).
- **Broker (`redis`):** Redis 8 (`redis:8-alpine`, internal Docker network).
- **Frontend (`web`):** React + TypeScript + Vite served via Nginx on port `5173`.
- **Persistent Volumes:**
  - `hireflow-ai_postgres_data` (PostgreSQL data)
  - `hireflow-ai_redis_data` (Redis persistence)
  - `hireflow-ai_resume_data` (private resumes & audio assets)
  - `hireflow-ai_huggingface_cache` (cached local AI models)

## 2. AI Model & Provider Truth
- `BAAI/bge-small-en-v1.5`: Integrated; CPU inference supported.
- `openai/whisper-tiny`: Integrated; live CPU transcription verified in M13 (`assets=1, segments=1`).
- `sentence-transformers/all-MiniLM-L6-v2`: Adapter present; live inference not independently benchmarked.
- `google/flan-t5-small`: Not integrated.
- Google Gemini: SDK integrated, disabled by default (`GEMINI_ENABLED=false`); deterministic fallback active.
- **Responsible AI:** No auto-rejection, no hiring scores, no emotion/personality/honesty/accent inference; human review mandatory.

## 3. Deployment, Backup & Rollback Runbook (M16)
- **Build & Migrate:**
  ```powershell
  docker compose build api worker web migrate
  docker compose run --rm migrate
  docker compose up -d --no-deps api worker web
  ```
- **Health Checks:**
  - API: `GET /health` -> `{"status":"ok","service":"api"}`
  - Web: `HEAD http://localhost:5173` -> `200 OK`
  - Redis: `docker compose exec -T redis redis-cli ping` -> `PONG`
  - Worker: `docker compose exec -T worker celery -A backend.app.tasks.celery_app inspect ping` -> `pong`
- **Backup & Restore (Verified in M14):**
  - Backup: `docker compose exec -T db pg_dump -U hireflow -d hireflow -Fc > backup.dump`
  - Restore: `pg_restore -U hireflow -d hireflow --no-owner --no-privileges < backup.dump`
- **Rollback:**
  - Stop `api`/`worker`, restore pre-migration `.dump` if schema rollback is required, or run `alembic downgrade <target_rev>` against a verified backup. Never run `docker compose down -v`.

## 4. Email Delivery & Staging Prerequisites
- **Email Limitation:** Local development queues invitation notifications in `notification_outbox`; real email delivery is **not** active until an authorized SMTP provider is configured.
- **Locally Preparable Config:** `ENV=staging`, `APP_ORIGIN`, `DATABASE_URL`, `REDIS_URL`, `PRIVATE_STORAGE_ROOT`, `GEMINI_ENABLED=false`, backup cron/script, and Celery `inspect ping` health checks.
- **External Account / Credential Prerequisites:** Production-grade `JWT_SECRET_KEY`, domain & DNS records, HTTPS/TLS termination, authorized SMTP credentials (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`), and external uptime/error alerting.

## 5. First-Company Pilot Onboarding (M17)
1. Provision organization & recruiter admin account (`/register`).
2. Create job & weighted competency criteria (`/jobs`).
3. Upload candidate resumes & run evidence evaluation (`/candidates`, `/evaluations`).
4. Configure interview, generate/approve questions, mark session `ready`, and send candidate invitation (`/interviews`).
5. Candidate opens `#token=` link, reviews versioned consent notice, accepts consent, completes live interview & audio recording (`/join`).
6. Recruiter reviews Whisper transcript, answer evidence, and summary (`/interviews/:sessionId`).

## 6. Launch Recommendation
**Ready for controlled staging/pilot (2–10 companies)** once staging secrets, TLS, and authorized SMTP credentials are configured.
