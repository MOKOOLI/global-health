# Database migrations

Alembic is the schema versioning mechanism. Application startup currently retains
its legacy `create_all` compatibility path; migration commands are explicit and
must be run as a deployment step, not implicitly at API startup.

## New database

From `backend/`:

```bash
alembic upgrade head
alembic current
```

## Existing database

1. Take and verify a database backup.
2. Compare the live schema against `app/models.py` and resolve any drift.
3. The baseline migration's `upgrade` creates missing tables but does not alter
   existing table definitions.
4. Run `alembic upgrade head` against a disposable clone first.
5. Verify the application and data before promoting the migration.

Do not stamp an existing database blindly. The baseline revision is not a
substitute for a schema-drift audit. Its downgrade is intentionally a no-op:
removing a baseline must never drop a production database. Future revisions
must use explicit `op.add_column`, `op.create_index`, etc. and include a
reviewed forward-recovery plan.

## Environment

Alembic uses `DATABASE_URL` through `alembic.ini` override in the CLI. Never
commit database credentials. For a direct CLI invocation use:

```bash
DATABASE_URL='postgresql+psycopg://…' alembic -c alembic.ini upgrade head
```
