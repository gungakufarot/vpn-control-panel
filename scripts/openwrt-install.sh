#!/bin/sh
set -eu

INSTALL_BASE_URL="${INSTALL_BASE_URL:-https://install.ulukman.top/staging}"
PANEL_URL=""
MANIFEST_URL=""
PODKOP_INSTALL_URL=""
ENROLLMENT_TOKEN=""
ENROLLMENT_TOKEN_FILE=""
CHANNEL="stable"
DRY_RUN=1
FORCE=0
MIN_OVERLAY_KB="${MIN_OVERLAY_KB:-15360}"
MIN_RAM_KB="${MIN_RAM_KB:-65536}"
PODKOP_LUCI_RU="${PODKOP_LUCI_RU:-no}"
PODKOP_REMOVE_HTTPS_DNS_PROXY="${PODKOP_REMOVE_HTTPS_DNS_PROXY:-no}"
PODKOP_INSTALL_TIMEOUT_SECONDS="${PODKOP_INSTALL_TIMEOUT_SECONDS:-900}"
PROFILE_ASSIGNED="${PROFILE_ASSIGNED:-no}"
INSTALL_RESULT_REPORTED="no"

usage() {
  cat <<'EOF_USAGE'
Usage: scripts/openwrt-install.sh --panel-url URL [options]

CG-NAT-safe OpenWrt installer. Default mode is dry-run.

Options:
  --panel-url URL                 EdgeLink API base URL.
  --install-base-url URL          Primary install artifact base URL. Default: generated into published installer.
  --manifest-url URL              Explicit manifest URL. Overrides --install-base-url/--channel resolution.
  --podkop-install-url URL        Explicit mirrored/pinned Podkop installer URL. Overrides manifest value.
  --enrollment-token TOKEN        One-time enrollment token. Not printed or stored after exchange.
  --enrollment-token-file PATH    File containing one-time enrollment token.
  --registration-token TOKEN      Backward-compatible alias for --enrollment-token.
  --registration-token-file PATH  Backward-compatible alias for --enrollment-token-file.
  --channel stable|beta           Install channel. Default: stable.
  --podkop-luci-ru yes|no         Install Podkop Russian LuCI package if prompted. Default: no.
  --podkop-remove-https-dns-proxy yes|no
                                  Allow Podkop installer to remove conflicting https-dns-proxy. Default: no.
  --podkop-install-timeout SECONDS
                                  Timeout for Podkop installer subprocess. Default: 900.
  --profile-assigned yes|no       Whether enrollment already has a profile assigned. Default: no.
  --dry-run                       Print checks and planned actions only. Default.
  --execute                       Perform supported local installation actions.
  --force                         Permit reinstall of EdgeLink agent files. Podkop is not reinstalled by default.
  -h, --help                      Show help.

Safety model:
  - Initial install is run locally on the router by a technician/customer.
  - After install, the router uses outbound HTTPS polling; inbound SSH is not required.
  - Podkop is installed only via the mirrored/pinned Podkop installer artifact.
  - Podkop is responsible for installing sing-box; this script only verifies sing-box afterward.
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
    --enrollment-token|--registration-token)
      ENROLLMENT_TOKEN="${2:-}"
      shift 2
      ;;
    --enrollment-token-file|--registration-token-file)
      ENROLLMENT_TOKEN_FILE="${2:-}"
      shift 2
      ;;
    --channel)
      CHANNEL="${2:-stable}"
      shift 2
      ;;
    --podkop-luci-ru)
      PODKOP_LUCI_RU="${2:-no}"
      shift 2
      ;;
    --podkop-remove-https-dns-proxy)
      PODKOP_REMOVE_HTTPS_DNS_PROXY="${2:-no}"
      shift 2
      ;;
    --podkop-install-timeout)
      PODKOP_INSTALL_TIMEOUT_SECONDS="${2:-900}"
      shift 2
      ;;
    --profile-assigned)
      PROFILE_ASSIGNED="${2:-no}"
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
case "$PODKOP_LUCI_RU" in yes|y|1|true) PODKOP_LUCI_RU="yes" ;; no|n|0|false) PODKOP_LUCI_RU="no" ;; *) die "invalid_podkop_luci_ru" ;; esac
case "$PODKOP_REMOVE_HTTPS_DNS_PROXY" in yes|y|1|true) PODKOP_REMOVE_HTTPS_DNS_PROXY="yes" ;; no|n|0|false) PODKOP_REMOVE_HTTPS_DNS_PROXY="no" ;; *) die "invalid_podkop_remove_https_dns_proxy" ;; esac
case "$PROFILE_ASSIGNED" in yes|y|1|true) PROFILE_ASSIGNED="yes" ;; no|n|0|false) PROFILE_ASSIGNED="no" ;; *) die "invalid_profile_assigned" ;; esac
case "$PODKOP_INSTALL_TIMEOUT_SECONDS" in ''|*[!0-9]*) die "invalid_podkop_install_timeout" ;; 0) die "invalid_podkop_install_timeout" ;; esac

