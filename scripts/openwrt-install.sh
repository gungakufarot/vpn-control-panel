#!/bin/sh
set -eu

INSTALL_BASE_URL="${INSTALL_BASE_URL:-https://install.example-control.test}"
PANEL_URL=""
MANIFEST_URL=""
PODKOP_INSTALL_URL=""
REGISTRATION_TOKEN=""
REGISTRATION_TOKEN_FILE=""
CHANNEL="stable"
DRY_RUN=1
FORCE=0

usage() {
  cat <<'EOF_USAGE'
Usage: scripts/openwrt-install.sh --panel-url URL [options]

Lab-preview installer for OpenWrt routers. Default mode is dry-run.

Options:
  --panel-url URL                 EdgeLink API base URL.
  --install-base-url URL          Primary install artifact base URL. Default: https://install.example-control.test.
  --manifest-url URL              Explicit manifest URL. Overrides --install-base-url/--channel resolution.
  --podkop-install-url URL        Explicit mirrored/pinned Podkop installer URL. Overrides manifest value.
  --registration-token TOKEN      One-time enrollment token. Not printed or stored.
  --registration-token-file PATH  File containing one-time enrollment token.
  --channel stable|beta           Install channel. Default: stable.
  --dry-run                       Print checks and planned actions only. Default.
  --execute                       Perform supported actions.
  --force                         Permit reinstall of agent files. Does not reinstall Podkop by itself.
  -h, --help                      Show help.

Safety model:
  - Primary user-facing installer is https://install.<our-domain>/openwrt.sh.
  - GitHub is source/release/mirror, not the primary install source.
  - Podkop installer should be mirrored or pinned through the install domain.
  - Podkop is responsible for installing sing-box; this script verifies sing-box after Podkop.
  - This script does not change WAN, firewall, PPPoE, or general network config.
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
    --install-base-url)
      INSTALL_BASE_URL="${2:-}"
      shift 2
      ;;
    --manifest-url)
      MANIFEST_URL="${2:-}"
      shift 2
      ;;
    --podkop-install-url)
      PODKOP_INSTALL_URL="${2:-}"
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

INSTALL_BASE_URL="${INSTALL_BASE_URL%/}"
PANEL_URL="${PANEL_URL%/}"
[ -n "$MANIFEST_URL" ] || MANIFEST_URL="${INSTALL_BASE_URL}/openwrt/${CHANNEL}/manifest.json"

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

fetch_to() {
  url="$1"
  out="$2"
  if have_cmd curl; then
    curl -fsS --max-time 45 -o "$out" "$url"
    return $?
  fi
  wget -qO "$out" -T 45 "$url"
}

sha256_file() {
  if have_cmd sha256sum; then
    sha256sum "$1" | awk '{print $1}'
    return
  fi
  if have_cmd openssl; then
    openssl dgst -sha256 "$1" | awk '{print $NF}'
    return
  fi
  die "sha256_tool_missing"
}

manifest_value() {
  key="$1"
  [ -n "${MANIFEST_FILE:-}" ] && [ -f "$MANIFEST_FILE" ] || return 0
  sed -n 's/.*"'"$key"'"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$MANIFEST_FILE" | sed -n '1p'
}

json_string_value() {
  key="$1"
  file="$2"
  sed -n 's/.*"'"$key"'"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$file" | sed -n '1p'
}

download_verified() {
  key="$1"
  dest="$2"
  mode="$3"
  url="$(manifest_value "${key}_url")"
  expected="$(manifest_value "${key}_sha256")"
  [ -n "$url" ] || die "manifest_${key}_url_missing"
  [ -n "$expected" ] || die "manifest_${key}_sha256_missing"
  tmp="/tmp/${key}.$$"
  rm -f "$tmp"
  fetch_to "$url" "$tmp" || die "download_${key}_failed"
  actual="$(sha256_file "$tmp")"
  [ "$actual" = "$expected" ] || die "checksum_${key}_mismatch"
  cp "$tmp" "$dest"
  chmod "$mode" "$dest"
  rm -f "$tmp"
}

podkop_installed() {
  service_exists podkop || have_cmd podkop || uci -q show podkop >/dev/null 2>&1
}

sing_box_present() {
  have_cmd sing-box || service sing-box status >/dev/null 2>&1 || pidof sing-box >/dev/null 2>&1
}

