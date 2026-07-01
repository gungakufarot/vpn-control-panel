#!/bin/sh
set -eu

PANEL_URL=""

usage() {
  cat <<'EOF_USAGE'
Usage: scripts/openwrt-healthcheck.sh [--panel-url URL]

Read-only OpenWrt healthcheck preview. Does not print secrets.
EOF_USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --panel-url)
      PANEL_URL="${2:-}"
      shift 2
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

service_state() {
  name="$1"
  if [ -x "/etc/init.d/$name" ]; then
    if "/etc/init.d/$name" status >/dev/null 2>&1; then
      printf '%s_status=running\n' "$name"
    else
      printf '%s_status=not_running\n' "$name"
    fi
  else
    printf '%s_status=missing\n' "$name"
  fi
}

service_state podkop
service_state vpn-agent

if pidof sing-box >/dev/null 2>&1; then
  printf 'sing_box_process=running\n'
else
  printf 'sing_box_process=not_running\n'
fi

if (ss -ltn 2>/dev/null || netstat -ltn 2>/dev/null || true) | grep -q '127.0.0.1:2080'; then
  printf 'listener_127001_2080=present\n'
else
  printf 'listener_127001_2080=missing\n'
fi

if [ -n "$PANEL_URL" ]; then
  if wget -qO- --timeout=8 "${PANEL_URL%/}/health" 2>/dev/null | grep -q 'ok'; then
    printf 'backend_reachable=yes\n'
  else
    printf 'backend_reachable=no\n'
  fi
else
  printf 'backend_reachable=not_checked\n'
fi

printf 'network_firewall_wan_changes=no\n'
