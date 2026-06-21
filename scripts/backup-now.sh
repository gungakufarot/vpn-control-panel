#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/opt/vpn-control-panel}"
BACKUP_WORKDIR="${BACKUP_WORKDIR:-/var/backups/vpn-control-panel/work}"
RESTIC_REPOSITORY="${RESTIC_REPOSITORY:-rclone:gdrive:control-panel-backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

if [[ -f "${PROJECT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${PROJECT_DIR}/.env"
  set +a
fi

if ! command -v restic >/dev/null 2>&1; then
  printf 'restic is not installed.\n' >&2
  exit 1
fi

if ! command -v rclone >/dev/null 2>&1; then
  printf 'rclone is not installed.\n' >&2
  exit 1
fi

if [[ -z "${RESTIC_PASSWORD:-}" ]]; then
  printf 'RESTIC_PASSWORD is missing. Backups disabled.\n' >&2
  exit 1
fi

if ! rclone listremotes | grep -qx 'gdrive:'; then
  printf 'rclone remote gdrive: is not configured.\n' >&2
  exit 1
fi

mkdir -p "${BACKUP_WORKDIR}/${STAMP}"

docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres \
  pg_dump -U "${POSTGRES_USER:-vpn_control_panel}" "${POSTGRES_DB:-vpn_control_panel}" > "${BACKUP_WORKDIR}/${STAMP}/postgres.sql"

mkdir -p "${BACKUP_WORKDIR}/${STAMP}/project" "${BACKUP_WORKDIR}/${STAMP}/secrets"
cp "${PROJECT_DIR}/.env" "${BACKUP_WORKDIR}/${STAMP}/project/.env"
cp "${PROJECT_DIR}/deploy/docker-compose.yml" "${BACKUP_WORKDIR}/${STAMP}/project/docker-compose.yml"
cp -R "${PROJECT_DIR}/deploy/caddy" "${BACKUP_WORKDIR}/${STAMP}/project/caddy"
cp -R "${PROJECT_DIR}/apps/backend/migrations" "${BACKUP_WORKDIR}/${STAMP}/project/migrations"
cp -R "${PROJECT_DIR}/docs" "${BACKUP_WORKDIR}/${STAMP}/project/docs"

if [[ -f "${PROJECT_DIR}/secrets/app_master_key" ]]; then
  cp "${PROJECT_DIR}/secrets/app_master_key" "${BACKUP_WORKDIR}/${STAMP}/secrets/app_master_key"
fi

git -C "${PROJECT_DIR}" rev-parse HEAD > "${BACKUP_WORKDIR}/${STAMP}/git-commit.txt" 2>/dev/null || true
sha256sum "${BACKUP_WORKDIR}/${STAMP}/postgres.sql" > "${BACKUP_WORKDIR}/${STAMP}/checksums.txt"

restic -r "${RESTIC_REPOSITORY}" snapshots >/dev/null 2>&1 || restic -r "${RESTIC_REPOSITORY}" init
restic -r "${RESTIC_REPOSITORY}" backup "${BACKUP_WORKDIR}/${STAMP}"

printf 'Backup finished: %s\n' "${STAMP}"
