# Backup and disaster recovery

The production overlay includes a PostgreSQL 17 backup sidecar. It runs `pg_dump --format=custom` daily, validates every archive with `pg_restore --list`, writes atomically, uses restrictive permissions, and retains expired archives only while preserving the configured minimum count. Credentials are injected through `BACKUP_DATABASE_URL` and are never logged.

Backups use the dedicated `postgres_backups` volume. Copy encrypted archives to a separate failure domain; a same-host volume is not disaster recovery. Point-in-time recovery is not configured.

## Isolated restore verification

Never restore into the development or production database. Start a disposable PostgreSQL 17 container with temporary storage, create an empty database, restore with `pg_restore --exit-on-error --clean --if-exists`, then verify `alembic_version`, application table presence, and expected non-sensitive table counts. Destroy only that explicitly named disposable container after verification.

## Recovery cases

- Corruption or accidental deletion: stop writers, preserve evidence, restore the newest verified archive into a new database, validate, then change the application connection after approval.
- Failed migration: stop application writers and prefer the migration's tested downgrade. When unsafe, restore the pre-migration archive into a new database.
- Failed release: roll back application images without changing the database unless schema compatibility requires the documented migration rollback.
- Compromised credentials: isolate services, rotate database/Redis/SMTP/JWT credentials, invalidate sessions, preserve audit evidence, and restore only if integrity is uncertain.
- Backup failure: alert operations, retain existing archives, fix storage/connectivity, and run a supervised backup. Never delete the last known-good archive.

Target objectives are operational goals, not verified guarantees: daily recovery points and a four-hour recovery-time target. Actual RPO/RTO require scheduled restore drills and off-host encrypted storage.