INSTALL_BASE_URL="${INSTALL_BASE_URL%/}"
PANEL_URL="${PANEL_URL%/}"
[ -n "$MANIFEST_URL" ] || MANIFEST_URL="${INSTALL_BASE_URL}/openwrt/${CHANNEL}/manifest.json"

if [ -n "$ENROLLMENT_TOKEN_FILE" ]; then
  [ -f "$ENROLLMENT_TOKEN_FILE" ] || die "enrollment_token_file_missing"
  ENROLLMENT_TOKEN="$(sed -n '1p' "$ENROLLMENT_TOKEN_FILE")"
fi

if [ "$DRY_RUN" -eq 0 ]; then
  [ -n "$ENROLLMENT_TOKEN" ] || die "enrollment_token_required_for_execute"
fi

have_cmd() {
  command -v "$1" >/dev/null 2>&1
}

service_exists() {
  [ -x "/etc/init.d/$1" ]
}

service_running() {
  service "$1" status >/dev/null 2>&1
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

fetch_stdout() {
  url="$1"
  if have_cmd curl; then
    curl -fsS --max-time 10 "$url" 2>/dev/null || true
    return
  fi
  wget -qO- -T 10 "$url" 2>/dev/null || true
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

value_from_text() {
  key="$1"
  text="$2"
  printf '%s\n' "$text" | awk -F= -v k="$key" '$1 == k { sub($1 "=", ""); print; exit }'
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

require_manifest_key() {
  key="$1"
  value="$(manifest_value "$key")"
  [ -n "$value" ] || die "manifest_${key}_missing"
}

yes_no() {
  if "$@"; then printf yes; else printf no; fi
}

package_installed() {
  pkg="$1"
  if have_cmd opkg; then
    opkg list-installed 2>/dev/null | awk '{print $1}' | grep -qx "$pkg"
    return $?
  fi
  if have_cmd apk; then
    apk list --installed "$pkg" 2>/dev/null | grep -q "^${pkg}-"
    return $?
  fi
  return 1
}

podkop_config_present() {
  [ -f /etc/config/podkop ] || uci -q show podkop >/dev/null 2>&1
}

podkop_package_installed() {
  package_installed podkop
}

podkop_init_present() {
  service_exists podkop
}

podkop_running() {
  podkop_init_present && service_running podkop
}

podkop_status_value() {
  if podkop_installed; then
    if podkop_running; then printf podkop_running; else printf podkop_stopped; fi
  else
    printf podkop_missing
  fi
}

podkop_installed() {
  podkop_package_installed || podkop_init_present || have_cmd podkop
}

sing_box_config_present() {
  [ -f /etc/config/sing-box ] || [ -f /etc/sing-box/config.json ] || uci -q show sing-box >/dev/null 2>&1
}

sing_box_package_installed() {
  package_installed sing-box
}

https_dns_proxy_installed() {
  package_installed https-dns-proxy
}

sing_box_running() {
  service sing-box status >/dev/null 2>&1 || pidof sing-box >/dev/null 2>&1 || pgrep -f sing-box >/dev/null 2>&1
}

sing_box_present() {
  have_cmd sing-box || sing_box_package_installed || sing_box_running
}

stale_sing_box_config_without_package() {
  sing_box_config_present && ! sing_box_package_installed && ! sing_box_running
}

agent_script_present() {
  [ -x /usr/bin/vpn-agent ]
}

agent_apply_script_present() {
  [ -x /usr/bin/vpn-agent-apply ]
}

agent_init_present() {
  service_exists vpn-agent
}

agent_config_present() {
  [ -f /etc/vpn-agent/config ]
}

agent_install_state_present() {
  [ -f /etc/vpn-agent/install-state ]
}

agent_installed() {
  agent_script_present || agent_init_present || agent_config_present
}

agent_current() {
  agent_script_present && agent_init_present && agent_config_present && agent_install_state_present && grep -F -q "manifest_url=${MANIFEST_URL}" /etc/vpn-agent/install-state 2>/dev/null
}

watchdog_script_present() {
  [ -x /usr/bin/vpn-agent-watchdog ]
}

watchdog_init_present() {
  service_exists vpn-agent-watchdog
}

watchdog_installed() {
  watchdog_script_present || watchdog_init_present
}

log_podkop_state() {
  log "podkop_config_present=$(yes_no podkop_config_present)"
  log "podkop_package_installed=$(yes_no podkop_package_installed)"
  log "podkop_init_present=$(yes_no podkop_init_present)"
  log "podkop_running=$(yes_no podkop_running)"
  log "podkop_installed=$(yes_no podkop_installed)"
  if podkop_config_present && ! podkop_installed; then
    log "stale_podkop_config_without_package=yes"
  else
    log "stale_podkop_config_without_package=no"
  fi
}

log_agent_state() {
  log "vpn_agent_script_present=$(yes_no agent_script_present)"
  log "vpn_agent_apply_script_present=$(yes_no agent_apply_script_present)"
  log "vpn_agent_init_present=$(yes_no agent_init_present)"
  log "vpn_agent_config_present=$(yes_no agent_config_present)"
  log "vpn_agent_install_state_present=$(yes_no agent_install_state_present)"
  log "vpn_agent_installed_current=$(yes_no agent_current)"
  log "watchdog_script_present=$(yes_no watchdog_script_present)"
  log "watchdog_init_present=$(yes_no watchdog_init_present)"
  log "watchdog_installed_current=$(yes_no watchdog_installed)"
}

log_sing_box_config_state() {
  log "sing_box_config_present=$(yes_no sing_box_config_present)"
  log "sing_box_package_installed=$(yes_no sing_box_package_installed)"
  log "sing_box_running=$(yes_no sing_box_running)"
  log "stale_sing_box_config_present=$(yes_no sing_box_config_present)"
  log "stale_sing_box_config_without_package=$(yes_no stale_sing_box_config_without_package)"
  log "stale_sing_box_config_backup_planned=$(yes_no stale_sing_box_config_without_package)"
}

backup_stale_sing_box_config_if_needed() {
  log_sing_box_config_state
  stale_sing_box_config_without_package || return 0
  [ "$DRY_RUN" -eq 0 ] || return 0
  backup_dir="/root/edgelink-stale-sing-box-backup-$(date -u +%Y%m%d-%H%M%S 2>/dev/null || date +%Y%m%d-%H%M%S)"
  mkdir -p "$backup_dir"
  chmod 700 "$backup_dir"
  moved=0
  if [ -f /etc/config/sing-box ]; then
    mv /etc/config/sing-box "$backup_dir/etc-config-sing-box"
    moved=1
  fi
  if [ -f /etc/sing-box/config.json ]; then
    mkdir -p "$backup_dir/etc-sing-box"
    mv /etc/sing-box/config.json "$backup_dir/etc-sing-box/config.json"
    moved=1
  fi
  if [ "$moved" = "1" ]; then
    log "stale_sing_box_config_backed_up=yes"
    log "stale_sing_box_config_backup_dir=${backup_dir}"
  else
    log "stale_sing_box_config_backed_up=no"
  fi
}

install_stage_status_value() {
  raw_status="$1"
  if [ "$PROFILE_ASSIGNED" = "no" ]; then
    case "$raw_status" in
      profile_path_failed|mixed_listener_missing|proxy_listener_missing|sing_box_down)
        printf profile_pending
        return
        ;;
    esac
  fi
  printf '%s' "$raw_status"
}

podkop_luci_ru_answer() {
  if [ "$PODKOP_LUCI_RU" = "yes" ]; then printf y; else printf n; fi
}

podkop_remove_https_dns_proxy_answer() {
  if [ "$PODKOP_REMOVE_HTTPS_DNS_PROXY" = "yes" ]; then printf y; else printf n; fi
}

prepare_noninteractive_podkop_installer() {
  source_file="$1"
  output_file="$2"
  luci_answer="$(podkop_luci_ru_answer)"
  dnsproxy_answer="$(podkop_remove_https_dns_proxy_answer)"
  awk -v luci_answer="$luci_answer" -v dnsproxy_answer="$dnsproxy_answer" '
    /Install the Russian interface language/ {
      print "            msg \"Russian interface language selection: noninteractive policy " luci_answer "\""
      next
    }
    /Conflicting package detected: https-dns-proxy\. Remove\?/ {
      print "        msg \"Conflicting package detected: https-dns-proxy; noninteractive removal policy " dnsproxy_answer "\""
      next
    }
    /Continue\? \(yes\/no\)/ {
      print "    msg \"Podkop config update prompt blocked by noninteractive policy\""
      next
    }
    /read -r -p .*CONFIG_UPDATE/ {
      print "            CONFIG_UPDATE=\"no\""
      next
    }
    /read -r -p .*RUS/ {
      print "                RUS=\"" luci_answer "\""
      next
    }
    /read -r -p .*DNSPROXY/ {
      print "                DNSPROXY=\"" dnsproxy_answer "\""
      next
    }
    { print }
  ' "$source_file" > "$output_file"
  chmod 700 "$output_file"
}

run_podkop_installer_with_timeout() {
  script_file="$1"
  output_file="$2"
  timeout_seconds="$PODKOP_INSTALL_TIMEOUT_SECONDS"
  if have_cmd timeout; then
    timeout "$timeout_seconds" sh "$script_file" > "$output_file" 2>&1
    return $?
  fi
  sh "$script_file" > "$output_file" 2>&1 &
  podkop_pid="$!"
  elapsed=0
  while kill -0 "$podkop_pid" 2>/dev/null; do
    if [ "$elapsed" -ge "$timeout_seconds" ]; then
      kill "$podkop_pid" >/dev/null 2>&1 || true
      wait "$podkop_pid" 2>/dev/null || true
      return 124
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done
  wait "$podkop_pid"
  return $?
}

podkop_output_has_prompt() {
  output_file="$1"
  grep -q 'Install the Russian interface language' "$output_file" && return 0
  grep -q 'Русский язык интерфейса ставим' "$output_file" && return 0
  grep -q 'Введите y или n' "$output_file" && return 0
  grep -q 'Continue? (yes/no)' "$output_file" && return 0
  grep -q 'Conflicting package detected: https-dns-proxy. Remove?' "$output_file" && return 0
  return 1
}

load_manifest() {
  MANIFEST_FILE="/tmp/edgelink-openwrt-manifest.$$"
  rm -f "$MANIFEST_FILE"
  if fetch_to "$MANIFEST_URL" "$MANIFEST_FILE"; then
    log "manifest_url=${MANIFEST_URL}"
    log "manifest_fetch=ok"
  else
    rm -f "$MANIFEST_FILE"
    log "manifest_url=${MANIFEST_URL}"
    log "manifest_fetch=failed"
    [ "$DRY_RUN" -eq 1 ] && return 0
    die "manifest_fetch_failed"
  fi
  require_manifest_key publishable_execute
  require_manifest_key podkop_install_sha256
  require_manifest_key openwrt_healthcheck_url
  require_manifest_key openwrt_healthcheck_sha256
  require_manifest_key openwrt_uninstall_url
  require_manifest_key openwrt_uninstall_sha256
  require_manifest_key vpn_agent_url
  require_manifest_key vpn_agent_sha256
  require_manifest_key vpn_agent_apply_url
  require_manifest_key vpn_agent_apply_sha256
  require_manifest_key vpn_agent_healthcheck_url
  require_manifest_key vpn_agent_healthcheck_sha256
  require_manifest_key vpn_agent_watchdog_url
  require_manifest_key vpn_agent_watchdog_sha256
  require_manifest_key vpn_agent_init_url
  require_manifest_key vpn_agent_init_sha256
  require_manifest_key vpn_agent_watchdog_init_url
  require_manifest_key vpn_agent_watchdog_init_sha256
  log "manifest_publishable_execute=$(manifest_value publishable_execute)"
  if [ "$DRY_RUN" -eq 0 ] && [ "$(manifest_value publishable_execute)" != "true" ]; then
    die "manifest_not_publishable_for_execute"
  fi
}

check_router_prerequisites() {
  [ -f /etc/openwrt_release ] || die "openwrt_release_missing"
  . /etc/openwrt_release 2>/dev/null || true
  architecture="$(uname -m 2>/dev/null || true)"
  overlay_free_kb="$(df -k /overlay 2>/dev/null | awk 'NR==2 {print $4}')"
  ram_kb="$(awk '/^MemTotal:/ {print $2; exit}' /proc/meminfo 2>/dev/null || true)"
  package_manager="missing"
  have_cmd opkg && package_manager="opkg"
  have_cmd apk && package_manager="apk"
  api_host="$(printf '%s\n' "$PANEL_URL" | sed 's#^[a-zA-Z][a-zA-Z0-9+.-]*://##; s#/.*##')"
  dns_ok=0
  nslookup "$api_host" >/dev/null 2>&1 && dns_ok=1
  backend_reachable=0
  fetch_stdout "${PANEL_URL}/health" | grep -q 'ok' && backend_reachable=1

  log "openwrt_detected=yes"
  log "openwrt_version=${DISTRIB_RELEASE:-unknown}"
  log "architecture=${architecture}"
  log "package_manager=${package_manager}"
  log "overlay_free_kb=${overlay_free_kb:-unknown}"
  log "ram_kb=${ram_kb:-unknown}"
  log "dns_ok=${dns_ok}"
  log "backend_reachable=${backend_reachable}"

  [ -n "$architecture" ] || die "architecture_missing"
  [ "$package_manager" != "missing" ] || die "package_manager_missing"
  have_cmd wget || have_cmd curl || die "wget_or_curl_missing"
  have_cmd uci || die "uci_missing"
  case "${overlay_free_kb:-}" in ''|*[!0-9]*) [ "$DRY_RUN" -eq 1 ] || die "overlay_free_unknown" ;; *) [ "$overlay_free_kb" -ge "$MIN_OVERLAY_KB" ] || die "overlay_space_insufficient" ;; esac
  case "${ram_kb:-}" in ''|*[!0-9]*) [ "$DRY_RUN" -eq 1 ] || die "ram_unknown" ;; *) [ "$ram_kb" -ge "$MIN_RAM_KB" ] || die "ram_insufficient" ;; esac
  if [ "$DRY_RUN" -eq 0 ]; then
    [ "$dns_ok" = "1" ] || die "dns_unavailable"
    [ "$backend_reachable" = "1" ] || die "backend_unreachable"
  fi
}

