#!/bin/sh
set -eu
umask 077

backup_dir="${BACKUP_DIR:-/backups}"
retention_days="${BACKUP_RETENTION_DAYS:-14}"
minimum_backups="${BACKUP_MINIMUM_COUNT:-3}"
mkdir -p "$backup_dir"
chmod 0700 "$backup_dir"

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="$backup_dir/hireflow_${timestamp}.dump"
temporary="$target.partial"
trap 'rm -f "$temporary"' EXIT

pg_dump --format=custom --file="$temporary" "$DATABASE_URL"
pg_restore --list "$temporary" >/dev/null
mv "$temporary" "$target"
trap - EXIT

find "$backup_dir" -maxdepth 1 -type f -name 'hireflow_*.dump' -mtime "+$retention_days" -print0 |
  sort -z |
  while IFS= read -r -d '' candidate; do
    count="$(find "$backup_dir" -maxdepth 1 -type f -name 'hireflow_*.dump' | wc -l)"
    [ "$count" -le "$minimum_backups" ] && break
    rm -f -- "$candidate"
  done

printf '%s\n' "$target"
