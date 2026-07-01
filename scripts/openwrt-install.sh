#!/bin/sh
set -eu

PODKOP_INSTALL_URL="https://raw.githubusercontent.com/itdoginfo/podkop/refs/heads/main/install.sh"
PANEL_URL=""
REGISTRATION_TOKEN=""
REGISTRATION_TOKEN_FILE=""
CHANNEL="stable"
DRY_RUN=1
FORCE=0

usage() {
  cat <<'EOF_USAGE'
Usage: scripts/openwrt-install.sh --panel-url URL [options]

Initial preview installer for OpenWrt routers. Default mode is dry-run.

Options:
  --panel-url URL                 EdgeLink panel/API base URL.
  --registration-token TOKEN      Registration token. Not printed.
  --registration-token-file PATH  File containing registration token.
  --channel stable|beta           Install channel. Default: stable.
  --dry-run                       Print checks and planned actions only. Default.
  --execute                       Perform supported actions.
  --force                         Permit reinstall of agent files. Does not reinstall Podkop unless documented later.
  -h, --help                      Show help.

Notes:
  - Primary user-facing installer should be hosted at https://install.<our-domain>/openwrt.sh.
  - This preview does not touch WAN/firewall/network.
  - Podkop official installer is responsible for installing sing-box.
  - This script verifies sing-box after Podkop; it does not install sing-box separately.
EOF_USAGE
}

log() {
  printf '%s\n' "$*"
}

die() {
  printf 'error=%s\n' "$1" >&2
  exit 1
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --panel-url)
      PANEL_URL="${2:-}"
      shift 2
      ;;
    --registration-token)
      REGISTRATION_TOKEN="${2:-}"
      shift 2
      ;;
    --registration-token-file)
      REGISTRATION_TOKEN_FILE="${2:-}"
      shift 2
      ;;
    --channel)
      CHANNEL="${2:-stable}"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --execute)
      DRY_RUN=0
      shift
      ;;
    --force)
      FORCE=1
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

[ -n "$PANEL_URL" ] || die "panel_url_required"
case "$CHANNEL" in stable|beta) ;; *) die "invalid_channel" ;; esac

if [ -n "$REGISTRATION_TOKEN_FILE" ]; then
  [ -f "$REGISTRATION_TOKEN_FILE" ] || die "registration_token_file_missing"
  REGISTRATION_TOKEN="$(sed -n '1p' "$REGISTRATION_TOKEN_FILE")"
fi

if [ "$DRY_RUN" -eq 0 ]; then
  [ -n "$REGISTRATION_TOKEN" ] || die "registration_token_required_for_execute"
fi

have_cmd() {
  command -v "$1" >/dev/null 2>&1
}

service_exists() {
  [ -x "/etc/init.d/$1" ]
}

run_or_print() {
  if [ "$DRY_RUN" -eq 1 ]; then
    printf 'would_run=%s\n' "$*"
  else
    "$@"
  fi
}

log "status=preview"
log "dry_run=$DRY_RUN"
log "channel=$CHANNEL"
log "panel_url_configured=yes"
if [ -n "$REGISTRATION_TOKEN" ]; then
  log "registration_token_present=yes"
else
  log "registration_token_present=no"
fi

have_cmd opkg || die "opkg_missing"
have_cmd wget || die "wget_missing"

if service_exists podkop || have_cmd podkop; then
  log "podkop_installed=yes"
else
  log "podkop_installed=no"
  log "podkop_installer_source=official"
  run_or_print sh -c "wget -O - '$PODKOP_INSTALL_URL' | sh"
fi

if have_cmd sing-box || pidof sing-box >/dev/null 2>&1; then
  log "sing_box_present=yes"
else
  log "sing_box_present=no"
  die "sing_box_not_installed_by_podkop"
fi

if [ "$DRY_RUN" -eq 1 ]; then
  log "agent_install=preview_only"
  log "watchdog_install=preview_only"
  log "network_firewall_wan_changes=no"
  log "final_status=dry_run_complete"
  exit 0
fi

mkdir -p /etc/vpn-agent /etc/vpn-agent/backups
BACKUP_DIR="/etc/vpn-agent/backups/install-$(date -u +%Y%m%d-%H%M%S 2>/dev/null || date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"
cp /etc/vpn-agent/config "$BACKUP_DIR/config.before" 2>/dev/null || true

if [ "$FORCE" -ne 1 ] && service_exists vpn-agent; then
  die "vpn_agent_already_installed_use_force"
fi

cat > /etc/vpn-agent/config <<EOF_CONFIG
API_BASE=${PANEL_URL%/}
ROUTER_TOKEN=${REGISTRATION_TOKEN}
POLL_INTERVAL=20
MIXED_PROXY_PORT=2080
PODKOP_URL_FIELD=podkop.main.proxy_string
EOF_CONFIG
chmod 600 /etc/vpn-agent/config

log "agent_config_written=yes"
log "agent_files_source=install_metadata_required"
log "network_firewall_wan_changes=no"
log "final_status=preview_execute_requires_packaged_agent_files"
exit 1
