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
if [[ -z "${BACKUP_RCLONE_REMOTE}" && "${RESTIC_REPOSITORY}" == rclone:*:* ]]; then
  repo_tail="${RESTIC_REPOSITORY#rclone:}"
  BACKUP_RCLONE_REMOTE="${repo_tail%%:*}:"
fi

printf 'rclone: '
if command -v rclone >/dev/null 2>&1; then rclone version | sed -n '1p'; else printf 'missing\n'; fi

printf 'restic: '
if command -v restic >/dev/null 2>&1; then restic version; else printf 'missing\n'; fi

printf 'backup remote: '
if [[ -z "${BACKUP_RCLONE_REMOTE}" ]]; then
  printf 'not_configured\n'
elif command -v rclone >/dev/null 2>&1 && rclone listremotes | grep -qx "${BACKUP_RCLONE_REMOTE}"; then
  printf 'configured (%s)\n' "${BACKUP_RCLONE_REMOTE}"
else
  printf 'missing (%s)\n' "${BACKUP_RCLONE_REMOTE}"
fi

printf 'RESTIC_PASSWORD: '
if [[ -n "${RESTIC_PASSWORD:-}" ]]; then printf 'present\n'; else printf 'missing\n'; fi

if [[ -n "${BACKUP_RCLONE_REMOTE}" ]] && command -v rclone >/dev/null 2>&1 && rclone listremotes | grep -qx "${BACKUP_RCLONE_REMOTE}"; then
  rclone about "${BACKUP_RCLONE_REMOTE}" || true
fi

if command -v restic >/dev/null 2>&1 && [[ -n "${RESTIC_PASSWORD:-}" && -n "${RESTIC_REPOSITORY}" ]]; then
  restic -r "${RESTIC_REPOSITORY}" snapshots || true
fi