install_podkop_if_needed() {
  log_podkop_state
  if podkop_installed; then
    return 0
  fi
  url="$PODKOP_INSTALL_URL"
  [ -n "$url" ] || url="$(manifest_value podkop_install_url)"
  [ -n "$url" ] || url="${INSTALL_BASE_URL}/openwrt/${CHANNEL}/podkop-install.sh"
  log "podkop_installer_source=install_domain_mirror_or_pin"
  if [ "$DRY_RUN" -eq 1 ]; then
    log "podkop_install=planned"
    return 0
  fi
  expected="$(manifest_value podkop_install_sha256)"
  [ -n "$expected" ] || die "podkop_install_sha256_missing"
  tmp="/tmp/podkop-install.$$"
  rm -f "$tmp"
  fetch_to "$url" "$tmp" || die "podkop_installer_download_failed"
  actual="$(sha256_file "$tmp")"
  [ "$actual" = "$expected" ] || die "podkop_installer_checksum_mismatch"
  log "podkop_luci_ru=${PODKOP_LUCI_RU}"
  log "podkop_remove_https_dns_proxy=${PODKOP_REMOVE_HTTPS_DNS_PROXY}"
  log "podkop_luci_ru_answer=$(podkop_luci_ru_answer)"
  log "podkop_remove_https_dns_proxy_answer=$(podkop_remove_https_dns_proxy_answer)"
  log "podkop_install_timeout_seconds=${PODKOP_INSTALL_TIMEOUT_SECONDS}"
  patched="/tmp/podkop-install-noninteractive.$$"
  podkop_output="/tmp/podkop-install-output.$$"
  rm -f "$patched" "$podkop_output"
  prepare_noninteractive_podkop_installer "$tmp" "$patched" || die "podkop_installer_noninteractive_patch_failed"
  if run_podkop_installer_with_timeout "$patched" "$podkop_output"; then
    podkop_rc=0
  else
    podkop_rc=$?
  fi
  if podkop_output_has_prompt "$podkop_output"; then
    log "interactive_prompt_detected=yes"
    log "podkop_install_status=podkop_install_noninteractive_failed"
    rm -f "$tmp" "$patched" "$podkop_output"
    die "podkop_install_noninteractive_failed"
  fi
  if [ "$podkop_rc" -eq 124 ]; then
    log "interactive_prompt_detected=unknown"
    log "podkop_install_timed_out=yes"
    log "podkop_install_status=timeout"
    rm -f "$tmp" "$patched" "$podkop_output"
    die "podkop_install_timeout"
  fi
  if [ "$podkop_rc" -ne 0 ]; then
    log "interactive_prompt_detected=no"
    log "podkop_install_exit_code=${podkop_rc}"
    log "podkop_install_status=failed"
    rm -f "$tmp" "$patched" "$podkop_output"
    die "podkop_install_failed"
  fi
  log "interactive_prompt_detected=no"
  log "podkop_install_status=completed"
  rm -f "$tmp" "$patched" "$podkop_output"
  podkop_installed || die "podkop_install_verify_failed"
  log_podkop_state
}

