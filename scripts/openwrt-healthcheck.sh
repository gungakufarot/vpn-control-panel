#!/bin/sh
set -eu

PANEL_URL=""
CONFIG_FILE="${VPN_AGENT_CONFIG:-/etc/vpn-agent/config}"
MIXED_PROXY_PORT="2080"

usage() {
  cat <<'EOF_USAGE'
Usage: scripts/openwrt-healthcheck.sh [--panel-url URL]

Read-only OpenWrt healthcheck. Does not print secrets and does not mutate WAN/firewall/network.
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

if [ -f "$CONFIG_FILE" ]; then
  API_BASE=""
  ROUTER_ID=""
  POLL_INTERVAL=""
  . "$CONFIG_FILE"
  [ -n "$PANEL_URL" ] || PANEL_URL="${API_BASE:-}"
  MIXED_PROXY_PORT="${MIXED_PROXY_PORT:-2080}"
fi

service_state() {
  name="$1"
  key="$2"
  if [ -x "/etc/init.d/$name" ]; then
    if "/etc/init.d/$name" status >/dev/null 2>&1; then
      printf '%s=running\n' "$key"
    else
      printf '%s=not_running\n' "$key"
    fi
  else
    printf '%s=missing\n' "$key"
  fi
}

fetch_stdout() {
  url="$1"
  if command -v curl >/dev/null 2>&1; then
    curl -fsS --max-time 8 "$url" 2>/dev/null || true
    return
  fi
  wget -qO- -T 8 "$url" 2>/dev/null || true
}

printf 'openwrt_detected='
if [ -f /etc/openwrt_release ]; then printf 'yes\n'; else printf 'no\n'; fi
if [ -f /etc/openwrt_release ]; then
  . /etc/openwrt_release 2>/dev/null || true
  printf 'openwrt_version=%s\n' "${DISTRIB_RELEASE:-unknown}"
fi
printf 'architecture=%s\n' "$(uname -m 2>/dev/null || true)"
printf 'network_firewall_wan_changes=no\n'
printf 'inbound_ssh_required=no\n'

if uci -q show podkop >/dev/null 2>&1 || [ -x /etc/init.d/podkop ] || command -v podkop >/dev/null 2>&1; then
  printf 'podkop_present=yes\n'
else
  printf 'podkop_present=no\n'
fi
service_state podkop podkop_status

SING_BOX_STATUS="stopped"
if service sing-box status >/dev/null 2>&1 || pidof sing-box >/dev/null 2>&1 || pgrep -f sing-box >/dev/null 2>&1; then
  SING_BOX_STATUS="running"
fi
printf 'sing_box_status=%s\n' "$SING_BOX_STATUS"

LISTENER_OK=0
if (ss -ltn 2>/dev/null || netstat -ltn 2>/dev/null || true) | grep -q "127.0.0.1:${MIXED_PROXY_PORT}"; then
  LISTENER_OK=1
fi
printf 'listener_127001_%s=%s\n' "$MIXED_PROXY_PORT" "$LISTENER_OK"

if [ -n "$PANEL_URL" ]; then
  if fetch_stdout "${PANEL_URL%/}/health" | grep -q 'ok'; then
    printf 'backend_reachable=yes\n'
  else
    printf 'backend_reachable=no\n'
  fi
else
  printf 'backend_reachable=not_checked\n'
fi

service_state vpn-agent vpn_agent_status
service_state vpn-agent-watchdog watchdog_status

if [ -f /etc/vpn-agent/install-state ]; then
  last_router_id="$(awk -F= '$1 == "router_id" {print $2; exit}' /etc/vpn-agent/install-state 2>/dev/null || true)"
  installed_at="$(awk -F= '$1 == "installed_at" {print $2; exit}' /etc/vpn-agent/install-state 2>/dev/null || true)"
  printf 'install_state_present=yes\n'
  printf 'install_state_router_id_present=%s\n' "$([ -n "$last_router_id" ] && printf yes || printf no)"
  printf 'install_state_installed_at=%s\n' "${installed_at:-unknown}"
else
  printf 'install_state_present=no\n'
fi

if [ -f /tmp/vpn-agent-watchdog.state ]; then
  last_status="$(awk -F= '$1 == "LAST_STATUS" {print $2; exit}' /tmp/vpn-agent-watchdog.state 2>/dev/null || true)"
  failures="$(awk -F= '$1 == "CONSECUTIVE_FAILURES" {print $2; exit}' /tmp/vpn-agent-watchdog.state 2>/dev/null || true)"
  printf 'watchdog_last_status=%s\n' "${last_status:-unknown}"
  printf 'watchdog_consecutive_failures=%s\n' "${failures:-0}"
else
  printf 'watchdog_last_status=unknown\n'
  printf 'watchdog_consecutive_failures=unknown\n'
fi

if [ -f /tmp/vpn-agent.state ]; then
  last_poll_at="$(awk -F= '$1 == "LAST_POLL_AT" {print $2; exit}' /tmp/vpn-agent.state 2>/dev/null || true)"
  last_poll_status="$(awk -F= '$1 == "LAST_POLL_STATUS" {print $2; exit}' /tmp/vpn-agent.state 2>/dev/null || true)"
  printf 'command_poll_state_present=yes\n'
  printf 'command_poll_last_seen=%s\n' "${last_poll_at:-unknown}"
  printf 'command_poll_last_status=%s\n' "${last_poll_status:-unknown}"
else
  printf 'command_poll_state_present=no\n'
  printf 'command_poll_last_seen=unknown\n'
  printf 'command_poll_last_status=unknown\n'
fi

if [ -x /usr/bin/vpn-agent-healthcheck ]; then
  agent_out="$(/usr/bin/vpn-agent-healthcheck 2>/dev/null || true)"
  status_value="$(printf '%s\n' "$agent_out" | awk -F= '$1 == "STATUS" {print $2; exit}')"
  backend_health="$(printf '%s\n' "$agent_out" | awk -F= '$1 == "BACKEND_HEALTH" {print $2; exit}')"
  printf 'agent_healthcheck_status=%s\n' "${status_value:-unknown}"
  printf 'agent_backend_health=%s\n' "${backend_health:-unknown}"
else
  printf 'agent_healthcheck_status=missing\n'
fi

printf 'secrets_printed=no\n'
