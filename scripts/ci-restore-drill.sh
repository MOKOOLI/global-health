#!/usr/bin/env bash
# Full backup/restore verification against two disposable CI PostgreSQL databases.
set -Eeuo pipefail
: "${SOURCE_DATABASE_URL:?set disposable SOURCE_DATABASE_URL}"
: "${RESTORE_DATABASE_URL:?set disposable RESTORE_DATABASE_URL}"
: "${RESTORE_CONFIRM_DATABASE:?set exact restore database name}"
[[ "$RESTORE_CONFIRM_DATABASE" == "gh_restore" ]] || {
  echo "CI drill only permits the disposable gh_restore database" >&2
  exit 20
}
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT

# PostgreSQL schema creation is explicit and confined to this disposable CI database.
(
  cd backend
  DATABASE_URL="$SOURCE_DATABASE_URL" PYTHONPATH=. python -m etl.run db-upgrade
)

DATABASE_URL="$SOURCE_DATABASE_URL" PYTHONPATH=backend python - <<'PY'
from app.db import init_db, SessionLocal
from app.models import EtlRun
init_db()
with SessionLocal() as db:
    db.add(EtlRun(job="ci:backup-restore-fixture", status="ok", rows_written=7,
                  message='{"fixture":"restore-drill","schema_version":1}'))
    db.commit()
PY

DATABASE_URL="$SOURCE_DATABASE_URL" bash scripts/backup.sh "$work"
backup="$(find "$work" -maxdepth 1 -type f -name 'gh-*.sql.gz' -print -quit)"
[[ -n "$backup" ]] || { echo "backup artifact was not created" >&2; exit 21; }
bash scripts/verify-backup.sh "$backup"
DATABASE_URL="$RESTORE_DATABASE_URL" RESTORE_CONFIRM_DATABASE="$RESTORE_CONFIRM_DATABASE" \
  ALLOW_DATABASE_RESTORE=YES bash scripts/restore.sh "$backup"

SOURCE_DATABASE_URL="$SOURCE_DATABASE_URL" RESTORE_DATABASE_URL="$RESTORE_DATABASE_URL" \
PYTHONPATH=backend python - <<'PY'
import os
from sqlalchemy import create_engine, inspect, text

def snapshot(url):
    engine = create_engine(url)
    try:
        inspector = inspect(engine)
        tables = sorted(inspector.get_table_names())
        if not tables:
            raise SystemExit("restored database has no application tables")
        with engine.connect() as conn:
            counts = {name: conn.execute(text(f'SELECT count(*) FROM "{name}"')).scalar_one()
                      for name in tables}
        return tables, counts
    finally:
        engine.dispose()

source_tables, source_counts = snapshot(os.environ["SOURCE_DATABASE_URL"])
restored_tables, restored_counts = snapshot(os.environ["RESTORE_DATABASE_URL"])
if source_tables != restored_tables:
    raise SystemExit(f"table mismatch: source={source_tables}, restored={restored_tables}")
if source_counts != restored_counts:
    raise SystemExit(f"row-count mismatch: source={source_counts}, restored={restored_counts}")
if restored_counts.get("etl_run", 0) < 1:
    raise SystemExit("restore fixture row missing")
print(f"isolated restore drill passed: {len(restored_tables)} tables, fixture row verified")
PY
