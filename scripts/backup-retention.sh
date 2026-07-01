#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/opt/vpn-control-panel}"
KEEP_DAILY=7
KEEP_WEEKLY=4
KEEP_MONTHLY=12
PRUNE=0
EXECUTE=0
CHECK=0

usage() {
  cat <<'EOF_USAGE'
Usage: scripts/backup-retention.sh [options]

Safe wrapper for restic retention. Default is dry-run.

Options:
  --keep-daily N
  --keep-weekly N
  --keep-monthly N
  --prune               Include prune when executing or dry-running forget.
  --check               Run restic check after forget/prune.
  --execute             Perform changes. Without this flag, restic forget runs with --dry-run.
  -h, --help
EOF_USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --keep-daily)
      KEEP_DAILY="$2"
      shift 2
      ;;
    --keep-weekly)
      KEEP_WEEKLY="$2"
      shift 2
      ;;
    --keep-monthly)
      KEEP_MONTHLY="$2"
      shift 2
      ;;
    --prune)
      PRUNE=1
      shift
      ;;
    --check)
      CHECK=1
      shift
      ;;
    --execute)
      EXECUTE=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      usage >&2
      exit 2
      ;;
  esac
done

if [[ -f "${PROJECT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${PROJECT_DIR}/.env"
  set +a
fi

RESTIC_REPOSITORY_VALUE="${RESTIC_REPOSITORY:-${BACKUP_RESTIC_REPOSITORY:-}}"
BACKUP_RCLONE_REMOTE="${BACKUP_RCLONE_REMOTE:-}"
BACKUP_RESTIC_PATH="${BACKUP_RESTIC_PATH:-control-panel-backups}"
if [[ -z "${RESTIC_REPOSITORY_VALUE}" && -n "${BACKUP_RCLONE_REMOTE}" ]]; then
  BACKUP_RCLONE_REMOTE="${BACKUP_RCLONE_REMOTE%:}:"
  RESTIC_REPOSITORY_VALUE="rclone:${BACKUP_RCLONE_REMOTE}${BACKUP_RESTIC_PATH}"
fi

if [[ -z "${RESTIC_PASSWORD:-}" ]]; then
  printf 'error=restic_password_missing\n' >&2
  exit 1
fi

if [[ -z "${RESTIC_REPOSITORY_VALUE}" ]]; then
  printf 'error=restic_repository_missing\n' >&2
  exit 1
fi

args=(forget --keep-daily "${KEEP_DAILY}" --keep-weekly "${KEEP_WEEKLY}" --keep-monthly "${KEEP_MONTHLY}")
if [[ ${PRUNE} -eq 1 ]]; then
  args+=(--prune)
fi
if [[ ${EXECUTE} -ne 1 ]]; then
  args+=(--dry-run)
fi

printf 'retention_mode=%s\n' "$([[ ${EXECUTE} -eq 1 ]] && printf execute || printf dry-run)"
printf 'keep_daily=%s\n' "${KEEP_DAILY}"
printf 'keep_weekly=%s\n' "${KEEP_WEEKLY}"
printf 'keep_monthly=%s\n' "${KEEP_MONTHLY}"
printf 'prune=%s\n' "${PRUNE}"

restic -r "${RESTIC_REPOSITORY_VALUE}" --retry-lock 2m "${args[@]}"

if [[ ${CHECK} -eq 1 ]]; then
  restic -r "${RESTIC_REPOSITORY_VALUE}" --retry-lock 2m check
fi
