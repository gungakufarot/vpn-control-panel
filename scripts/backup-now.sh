#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/opt/vpn-control-panel}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/vpn-control-panel}"
REMOTE="${RCLONE_REMOTE:-gdrive:control-panel-backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

if ! command -v rclone >/dev/null 2>&1; then
  printf 'rclone is not installed.\n' >&2
  exit 1
fi

if [[ ! -f "${PROJECT_DIR}/.env" ]]; then
  printf 'Missing %s/.env\n' "${PROJECT_DIR}" >&2
  exit 1
fi

mkdir -p "${BACKUP_DIR}"

docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres \
  pg_dump -U vpn_control_panel vpn_control_panel > "${BACKUP_DIR}/postgres-${STAMP}.sql"

tar -C "${PROJECT_DIR}" --exclude='.env' --exclude='.git' -czf "${BACKUP_DIR}/project-${STAMP}.tar.gz" .
sha256sum "${BACKUP_DIR}/postgres-${STAMP}.sql" "${BACKUP_DIR}/project-${STAMP}.tar.gz" > "${BACKUP_DIR}/checksums-${STAMP}.txt"

printf 'Dry-run upload target: %s/%s/\n' "${REMOTE}" "$(hostname)"
printf 'Run with CONFIRM_UPLOAD=yes to upload.\n'

if [[ "${CONFIRM_UPLOAD:-no}" == "yes" ]]; then
  rclone copy "${BACKUP_DIR}" "${REMOTE}/$(hostname)/" --include "*${STAMP}*"
fi