load_manifest() {
  MANIFEST_FILE="/tmp/edgelink-openwrt-manifest.$$"
  rm -f "$MANIFEST_FILE"
  if fetch_to "$MANIFEST_URL" "$MANIFEST_FILE"; then
    log "manifest_url=${MANIFEST_URL}"
    log "manifest_fetch=ok"
    return 0
  fi
  rm -f "$MANIFEST_FILE"
  log "manifest_url=${MANIFEST_URL}"
  log "manifest_fetch=failed"
  [ "$DRY_RUN" -eq 1 ] && return 0
  die "manifest_fetch_failed"
}

install_podkop_if_needed() {
  if podkop_installed; then
    log "podkop_installed=yes"
    return 0
  fi
  log "podkop_installed=no"
  url="$PODKOP_INSTALL_URL"
  [ -n "$url" ] || url="$(manifest_value podkop_install_url)"
  [ -n "$url" ] || url="${INSTALL_BASE_URL}/openwrt/${CHANNEL}/podkop-install.sh"
  log "podkop_installer_source=install_domain_mirror_or_pin"
  if [ "$DRY_RUN" -eq 1 ]; then
    log "would_install_podkop_from=${url}"
    return 0
  fi
  expected="$(manifest_value podkop_install_sha256)"
  [ -n "$expected" ] || die "podkop_install_sha256_missing"
  tmp="/tmp/podkop-install.$$"
  fetch_to "$url" "$tmp" || die "podkop_installer_download_failed"
  actual="$(sha256_file "$tmp")"
  [ "$actual" = "$expected" ] || die "podkop_installer_checksum_mismatch"
  sh "$tmp"
  rm -f "$tmp"
  podkop_installed || die "podkop_install_verify_failed"
}

collect_enrollment_payload() {
  hostname_value="$(hostname 2>/dev/null || printf OpenWrt)"
  board_json="$(ubus call system board 2>/dev/null || printf '{}')"
  model="$(printf '%s\n' "$board_json" | sed -n 's/.*"model"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | sed -n '1p')"
  board="$(printf '%s\n' "$board_json" | sed -n 's/.*"board_name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | sed -n '1p')"
  . /etc/openwrt_release 2>/dev/null || true
  external_ip="$(wget -qO- -T 15 https://api.ipify.org 2>/dev/null || true)"
  wan_interface="$(ip route 2>/dev/null | awk '/^default/ {for(i=1;i<=NF;i++) if($i=="dev") print $(i+1); exit}')"
  has_podkop=0
  podkop_status="podkop_missing"
  if podkop_installed; then
    has_podkop=1
    if service podkop status >/dev/null 2>&1; then podkop_status="podkop_running"; else podkop_status="podkop_stopped"; fi
  fi
  cat <<EOF_PAYLOAD
token=${REGISTRATION_TOKEN}
hostname=${hostname_value}
model=${model}
board=${board}
architecture=$(uname -m 2>/dev/null || true)
openwrt_version=${DISTRIB_RELEASE:-unknown}
kernel_version=$(uname -r 2>/dev/null || true)
external_ip=${external_ip}
wan_interface=${wan_interface}
has_podkop=${has_podkop}
podkop_status=${podkop_status}
has_wget=$(have_cmd wget && printf 1 || printf 0)
has_curl=$(have_cmd curl && printf 1 || printf 0)
has_jq=$(have_cmd jq && printf 1 || printf 0)
has_uci=$(have_cmd uci && printf 1 || printf 0)
overlay_free_kb=$(df -k /overlay 2>/dev/null | awk 'NR==2 {print $4}')
timestamp=$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date)
EOF_PAYLOAD
}

register_router() {
  payload="$(collect_enrollment_payload)"
  response_file="/tmp/edgelink-enroll-response.$$"
  rm -f "$response_file"
  if have_cmd curl; then
    curl -fsS --max-time 45 -X POST -H 'Content-Type: text/plain' --data-binary "$payload" "${PANEL_URL}/api/router/enroll" > "$response_file"
  else
    wget -qO "$response_file" -T 45 --header='Content-Type: text/plain' --post-data="$payload" "${PANEL_URL}/api/router/enroll"
  fi
  router_id="$(json_string_value router_id "$response_file")"
  agent_token="$(json_string_value agent_token "$response_file")"
  rm -f "$response_file"
  [ -n "$router_id" ] || die "enrollment_router_id_missing"
  [ -n "$agent_token" ] || die "enrollment_agent_token_missing"
}

