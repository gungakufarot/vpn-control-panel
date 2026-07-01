#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/opt/vpn-control-panel}"

if [[ -f "${PROJECT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${PROJECT_DIR}/.env"
  set +a
fi

RESTIC_REPOSITORY_VALUE="${RESTIC_REPOSITORY:-${BACKUP_RESTIC_REPOSITORY:-}}"
BACKUP_RCLONE_REMOTE_VALUE="${BACKUP_RCLONE_REMOTE:-}"
BACKUP_RESTIC_PATH_VALUE="${BACKUP_RESTIC_PATH:-control-panel-backups}"
if [[ -z "${RESTIC_REPOSITORY_VALUE}" && -n "${BACKUP_RCLONE_REMOTE_VALUE}" ]]; then
  BACKUP_RCLONE_REMOTE_VALUE="${BACKUP_RCLONE_REMOTE_VALUE%:}:"
  RESTIC_REPOSITORY_VALUE="rclone:${BACKUP_RCLONE_REMOTE_VALUE}${BACKUP_RESTIC_PATH_VALUE}"
fi

cat <<TEXT
EdgeLink Manager manual restore helper.

No automated destructive restore is performed by this script.

Current configured repository:
  ${RESTIC_REPOSITORY_VALUE:-not_configured}

Required private inputs:
- New or existing server with Docker, rclone, restic, and repository network access.
- Deployment .env restored through a secure channel.
- App master key restored through a secure channel.
- rclone config or provider credentials restored through a secure channel.
- RESTIC_PASSWORD from secure external storage.
- Git source or reviewed release artifact.
- DNS/provider access only if a domain/IP migration is approved.

Manual restore outline:
1. Provision the target server and install Docker, rclone, and restic.
2. Clone or unpack the reviewed release into ${PROJECT_DIR}.
3. Restore .env, secrets/app_master_key, rclone config, and RESTIC_PASSWORD without printing them.
4. Verify repository visibility with: restic -r <repository> snapshots
5. Restore the chosen snapshot into a temporary root-only directory.
6. Copy restored deployment config and secret files into ${PROJECT_DIR}.
7. Start postgres and redis only.
8. Restore postgres.sql into the application database.
9. Run migrations if needed, then start backend, frontend, and caddy.
10. Verify /health, /version, admin login, backup status, and decrypt probes without printing secret values.
11. Keep automation in safe/dry-run mode until observation passes.

Recommended validation script before any live migration:
  scripts/backup-restore-test.sh

Disaster recovery readiness remains PARTIAL until a full temporary-server restore drill passes.
TEXT
