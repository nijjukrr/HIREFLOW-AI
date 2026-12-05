# HireFlow AI MVP Readiness and Runbook

## Current classification

**DEVELOPMENT READY.** Local code, automated tests and the core synthetic runtime workflow are satisfactory. The product is not yet pilot-deployed: production TLS, secrets, SMTP, monitoring and off-host backups remain external, and current containers predate some uncommitted M18 changes.

## Architecture

- React/TypeScript frontend served by Nginx.
- FastAPI/SQLAlchemy API and Celery worker.
- PostgreSQL 17 at Alembic `0015_execution_audit` (48 public tables including `alembic_version`).
- Redis 8 broker/persistence.
- Private resume/audio storage and persistent Hugging Face cache.
- Caddy production overlay exposing only 80/443; data services remain private.

## Development startup

```powershell
docker compose -f compose.yaml build api worker web migrate
docker compose -f compose.yaml run --rm migrate
docker compose -f compose.yaml up -d
```

Never use `docker compose down -v`. Back up first and obtain explicit approval before migrations against an existing database.

## Health checks

```powershell
Invoke-WebRequest http://localhost:8000/health
Invoke-WebRequest http://localhost:8000/health/live
Invoke-WebRequest http://localhost:8000/health/ready
Invoke-WebRequest http://localhost:5173
docker exec hireflow-ai-redis-1 redis-cli PING
docker exec hireflow-ai-worker-1 celery -A backend.app.tasks.celery_app inspect ping
```

The current running API image exposes `/health` only. Rebuild/redeploy is required before the new liveness/readiness routes become runtime-visible.

## Migration procedure

1. Confirm a verified backup and rollback image.
2. Validate the migration image against a disposable PostgreSQL 17 instance.
3. Run the one-shot `migrate` service once.
4. Confirm `alembic current` before starting API and worker.
5. Never run migrations independently in both application containers.

## Backup and restore

- `ops/postgres-backup.sh` creates a restrictive, atomic custom-format archive and validates it with `pg_restore --list`.
- Retention defaults to 14 days while preserving at least three archives.
- Restore only to a new database first; compare Alembic revision, schema and important counts.
- Store encrypted copies off host and test restores periodically.
- The 2026-12-04 isolated drill upgraded 0001–0015, downgraded/re-upgraded 0015, and restored a 48-table archive with matching revision.

## Rollback

1. Stop only affected application services.
2. Preserve logs and current data.
3. Roll back to a known image; restore into a separate database before any production replacement.
4. Use Alembic downgrade only where the migration documents safe reversibility.
5. Never delete named volumes as a rollback method.

## AI/provider truth

- `BAAI/bge-small-en-v1.5`: integrated; local CPU retrieval executed during runtime evaluation.
- `openai/whisper-tiny`: integrated; local CPU transcription completed from synthetic WAV.
- `sentence-transformers/all-MiniLM-L6-v2`: adapter exists; live inference not confirmed.
- Gemini: provider/SDK exists, disabled by default; no paid live call verified.
- FLAN-T5: not integrated.

Human review is mandatory. Missing evidence is not proof of missing skill. The application must not infer personality, emotion, honesty, protected traits or a final hiring decision.

## Email

SMTP is disabled by default. Invitations are placed in the notification outbox and expose a development link only to authorized recruiters. Configure an approved sender, credentials, TLS behavior and monitoring in staging; test with synthetic addresses before any candidate delivery.

## Recovery checks

- PostgreSQL: confirm health and `SELECT version_num FROM alembic_version`.
- Redis: confirm `PONG`; inspect queue backlog without deleting keys.
- Worker: confirm inspect `pong`, failure behavior and bounded retries.
- Storage: verify restrictive ownership and shared API/worker mounts.
- Models: verify cache mount before allowing downloads.

## References

- [Runtime acceptance](M18_11_RUNTIME_ACCEPTANCE_REPORT.md)
- [Backup and recovery](backup-disaster-recovery.md)
- [Pilot onboarding](PILOT_ONBOARDING_GUIDE.md)
- [Known limitations](KNOWN_LIMITATIONS.md)
- [Staging DNS/TLS](staging-domain-tls.md)
