#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/opt/vpn-control-panel}"
BACKUP_WORKDIR="${BACKUP_WORKDIR:-/var/backups/vpn-control-panel/work}"
RESTIC_REPOSITORY="${RESTIC_REPOSITORY:-rclone:gdrive:control-panel-backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_ID=""
WORKDIR="${BACKUP_WORKDIR}/${STAMP}"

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

psql_exec() {
  docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres \
    psql -q -U "${POSTGRES_USER:-vpn_control_panel}" -d "${POSTGRES_DB:-vpn_control_panel}" "$@"
}

mark_backup_failed() {
  local message="$1"
  if [[ -n "${BACKUP_ID}" ]]; then
    psql_exec -v ON_ERROR_STOP=1 -c "update backups set status = 'failed', error_message = left('$(printf "%s" "${message}" | sed "s/'/''/g")', 500), finished_at = now() where id = '${BACKUP_ID}'" >/dev/null || true
  fi
}

cleanup() {
  local code=$?
  if [[ ${code} -ne 0 ]]; then
    mark_backup_failed "backup script exited with code ${code}"
  fi
  rm -rf "${WORKDIR}"
  exit "${code}"
}
trap cleanup EXIT

if [[ -z "${RESTIC_PASSWORD:-}" ]]; then
  printf 'RESTIC_PASSWORD is missing. Backups disabled.\n' >&2
  exit 1
fi

if ! rclone listremotes | grep -qx 'gdrive:'; then
  printf 'rclone remote gdrive: is not configured.\n' >&2
  exit 1
fi

mkdir -p "${WORKDIR}"

BACKUP_ID="$(psql_exec -tAc "insert into backups(backup_type, destination, remote_path, status, file_name, started_at, created_at) values ('full', '${RESTIC_REPOSITORY}', '${RESTIC_REPOSITORY}', 'running', '${STAMP}', now(), now()) returning id" | awk 'NF {print $1; exit}')"

docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres \
  pg_dump -U "${POSTGRES_USER:-vpn_control_panel}" "${POSTGRES_DB:-vpn_control_panel}" > "${WORKDIR}/postgres.sql"

mkdir -p "${WORKDIR}/project" "${WORKDIR}/secrets"
cp "${PROJECT_DIR}/.env" "${WORKDIR}/project/.env"
cp "${PROJECT_DIR}/deploy/docker-compose.yml" "${WORKDIR}/project/docker-compose.yml"
cp -R "${PROJECT_DIR}/deploy/caddy" "${WORKDIR}/project/caddy"
cp -R "${PROJECT_DIR}/apps/backend/migrations" "${WORKDIR}/project/migrations"
cp -R "${PROJECT_DIR}/docs" "${WORKDIR}/project/docs"

if [[ -f "${PROJECT_DIR}/secrets/app_master_key" ]]; then
  cp "${PROJECT_DIR}/secrets/app_master_key" "${WORKDIR}/secrets/app_master_key"
fi

{
  printf 'timestamp=%s\n' "${STAMP}"
  printf 'app_version=%s\n' "${APP_VERSION:-unknown}"
  printf 'git_head='
  git -C "${PROJECT_DIR}" rev-parse HEAD 2>/dev/null || cat "${PROJECT_DIR}/.deploy-commit" 2>/dev/null || printf 'unknown\n'
  printf 'docker_images_start\n'
  docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" images || true
  printf 'docker_images_end\n'
} > "${WORKDIR}/metadata.txt"
sha256sum "${WORKDIR}/postgres.sql" > "${WORKDIR}/checksums.txt"

restic -r "${RESTIC_REPOSITORY}" snapshots >/dev/null 2>&1 || restic -r "${RESTIC_REPOSITORY}" init
restic_output="$(restic -r "${RESTIC_REPOSITORY}" backup "${WORKDIR}")"
snapshot_id="$(printf '%s\n' "${restic_output}" | awk '/snapshot .* saved/ {print $2}' | tail -n 1)"
restic -r "${RESTIC_REPOSITORY}" snapshots >/dev/null

size_bytes="$(du -sb "${WORKDIR}" | awk '{print $1}')"
checksum="$(sha256sum "${WORKDIR}/postgres.sql" | awk '{print $1}')"
psql_exec -v ON_ERROR_STOP=1 -c "update backups set status = 'success', checksum = '${checksum}', size_bytes = ${size_bytes}, finished_at = now(), file_name = '${snapshot_id:-${STAMP}}' where id = '${BACKUP_ID}'" >/dev/null

printf 'Backup finished: %s\n' "${STAMP}"
if [[ -n "${snapshot_id}" ]]; then
  printf 'Snapshot: %s\n' "${snapshot_id}"
fi
