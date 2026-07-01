#!/usr/bin/env bash
set -euo pipefail
umask 077

PROJECT_DIR="${PROJECT_DIR:-/opt/vpn-control-panel}"
RESTORE_ROOT="${RESTORE_ROOT:-/var/backups/vpn-control-panel/restore-test}"
STAMP="$(date -u +%Y%m%d-%H%M%S)"
RESTORE_DIR="${RESTORE_ROOT}/${STAMP}"
STATUS_FILE="${PROJECT_DIR}/runtime/backup-restore-test-status.json"
TEMP_DB="restore_test_${STAMP//[-]/_}"
TEMP_DB_CREATED=0
STATUS="failed"
REASON="unknown"
SNAPSHOT_ID=""
POSTGRES_DUMP=""
ENV_FILE=""
MASTER_KEY=""
COMPOSE_FILE=""
METADATA_FILE=""
CLIENTS_COUNT=""
USERS_COUNT=""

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

write_status() {
  mkdir -p "$(dirname "${STATUS_FILE}")"
  STATUS_VALUE="${STATUS}" REASON_VALUE="${REASON}" SNAPSHOT_VALUE="${SNAPSHOT_ID}" RESTORE_DIR_VALUE="${RESTORE_DIR}" CLIENTS_VALUE="${CLIENTS_COUNT}" USERS_VALUE="${USERS_COUNT}" python3 - <<'PY' > "${STATUS_FILE}"
import json
import os
from datetime import datetime, timezone

payload = {
    "status": os.environ.get("STATUS_VALUE", "failed"),
    "reason": os.environ.get("REASON_VALUE", "unknown"),
    "checked_at": datetime.now(timezone.utc).isoformat(),
    "snapshot_id": os.environ.get("SNAPSHOT_VALUE") or None,
    "restore_dir": os.environ.get("RESTORE_DIR_VALUE"),
    "checks": {
        "postgres_dump": os.environ.get("POSTGRES_DUMP_OK") == "1",
        "env_file": os.environ.get("ENV_FILE_OK") == "1",
        "app_master_key": os.environ.get("MASTER_KEY_OK") == "1",
        "compose_file": os.environ.get("COMPOSE_FILE_OK") == "1",
        "metadata": os.environ.get("METADATA_FILE_OK") == "1",
        "temp_db_restore": os.environ.get("TEMP_DB_OK") == "1",
    },
    "counts": {
        "clients": os.environ.get("CLIENTS_VALUE") or None,
        "users": os.environ.get("USERS_VALUE") or None,
    },
}
print(json.dumps(payload, ensure_ascii=False, indent=2))
PY
}

cleanup() {
  local code=$?
  if [[ ${TEMP_DB_CREATED} -eq 1 ]]; then
    docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres \
      dropdb -U "${POSTGRES_USER:-vpn_control_panel}" --if-exists "${TEMP_DB}" >/dev/null 2>&1 || true
  fi
  if [[ ${code} -ne 0 && "${STATUS}" != "success" ]]; then
    write_status || true
  fi
  exit "${code}"
}
trap cleanup EXIT

require_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    REASON="$1_missing"
    write_status
    exit 1
  fi
}

require_command restic
require_command docker

if [[ -z "${RESTIC_PASSWORD:-}" ]]; then
  REASON="restic_password_missing"
  write_status
  exit 1
fi

if [[ -z "${RESTIC_REPOSITORY}" ]]; then
  REASON="restic_repository_missing"
  write_status
  exit 1
fi

mkdir -p -m 700 "${RESTORE_DIR}"

SNAPSHOTS_JSON="${RESTORE_DIR}/latest-snapshot.json"
restic -r "${RESTIC_REPOSITORY}" snapshots --latest 1 --json > "${SNAPSHOTS_JSON}"
SNAPSHOT_ID="$(python3 - "${SNAPSHOTS_JSON}" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    items = json.load(handle)
if not items:
    raise SystemExit(1)
print(items[-1].get("short_id") or items[-1].get("id"))
PY
)"

if [[ -z "${SNAPSHOT_ID}" ]]; then
  REASON="snapshot_missing"
  write_status
  exit 1
fi

restic -r "${RESTIC_REPOSITORY}" restore latest --target "${RESTORE_DIR}" >/dev/null
chmod -R go-rwx "${RESTORE_DIR}"

POSTGRES_DUMP="$(find "${RESTORE_DIR}" -type f -name 'postgres.sql' | head -n 1 || true)"
ENV_FILE="$(find "${RESTORE_DIR}" -type f -path '*/project/.env' | head -n 1 || true)"
MASTER_KEY="$(find "${RESTORE_DIR}" -type f -path '*/secrets/app_master_key' | head -n 1 || true)"
COMPOSE_FILE="$(find "${RESTORE_DIR}" -type f -path '*/project/docker-compose.yml' | head -n 1 || true)"
METADATA_FILE="$(find "${RESTORE_DIR}" -type f -name 'metadata.txt' | head -n 1 || true)"

[[ -n "${POSTGRES_DUMP}" ]] && export POSTGRES_DUMP_OK=1 || export POSTGRES_DUMP_OK=0
[[ -n "${ENV_FILE}" ]] && export ENV_FILE_OK=1 || export ENV_FILE_OK=0
[[ -n "${MASTER_KEY}" ]] && export MASTER_KEY_OK=1 || export MASTER_KEY_OK=0
[[ -n "${COMPOSE_FILE}" ]] && export COMPOSE_FILE_OK=1 || export COMPOSE_FILE_OK=0
[[ -n "${METADATA_FILE}" ]] && export METADATA_FILE_OK=1 || export METADATA_FILE_OK=0

if [[ "${POSTGRES_DUMP_OK}" != "1" || "${ENV_FILE_OK}" != "1" || "${MASTER_KEY_OK}" != "1" || "${COMPOSE_FILE_OK}" != "1" || "${METADATA_FILE_OK}" != "1" ]]; then
  STATUS="file_level_failed"
  REASON="required_file_missing"
  write_status
  exit 1
fi

docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres \
  createdb -U "${POSTGRES_USER:-vpn_control_panel}" "${TEMP_DB}"
TEMP_DB_CREATED=1

docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres \
  psql -q -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-vpn_control_panel}" -d "${TEMP_DB}" < "${POSTGRES_DUMP}" >/dev/null

CLIENTS_COUNT="$(docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres psql -tAc "select count(*) from clients" -U "${POSTGRES_USER:-vpn_control_panel}" -d "${TEMP_DB}" | tr -d '[:space:]')"
USERS_COUNT="$(docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres psql -tAc "select count(*) from users" -U "${POSTGRES_USER:-vpn_control_panel}" -d "${TEMP_DB}" | tr -d '[:space:]')"
docker compose --project-directory "${PROJECT_DIR}" -f "${PROJECT_DIR}/deploy/docker-compose.yml" exec -T postgres \
  psql -q -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-vpn_control_panel}" -d "${TEMP_DB}" \
  -c "select 1 from system_settings limit 1" \
  -c "select 1 from secrets limit 1" >/dev/null

export TEMP_DB_OK=1
STATUS="success"
REASON="restore_test_completed"
write_status

printf 'restore_test_status=%s\n' "${STATUS}"
printf 'restore_test_snapshot=%s\n' "${SNAPSHOT_ID}"
printf 'restore_test_dir=%s\n' "${RESTORE_DIR}"
