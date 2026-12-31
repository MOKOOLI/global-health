#!/usr/bin/env bash
# Restore a plain SQL gzip backup into an EMPTY disposable database.
# Requires: DATABASE_URL, RESTORE_CONFIRM_DATABASE, ALLOW_DATABASE_RESTORE=YES.
set -Eeuo pipefail
file="${1:?usage: DATABASE_URL=... RESTORE_CONFIRM_DATABASE=db ALLOW_DATABASE_RESTORE=YES scripts/restore.sh backup.sql.gz}"
: "${DATABASE_URL:?set DATABASE_URL to the target database}"
: "${RESTORE_CONFIRM_DATABASE:?set RESTORE_CONFIRM_DATABASE to the exact target database name}"
[[ "${ALLOW_DATABASE_RESTORE:-}" == "YES" ]] || {
  echo "refusing restore: set ALLOW_DATABASE_RESTORE=YES only after reviewing the target" >&2
  exit 10
}
[[ -f "$file" && -s "$file" ]] || { echo "backup missing or empty" >&2; exit 2; }
"$(dirname "$0")/verify-backup.sh" "$file"
target_url="${DATABASE_URL/postgresql+psycopg:/postgresql:}"
python - "$target_url" "$RESTORE_CONFIRM_DATABASE" <<'PY'
import sys
from urllib.parse import urlparse, unquote
url, expected = sys.argv[1:]
actual = unquote(urlparse(url).path.lstrip("/").split("?")[0])
if not actual or actual != expected:
    raise SystemExit(f"refusing restore: URL database {actual!r} does not exactly match confirmation {expected!r}")
print(f"Restore target confirmed by exact database name: {actual}")
PY
echo "WARNING: restore can overwrite conflicting objects in the target database."
echo "The target must be a disposable, empty database. No database is dropped by this script."
gzip -cd -- "$file" | psql "$target_url" --set ON_ERROR_STOP=1
echo "restore command completed; run application smoke tests and compare row counts."
