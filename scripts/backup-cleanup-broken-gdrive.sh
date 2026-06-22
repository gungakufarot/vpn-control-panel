#!/usr/bin/env bash
set -euo pipefail

MODE="${1:---dry-run}"
REMOTE="${REMOTE:-gdrive:control-panel-backups}"
STAMP="$(date -u +%Y%m%d-%H%M%S)"
BROKEN_REMOTE="${BROKEN_REMOTE:-gdrive:control-panel-backups-broken-${STAMP}}"

if ! command -v rclone >/dev/null 2>&1; then
  printf 'rclone is not installed.\n' >&2
  exit 1
fi

if ! rclone listremotes | grep -qx 'gdrive:'; then
  printf 'rclone remote gdrive: is not configured.\n' >&2
  exit 1
fi

if ! rclone lsd "${REMOTE}" >/dev/null 2>&1 && ! rclone lsf "${REMOTE}" >/dev/null 2>&1; then
  printf 'Repository path does not exist: %s\n' "${REMOTE}"
  exit 0
fi

has_config="no"
if rclone lsf "${REMOTE}/config" >/dev/null 2>&1; then
  has_config="yes"
fi

printf 'remote=%s\n' "${REMOTE}"
printf 'has_config=%s\n' "${has_config}"
printf 'contents:\n'
rclone lsf "${REMOTE}" || true

if [[ "${has_config}" == "yes" ]]; then
  printf 'Restic config exists. Repository does not look like the known broken partial repo.\n'
  exit 0
fi

case "${MODE}" in
  --dry-run)
    printf 'DRY RUN: would rename broken repository to %s\n' "${BROKEN_REMOTE}"
    ;;
  --rename-broken)
    printf 'Renaming broken repository to %s\n' "${BROKEN_REMOTE}"
    rclone moveto "${REMOTE}" "${BROKEN_REMOTE}"
    printf 'Renamed. Clean target can now be initialized at %s\n' "${REMOTE}"
    ;;
  *)
    printf 'Usage: %s [--dry-run|--rename-broken]\n' "$0" >&2
    exit 2
    ;;
esac
