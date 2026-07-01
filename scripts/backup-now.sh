#!/usr/bin/env bash
set -euo pipefail
umask 077

PROJECT_DIR="${PROJECT_DIR:-/opt/vpn-control-panel}"
BACKUP_WORKDIR="${BACKUP_WORKDIR:-/var/backups/vpn-control-panel/work}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_ID=""
WORKDIR="${BACKUP_WORKDIR}/${STAMP}"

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
if [[ -z "${BACKUP_RCLONE_REMOTE}" && "${RESTIC_REPOSITORY}" == rclone:*:* ]]; then
  repo_tail="${RESTIC_REPOSITORY#rclone:}"
  BACKUP_RCLONE_REMOTE="${repo_tail%%:*}:"
fi
RESTIC_RETRY_LOCK="${RESTIC_RETRY_LOCK:-2m}"
BACKUP_RESTIC_RETRIES="${BACKUP_RESTIC_RETRIES:-5}"
BACKUP_RESTIC_RETRY_DELAY_SECONDS="${BACKUP_RESTIC_RETRY_DELAY_SECONDS:-20}"
BACKUP_RESTIC_COMMAND_TIMEOUT_SECONDS="${BACKUP_RESTIC_COMMAND_TIMEOUT_SECONDS:-300}"

# rclone honors these environment variables for remotes used by restic.
export RCLONE_TIMEOUT="${RCLONE_TIMEOUT:-2m}"
export RCLONE_CONTIMEOUT="${RCLONE_CONTIMEOUT:-30s}"
export RCLONE_RETRIES="${RCLONE_RETRIES:-6}"
export RCLONE_RETRIES_SLEEP="${RCLONE_RETRIES_SLEEP:-20s}"
export RCLONE_LOW_LEVEL_RETRIES="${RCLONE_LOW_LEVEL_RETRIES:-20}"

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

restic_cmd() {
  timeout "${BACKUP_RESTIC_COMMAND_TIMEOUT_SECONDS}" restic -r "${RESTIC_REPOSITORY}" --retry-lock "${RESTIC_RETRY_LOCK}" "$@"
}

retry_command() {
  local label="$1"
  shift
  local attempt=1
  local output=""
  local code=0
  while (( attempt <= BACKUP_RESTIC_RETRIES )); do
    if output="$($@ 2>&1)"; then
      printf '%s' "${output}"
      return 0
    fi
    code=$?
    printf '%s failed attempt=%s/%s rc=%s\n' "${label}" "${attempt}" "${BACKUP_RESTIC_RETRIES}" "${code}" >&2
    printf '%s\n' "${output}" >&2
    if (( attempt == BACKUP_RESTIC_RETRIES )); then
      return "${code}"
    fi
    sleep $(( BACKUP_RESTIC_RETRY_DELAY_SECONDS * attempt ))
    attempt=$(( attempt + 1 ))
  done
}

restic_retry() {
  local label="$1"
  shift
  retry_command "${label}" restic_cmd "$@"
}

confirm_snapshot() {
  local snapshot_id="$1"
  [[ -n "${snapshot_id}" ]] || return 1
  restic_retry "restic snapshot confirmation" snapshots "${snapshot_id}" >/dev/null
}

restic_backup_once() {
  local output=""
  local code=0
  set +e
  output="$(restic_cmd backup "${WORKDIR}" 2>&1)"
  code=$?
  set -e
  printf '%s' "${output}"
  snapshot_id="$(printf '%s\n' "${output}" | awk '/snapshot .* saved/ {print $2}' | tail -n 1)"
  if [[ -n "${snapshot_id}" ]] && confirm_snapshot "${snapshot_id}"; then
    if [[ ${code} -ne 0 ]]; then
      printf 'restic backup returned rc=%s after saving confirmed snapshot %s; accepting confirmed snapshot.\n' "${code}" "${snapshot_id}" >&2
    fi
    return 0
  fi
  return "${code}"
}

