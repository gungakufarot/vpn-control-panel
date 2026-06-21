#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/opt/vpn-control-panel}"
RESTIC_REPOSITORY="${RESTIC_REPOSITORY:-rclone:gdrive:control-panel-backups}"

if [[ -f "${PROJECT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${PROJECT_DIR}/.env"
  set +a
fi

if [[ -z "${RESTIC_PASSWORD:-}" ]]; then
  printf 'RESTIC_PASSWORD is missing. Cannot test restore.\n' >&2
  exit 1
fi

restic -r "${RESTIC_REPOSITORY}" snapshots
printf 'Phase 2 test-restore lists snapshots only. Full restore drill requires explicit confirmation.\n'
