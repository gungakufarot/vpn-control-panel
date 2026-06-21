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

printf 'rclone: '
if command -v rclone >/dev/null 2>&1; then rclone version | sed -n '1p'; else printf 'missing\n'; fi

printf 'restic: '
if command -v restic >/dev/null 2>&1; then restic version; else printf 'missing\n'; fi

printf 'gdrive remote: '
if command -v rclone >/dev/null 2>&1 && rclone listremotes | grep -qx 'gdrive:'; then printf 'configured\n'; else printf 'missing\n'; fi

printf 'RESTIC_PASSWORD: '
if [[ -n "${RESTIC_PASSWORD:-}" ]]; then printf 'present\n'; else printf 'missing\n'; fi

if command -v rclone >/dev/null 2>&1 && rclone listremotes | grep -qx 'gdrive:'; then
  rclone about gdrive: || true
fi

if command -v restic >/dev/null 2>&1 && [[ -n "${RESTIC_PASSWORD:-}" ]]; then
  restic -r "${RESTIC_REPOSITORY}" snapshots || true
fi