restic_backup_with_retries() {
  local attempt=1
  local code=0
  snapshot_id=""
  while (( attempt <= BACKUP_RESTIC_RETRIES )); do
    if restic_backup_once; then
      return 0
    fi
    code=$?
    printf 'restic backup failed attempt=%s/%s rc=%s\n' "${attempt}" "${BACKUP_RESTIC_RETRIES}" "${code}" >&2
    if (( attempt == BACKUP_RESTIC_RETRIES )); then
      return "${code}"
    fi
    sleep $(( BACKUP_RESTIC_RETRY_DELAY_SECONDS * attempt ))
    attempt=$(( attempt + 1 ))
  done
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

if [[ -z "${RESTIC_REPOSITORY}" ]]; then
  printf 'RESTIC_REPOSITORY or BACKUP_RESTIC_REPOSITORY is required.\n' >&2
  exit 1
fi

if [[ -n "${BACKUP_RCLONE_REMOTE}" ]] && ! timeout 60 rclone listremotes | grep -qx "${BACKUP_RCLONE_REMOTE}"; then
  printf 'rclone remote is not configured: %s\n' "${BACKUP_RCLONE_REMOTE}" >&2
  exit 1
fi

mkdir -p -m 700 "${WORKDIR}"

BACKUP_ID="$(psql_exec -tAc "insert into backups(backup_type, destination, remote_path, status, file_name, started_at, created_at) values ('full', '${RESTIC_REPOSITORY}', '${RESTIC_REPOSITORY}', 'running', '${STAMP}', now(), now()) returning id" | awk 'NF {print $1; exit}')"

docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres \
  pg_dump -U "${POSTGRES_USER:-vpn_control_panel}" "${POSTGRES_DB:-vpn_control_panel}" > "${WORKDIR}/postgres.sql"

mkdir -p "${WORKDIR}/project" "${WORKDIR}/secrets"
cp "${PROJECT_DIR}/.env" "${WORKDIR}/project/.env"
chmod 600 "${WORKDIR}/project/.env"
cp "${PROJECT_DIR}/deploy/docker-compose.yml" "${WORKDIR}/project/docker-compose.yml"
cp -R "${PROJECT_DIR}/deploy/caddy" "${WORKDIR}/project/caddy"
cp -R "${PROJECT_DIR}/apps/backend/migrations" "${WORKDIR}/project/migrations"
cp -R "${PROJECT_DIR}/docs" "${WORKDIR}/project/docs"

if [[ -f "${PROJECT_DIR}/secrets/app_master_key" ]]; then
  cp "${PROJECT_DIR}/secrets/app_master_key" "${WORKDIR}/secrets/app_master_key"
  chmod 600 "${WORKDIR}/secrets/app_master_key"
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

restic_retry "restic stale-lock cleanup" unlock >/dev/null
if ! restic_retry "restic repository probe" snapshots >/dev/null; then
  restic_retry "restic repository init" init >/dev/null
fi
snapshot_id=""
restic_output="$(restic_backup_with_retries)"
if [[ -z "${snapshot_id}" ]]; then
  snapshot_id="$(printf '%s\n' "${restic_output}" | awk '/snapshot .* saved/ {print $2}' | tail -n 1)"
fi
confirm_snapshot "${snapshot_id}"

size_bytes="$(du -sb "${WORKDIR}" | awk '{print $1}')"
checksum="$(sha256sum "${WORKDIR}/postgres.sql" | awk '{print $1}')"
psql_exec -v ON_ERROR_STOP=1 -c "update backups set status = 'success', checksum = '${checksum}', size_bytes = ${size_bytes}, finished_at = now(), file_name = '${snapshot_id:-${STAMP}}' where id = '${BACKUP_ID}'" >/dev/null

printf 'Backup finished: %s\n' "${STAMP}"
if [[ -n "${snapshot_id}" ]]; then
  printf 'Snapshot: %s\n' "${snapshot_id}"
fi
