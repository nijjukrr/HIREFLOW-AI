#!/bin/sh
set -eu
interval="${BACKUP_INTERVAL_SECONDS:-86400}"
while true; do
  if ! /opt/hireflow/postgres-backup.sh; then
    printf '%s backup_failed\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >&2
  fi
  sleep "$interval"
done
