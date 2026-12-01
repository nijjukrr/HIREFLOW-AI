# Deployment

The Compose file is a development topology. A production deployment should use managed PostgreSQL/Redis/object storage, a one-shot migration job, separate API and worker autoscaling, TLS at the edge, restricted egress, managed secrets, encrypted backups/PITR, health checks, and centralized redacted logs/traces.

## Development Compose

```bash
copy .env.example .env
docker compose up --build
```

Services expose the web app on 5173 and API on 8000. PostgreSQL and Redis remain on the internal Compose network. A one-shot migration service waits for database health and applies migrations before the API and worker start; application processes do not depend on automatic `create_all` behavior.

## Release procedure

1. Run lint, unit, integration, frontend build, E2E, dependency, secret, and image scans.
2. Build immutable images labeled with the commit; generate an SBOM and sign artifacts.
3. Back up and test the migration on a production-like database.
4. Run the migration job once, roll API/workers, then web assets.
5. Smoke test health, registration/login, tenant isolation, job flow, worker queue, and configured providers.
6. Observe error/latency/saturation and roll back application code if thresholds are exceeded. Database rollback uses a reviewed forward-fix unless a tested downgrade is proven safe.

Docker runtime verification remains an explicit release gate; configuration presence is not proof that images start.

