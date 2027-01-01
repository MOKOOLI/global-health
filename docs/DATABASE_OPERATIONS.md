# Database migration, backup and recovery runbook

This runbook is operational guidance, not evidence that Production has been migrated
or restored. All drills must target a disposable database with a verified owner.

## Schema migrations

SQLite local development may create its schema automatically for convenience.
PostgreSQL application and ETL startup never run implicit DDL. Runtime database
roles should not require CREATE privileges on the public schema.

All PostgreSQL schema evolution must be performed through explicit, reviewed
Alembic revisions. From `backend/`:

- `python -m etl.run db-history`: list revisions without connecting to a database.
- `python -m etl.run db-current`: inspect the database revision.
- `python -m etl.run db-upgrade`: apply reviewed revisions to head.
- `python -m etl.run db-check`: detect metadata changes lacking a revision.

The initial baseline creates missing tables but does not alter existing table
definitions. For an existing database, back it up, compare schema to models, and
test against a disposable clone before upgrading. Never stamp an existing database
without a schema-drift audit. The baseline downgrade is intentionally a no-op.

Production migrations are an explicit operator action. Do not add a migration
command to scheduled ETL workflows, API startup, or routine deployment hooks.

## Backup

Install PostgreSQL client tools compatible with the server. Set `DATABASE_URL`
through the secret manager or shell environment; never place credentials in a
command committed to source control.

```bash
DATABASE_URL="$DATABASE_URL" scripts/backup.sh backups
scripts/verify-backup.sh backups/gh-YYYYMMDDTHHMMSSZ.sql.gz
```

The script writes a temporary file, verifies gzip integrity, atomically renames
the completed dump, writes a SHA-256 sidecar, and retains the 14 newest completed
dumps. Store copies outside the database host/account; local-only retention is
not disaster recovery.

## Restore drill

First create an EMPTY disposable PostgreSQL database and record its exact name.
Never point this command at Production. Verify the backup first, then:

```bash
DATABASE_URL="$DISPOSABLE_DATABASE_URL" \
RESTORE_CONFIRM_DATABASE="exact_disposable_db_name" \
ALLOW_DATABASE_RESTORE=YES \
scripts/restore.sh backups/gh-YYYYMMDDTHHMMSSZ.sql.gz
```

The script checks the URL database name against the explicit confirmation, queries PostgreSQL to refuse any target containing user tables, and does not drop the database. A successful psql exit is not enough: compare critical
table row counts, run migration status, API readiness, representative API queries,
foreign-key checks, and application smoke tests. Record elapsed restore time and
data-loss window. Do not claim RPO/RTO until repeated timed drills have evidence.

## Operational acceptance checklist

- [ ] Backup file and SHA-256 sidecar copied to independent storage.
- [ ] Gzip and checksum verification passed.
- [ ] Restore target confirmed disposable and empty.
- [ ] Restore completed with ON_ERROR_STOP.
- [ ] Critical row counts and foreign keys compared.
- [ ] Alembic current/check reviewed.
- [ ] API readiness and representative endpoints passed.
- [ ] Restore duration and backup age recorded.
- [ ] Follow-up issues assigned before production change.

## ETL observability

Recent executions can be inspected through the read-only API endpoint
`GET /api/ops/etl-runs?limit=30`, optionally filtered by `job` or `status`.
The endpoint returns versioned, structured counts and timing without raw exception
strings or secrets. Metrics that a connector cannot measure are null; zero newly
written rows must not be interpreted as proof that the upstream source contained
no observations. Compare `source_observed_at` with ETL run start/finish timestamps
to distinguish the observation period from the time the Atlas processed it.
