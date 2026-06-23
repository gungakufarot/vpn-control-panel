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

python3 - <<PY
import json
from pathlib import Path

payload = {
    "enabled": ${enabled},
    "status": ${status@Q},
    "next_run": ${next_run@Q},
    "last_run": ${last_run@Q},
    "list_timers": ${list_timers@Q},
}
Path(${OUT@Q}).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
PY

printf 'backup_timer_status_written=%s\n' "${OUT}"