collect_enrollment_payload() {
  hostname_value="$(hostname 2>/dev/null || printf OpenWrt)"
  board_json="$(ubus call system board 2>/dev/null || printf '{}')"
  model="$(printf '%s\n' "$board_json" | sed -n 's/.*"model"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | sed -n '1p')"
  board="$(printf '%s\n' "$board_json" | sed -n 's/.*"board_name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | sed -n '1p')"
  . /etc/openwrt_release 2>/dev/null || true
  external_ip="$(fetch_stdout https://api.ipify.org)"
  wan_interface="$(ip route 2>/dev/null | awk '/^default/ {for(i=1;i<=NF;i++) if($i=="dev") print $(i+1); exit}')"
  has_podkop=0
  podkop_installed && has_podkop=1
  podkop_status="$(podkop_status_value)"
  cat <<EOF_PAYLOAD
enrollment_token=${ENROLLMENT_TOKEN}
token=${ENROLLMENT_TOKEN}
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
podkop_config_present=$(yes_no podkop_config_present)
podkop_package_installed=$(yes_no podkop_package_installed)
podkop_init_present=$(yes_no podkop_init_present)
podkop_running=$(yes_no podkop_running)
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
  router_token="$(json_string_value router_token "$response_file")"
  [ -n "$router_token" ] || router_token="$(json_string_value agent_token "$response_file")"
  poll_interval="$(json_string_value polling_interval "$response_file")"
  rm -f "$response_file"
  [ -n "$router_id" ] || die "enrollment_router_id_missing"
  [ -n "$router_token" ] || die "enrollment_router_token_missing"
  case "${poll_interval:-}" in ''|*[!0-9]*) poll_interval=8 ;; esac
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
ROUTER_TOKEN=${router_token}
POLL_INTERVAL=${poll_interval}
APPLY_TIMEOUT_SECONDS=180
PODKOP_RESTART_TIMEOUT_SECONDS=45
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
    printf 'inbound_ssh_required=no\n'
  } > /etc/vpn-agent/install-state
  chmod 600 /etc/vpn-agent/install-state
}