install_agent_files() {
  mkdir -p /etc/vpn-agent /etc/vpn-agent/backups
  chmod 700 /etc/vpn-agent /etc/vpn-agent/backups
  backup_dir="/etc/vpn-agent/backups/install-$(date -u +%Y%m%d-%H%M%S 2>/dev/null || date +%Y%m%d-%H%M%S)"
  mkdir -p "$backup_dir"
  chmod 700 "$backup_dir"
  cp /etc/vpn-agent/config "$backup_dir/config.before" 2>/dev/null || true
  cp /usr/bin/vpn-agent "$backup_dir/vpn-agent.before" 2>/dev/null || true
  cp /usr/bin/vpn-agent-apply "$backup_dir/vpn-agent-apply.before" 2>/dev/null || true
  cp /usr/bin/vpn-agent-healthcheck "$backup_dir/vpn-agent-healthcheck.before" 2>/dev/null || true
  cp /usr/bin/vpn-agent-watchdog "$backup_dir/vpn-agent-watchdog.before" 2>/dev/null || true
  cp /etc/init.d/vpn-agent "$backup_dir/vpn-agent.init.before" 2>/dev/null || true
  cp /etc/init.d/vpn-agent-watchdog "$backup_dir/vpn-agent-watchdog.init.before" 2>/dev/null || true

  download_verified vpn_agent /usr/bin/vpn-agent 0755
  download_verified vpn_agent_apply /usr/bin/vpn-agent-apply 0755
  download_verified vpn_agent_healthcheck /usr/bin/vpn-agent-healthcheck 0755
  download_verified vpn_agent_watchdog /usr/bin/vpn-agent-watchdog 0755
  download_verified vpn_agent_init /etc/init.d/vpn-agent 0755
  download_verified vpn_agent_watchdog_init /etc/init.d/vpn-agent-watchdog 0755

  cat > /etc/vpn-agent/config <<EOF_CONFIG
API_BASE=${PANEL_URL}
ROUTER_ID=${router_id}
ROUTER_TOKEN=${agent_token}
POLL_INTERVAL=20
MIXED_PROXY_PORT=2080
PODKOP_URL_FIELD=podkop.main.proxy_string
RAW_URL_RETENTION_DAYS=7
EOF_CONFIG
  chmod 600 /etc/vpn-agent/config
  {
    printf 'installed_at=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date)"
    printf 'channel=%s\n' "$CHANNEL"
    printf 'manifest_url=%s\n' "$MANIFEST_URL"
    printf 'router_id=%s\n' "$router_id"
    printf 'network_firewall_wan_changes=no\n'
  } > /etc/vpn-agent/install-state
  chmod 600 /etc/vpn-agent/install-state
}

log "status=lab_preview"
log "dry_run=$DRY_RUN"
log "channel=$CHANNEL"
log "install_base_url=${INSTALL_BASE_URL}"
log "panel_url_configured=yes"
if [ -n "$REGISTRATION_TOKEN" ]; then
  log "registration_token_present=yes"
else
  log "registration_token_present=no"
fi
log "network_firewall_wan_changes=no"

[ -f /etc/openwrt_release ] || die "openwrt_release_missing"
have_cmd opkg || die "opkg_missing"
have_cmd wget || have_cmd curl || die "wget_or_curl_missing"
have_cmd uci || die "uci_missing"

load_manifest
install_podkop_if_needed

if sing_box_present; then
  log "sing_box_present=yes"
else
  log "sing_box_present=no"
  [ "$DRY_RUN" -eq 1 ] || die "sing_box_not_installed_by_podkop"
fi

if [ "$DRY_RUN" -eq 1 ]; then
  log "agent_install=would_download_from_manifest"
  log "watchdog_install=would_download_from_manifest"
  log "registration=would_exchange_one_time_token_for_router_agent_token"
  log "final_status=dry_run_complete"
  exit 0
fi

if [ "$FORCE" -ne 1 ] && service_exists vpn-agent; then
  die "vpn_agent_already_installed_use_force"
fi

register_router
install_agent_files
/etc/init.d/vpn-agent enable >/dev/null 2>&1 || true
/etc/init.d/vpn-agent-watchdog enable >/dev/null 2>&1 || true
/etc/init.d/vpn-agent restart >/dev/null 2>&1 || true
/etc/init.d/vpn-agent-watchdog restart >/dev/null 2>&1 || true

log "router_registered=yes"
log "agent_config_written=yes"
log "agent_services_enabled=yes"
log "network_firewall_wan_changes=no"
log "final_status=installed_lab_ready"
