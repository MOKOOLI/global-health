#!/usr/bin/env bash
# Offline structural check; this does NOT prove a database can be restored.
set -Eeuo pipefail
file="${1:?usage: scripts/verify-backup.sh path/to/backup.sql.gz}"
[[ -f "$file" && -s "$file" ]] || { echo "backup missing or empty" >&2; exit 2; }
gzip -t -- "$file"
if [[ -f "$file.sha256" ]]; then
  (cd "$(dirname "$file")" && sha256sum -c "$(basename "$file").sha256")
else
  echo "checksum sidecar missing" >&2
  exit 3
fi
header="$(gzip -cd -- "$file" | sed -n '1,8p')"
grep -q "PostgreSQL database dump" <<<"$header" || {
  echo "not recognized as a PostgreSQL plain-text dump" >&2
  exit 4
}
tables="$(gzip -cd -- "$file" | grep -c '^CREATE TABLE ' || true)"
(( tables > 0 )) || { echo "dump contains no CREATE TABLE statements" >&2; exit 5; }
echo "structural verification passed: $tables CREATE TABLE statements"
echo "NOTE: a disposable-database restore drill is still required."