report_install_result() {
  health_out="$1"
  raw_health_status="$(value_from_text STATUS "$health_out")"
  health_status="$(install_stage_status_value "${raw_health_status:-unknown}")"
  sing_box_status="$(value_from_text SING_BOX_STATUS "$health_out")"
  listener_2080="$(value_from_text LISTENER_2080 "$health_out")"
  backend_health="$(value_from_text BACKEND_HEALTH "$health_out")"
  podkop_status="$(podkop_status_value)"
  [ -n "$health_status" ] || health_status="unknown"
  [ -n "$raw_health_status" ] || raw_health_status="unknown"
  [ -n "$sing_box_status" ] || sing_box_status="unknown"
  body="router_id=${router_id}
event=router_install_result
status=${health_status}
health_status=${health_status}
raw_health_status=${raw_health_status}
profile_path_status=${raw_health_status}
install_stage_status=${health_status}
profile_assigned=${PROFILE_ASSIGNED}
podkop_status=${podkop_status}
podkop_config_present=$(yes_no podkop_config_present)
podkop_package_installed=$(yes_no podkop_package_installed)
podkop_init_present=$(yes_no podkop_init_present)
podkop_running=$(yes_no podkop_running)
sing_box_status=${sing_box_status}
listener_2080=${listener_2080}
backend_health=${backend_health}
agent_version=0.1.0
channel=${CHANNEL}
inbound_ssh_required=no
network_firewall_wan_changes=no"
  if have_cmd curl; then
    if curl -fsS --max-time 20 -X POST -H "Authorization: Bearer ${router_token}" -H 'Content-Type: text/plain' --data-binary "$body" "${PANEL_URL}/api/router/install-result" >/dev/null 2>&1; then
      INSTALL_RESULT_REPORTED="yes"
    else
      INSTALL_RESULT_REPORTED="no"
    fi
    return
  fi
  if wget -qO- -T 20 --header="Authorization: Bearer ${router_token}" --header='Content-Type: text/plain' --post-data="$body" "${PANEL_URL}/api/router/install-result" >/dev/null 2>&1; then
    INSTALL_RESULT_REPORTED="yes"
  else
    INSTALL_RESULT_REPORTED="no"
  fi
}

