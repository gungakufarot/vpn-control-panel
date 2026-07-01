#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/opt/vpn-control-panel}"

if [[ -f "${PROJECT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${PROJECT_DIR}/.env"
  set +a
fi

RESTIC_REPOSITORY="${RESTIC_REPOSITORY:-${BACKUP_RESTIC_REPOSITORY:-}}"
BACKUP_RCLONE_REMOTE="${BACKUP_RCLONE_REMOTE:-}"
BACKUP_RESTIC_PATH="${BACKUP_RESTIC_PATH:-control-panel-backups}"
if [[ -z "${RESTIC_REPOSITORY}" && -n "${BACKUP_RCLONE_REMOTE}" ]]; then
  BACKUP_RCLONE_REMOTE="${BACKUP_RCLONE_REMOTE%:}:"
  RESTIC_REPOSITORY="rclone:${BACKUP_RCLONE_REMOTE}${BACKUP_RESTIC_PATH}"
fi

if [[ -z "${RESTIC_PASSWORD:-}" ]]; then
  printf 'RESTIC_PASSWORD is missing. Cannot test restore.\n' >&2
  exit 1
fi

if [[ -z "${RESTIC_REPOSITORY}" ]]; then
  printf 'RESTIC_REPOSITORY or BACKUP_RESTIC_REPOSITORY is required.\n' >&2
  exit 1
fi

restic -r "${RESTIC_REPOSITORY}" snapshots
printf 'Snapshot listing complete. Full restore drill requires explicit operator confirmation and a temporary environment.\n'
