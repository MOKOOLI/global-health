#!/usr/bin/env bash
# Plain SQL gzip dump. Usage: DATABASE_URL=... scripts/backup.sh [outdir]
set -Eeuo pipefail
umask 077
out="${1:-backups}"
mkdir -p -- "$out"
url="${DATABASE_URL:?set DATABASE_URL}"
url="${url/postgresql+psycopg:/postgresql:}"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
final="$out/gh-$stamp.sql.gz"
tmp="$(mktemp "$out/.gh-$stamp.XXXXXX.tmp")"
trap 'rm -f -- "$tmp"' EXIT
pg_dump --no-owner --no-privileges --format=plain "$url" | gzip -c > "$tmp"
gzip -t "$tmp"
test -s "$tmp"
mv -- "$tmp" "$final"
trap - EXIT
(
  cd "$out"
  sha256sum "$(basename "$final")" > "$(basename "$final").sha256"
)
echo "backup verified: $final ($(du -h "$final" | cut -f1))"
# Retain the 14 newest completed dumps and their checksum sidecars.
while IFS= read -r old; do
  [[ -n "$old" ]] || continue
  rm -f -- "$old" "$old.sha256"
done < <(ls -1t -- "$out"/gh-*.sql.gz 2>/dev/null | tail -n +15 || true)