log "status=cgnat_safe_installer"
log "dry_run=$DRY_RUN"
log "channel=$CHANNEL"
log "install_base_url=${INSTALL_BASE_URL}"
log "panel_url_configured=yes"
log "podkop_luci_ru=${PODKOP_LUCI_RU}"
log "podkop_remove_https_dns_proxy=${PODKOP_REMOVE_HTTPS_DNS_PROXY}"
log "podkop_install_timeout_seconds=${PODKOP_INSTALL_TIMEOUT_SECONDS}"
log "profile_assigned=${PROFILE_ASSIGNED}"
if [ -n "$ENROLLMENT_TOKEN" ]; then
  log "enrollment_token_present=yes"
else
  log "enrollment_token_present=no"
fi
log "inbound_ssh_required_after_install=no"
log "outbound_polling_model=yes"
log "network_firewall_wan_changes=no"

check_router_prerequisites
load_manifest
backup_stale_sing_box_config_if_needed
install_podkop_if_needed

if sing_box_present; then
  log "sing_box_verified=yes"
else
  log "sing_box_verified=no"
  [ "$DRY_RUN" -eq 1 ] || die "sing_box_not_installed_by_podkop"
fi

log_agent_state

if [ "$DRY_RUN" -eq 1 ]; then
  log "router_registered=no"
  log "registration=would_exchange_one_time_enrollment_token_for_router_token"
  log "vpn_agent_installed=planned"
  log "watchdog_installed=planned"
  log "services_enable_start=planned"
  log "healthcheck_result=not_run"
  log "install_stage_status=not_run"
  log "install_result_reported=no"
  log "final_status=dry_run_complete"
  exit 0
