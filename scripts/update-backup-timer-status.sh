#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/opt/vpn-control-panel}"
OUT="${PROJECT_DIR}/runtime/backup-timer-status.json"
mkdir -p "$(dirname "${OUT}")"

enabled="false"
status="unknown"
next_run=""
last_run=""
list_timers=""

if command -v systemctl >/dev/null 2>&1; then
  if systemctl is-enabled vpn-control-backup.timer >/dev/null 2>&1; then
    enabled="true"
  fi
  status="$(systemctl is-active vpn-control-backup.timer 2>/dev/null || true)"
  next_run="$(systemctl show vpn-control-backup.timer -P NextElapseUSecRealtime 2>/dev/null || true)"
  last_run="$(systemctl show vpn-control-backup.timer -P LastTriggerUSec 2>/dev/null || true)"
  list_timers="$(systemctl list-timers --all --no-pager vpn-control-backup.timer 2>/dev/null || true)"
fi

BACKUP_TIMER_ENABLED="${enabled}" \
BACKUP_TIMER_STATUS="${status}" \
BACKUP_TIMER_NEXT_RUN="${next_run}" \
BACKUP_TIMER_LAST_RUN="${last_run}" \
BACKUP_TIMER_LIST="${list_timers}" \
BACKUP_TIMER_OUT="${OUT}" \
python3 - <<'PY'
import json
import os
from pathlib import Path

payload = {
    "enabled": os.environ.get("BACKUP_TIMER_ENABLED") == "true",
    "status": os.environ.get("BACKUP_TIMER_STATUS", "unknown"),
    "next_run": os.environ.get("BACKUP_TIMER_NEXT_RUN", ""),
    "last_run": os.environ.get("BACKUP_TIMER_LAST_RUN", ""),
    "list_timers": os.environ.get("BACKUP_TIMER_LIST", ""),
}
Path(os.environ["BACKUP_TIMER_OUT"]).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
PY

printf 'backup_timer_status_written=%s\n' "${OUT}"
