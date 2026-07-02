#!/bin/sh
set -eu

DRY_RUN=1
REMOVE_PODKOP=0
YES=0

usage() {
  cat <<'EOF_USAGE'
Usage: scripts/openwrt-uninstall.sh [--dry-run] [--execute] [--yes] [--remove-podkop]

Default mode is dry-run. Execute mode removes only EdgeLink agent/watchdog files unless
--remove-podkop is explicitly passed. Podkop and sing-box are left intact by default.
WAN/firewall/network are never reset by this script.
EOF_USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --execute)
      DRY_RUN=0
      shift
      ;;
    --remove-podkop)
      REMOVE_PODKOP=1
      shift
      ;;
    --yes)
      YES=1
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

confirm_execute() {
  [ "$DRY_RUN" -eq 0 ] || return 0
  [ "$YES" -eq 1 ] && return 0
  printf 'This will remove EdgeLink vpn-agent/watchdog files from this router. Type REMOVE to continue: '
  read answer
  [ "$answer" = "REMOVE" ] || exit 1
}

run_or_print() {
  if [ "$DRY_RUN" -eq 1 ]; then
    printf 'would_run=%s\n' "$*"
  else
    "$@" || true
  fi
}

printf 'dry_run=%s\n' "$DRY_RUN"
printf 'remove_podkop=%s\n' "$REMOVE_PODKOP"
printf 'network_firewall_wan_changes=no\n'
printf 'secrets_printed=no\n'

confirm_execute

BACKUP_DIR="/etc/vpn-agent/backups/uninstall-$(date -u +%Y%m%d-%H%M%S 2>/dev/null || date +%Y%m%d-%H%M%S)"
if [ "$DRY_RUN" -eq 0 ]; then
  mkdir -p "$BACKUP_DIR"
  chmod 700 /etc/vpn-agent /etc/vpn-agent/backups "$BACKUP_DIR" 2>/dev/null || true
  cp /etc/vpn-agent/config "$BACKUP_DIR/config.before" 2>/dev/null || true
  cp /etc/vpn-agent/install-state "$BACKUP_DIR/install-state.before" 2>/dev/null || true
  cp /usr/bin/vpn-agent "$BACKUP_DIR/vpn-agent.before" 2>/dev/null || true
  cp /usr/bin/vpn-agent-apply "$BACKUP_DIR/vpn-agent-apply.before" 2>/dev/null || true
  cp /usr/bin/vpn-agent-healthcheck "$BACKUP_DIR/vpn-agent-healthcheck.before" 2>/dev/null || true
  cp /usr/bin/vpn-agent-watchdog "$BACKUP_DIR/vpn-agent-watchdog.before" 2>/dev/null || true
  cp /etc/init.d/vpn-agent "$BACKUP_DIR/vpn-agent.init.before" 2>/dev/null || true
  cp /etc/init.d/vpn-agent-watchdog "$BACKUP_DIR/vpn-agent-watchdog.init.before" 2>/dev/null || true
  chmod 600 "$BACKUP_DIR"/* 2>/dev/null || true
  printf 'backup_dir=%s\n' "$BACKUP_DIR"
else
  printf 'backup_dir=planned\n'
fi

run_or_print /etc/init.d/vpn-agent stop
run_or_print /etc/init.d/vpn-agent disable
run_or_print /etc/init.d/vpn-agent-watchdog stop
run_or_print /etc/init.d/vpn-agent-watchdog disable
run_or_print rm -f /usr/bin/vpn-agent /usr/bin/vpn-agent-apply /usr/bin/vpn-agent-healthcheck /usr/bin/vpn-agent-watchdog
run_or_print rm -f /etc/init.d/vpn-agent /etc/init.d/vpn-agent-watchdog
run_or_print rm -f /etc/vpn-agent/config /etc/vpn-agent/install-state

if [ "$REMOVE_PODKOP" -eq 1 ]; then
  printf 'podkop_cleanup=explicit_requested\n'
  if [ "$DRY_RUN" -eq 0 ] && [ "$YES" -ne 1 ]; then
    printf 'Podkop removal requires --yes.\n' >&2
    exit 1
  fi
  run_or_print /etc/init.d/podkop stop
  if command -v opkg >/dev/null 2>&1; then
    run_or_print opkg remove podkop luci-app-podkop luci-i18n-podkop-ru
  elif command -v apk >/dev/null 2>&1; then
    run_or_print apk del podkop luci-app-podkop luci-i18n-podkop-ru
  else
    printf 'podkop_package_removal=package_manager_missing\n'
  fi
else
  printf 'podkop_left_intact=yes\n'
fi

printf 'final_status=complete\n'