fi

if [ "$FORCE" -ne 1 ] && agent_installed; then
  log "already_installed=yes"
  die "vpn_agent_already_installed_use_force"
fi

register_router
install_agent_files
/etc/init.d/vpn-agent enable >/dev/null 2>&1 || true
/etc/init.d/vpn-agent-watchdog enable >/dev/null 2>&1 || true
/etc/init.d/vpn-agent restart >/dev/null 2>&1 || true
/etc/init.d/vpn-agent-watchdog restart >/dev/null 2>&1 || true
health_out="$(/usr/bin/vpn-agent-healthcheck 2>/dev/null || true)"
raw_health_status="$(value_from_text STATUS "$health_out")"
[ -n "$raw_health_status" ] || raw_health_status="unknown"
health_status="$(install_stage_status_value "$raw_health_status")"
report_install_result "$health_out"

log "router_registered=yes"
log "router_token_stored_root_only=yes"
log "podkop_config_present=$(yes_no podkop_config_present)"
log "podkop_package_installed=$(yes_no podkop_package_installed)"
log "podkop_init_present=$(yes_no podkop_init_present)"
log "podkop_running=$(yes_no podkop_running)"
log "podkop_installed=$(yes_no podkop_installed)"
log "sing_box_verified=$(sing_box_present && printf yes || printf no)"
log "vpn_agent_installed=yes"
log "watchdog_installed=yes"
log "agent_services_enabled=yes"
log "backend_reachable=${backend_reachable:-unknown}"
log "healthcheck_result=${health_status}"
log "raw_healthcheck_result=${raw_health_status}"
log "install_stage_status=${health_status}"
log "profile_assigned=${PROFILE_ASSIGNED}"
log "install_result_reported=${INSTALL_RESULT_REPORTED}"
log "network_firewall_wan_changes=no"
log "inbound_ssh_required_after_install=no"
log "final_status=installed_cgnat_safe"
