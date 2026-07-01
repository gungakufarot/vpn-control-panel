#!/bin/sh
set -eu

DRY_RUN=1
REMOVE_PODKOP=0

usage() {
  cat <<'EOF_USAGE'
Usage: scripts/openwrt-uninstall.sh [--dry-run] [--execute] [--remove-podkop]

Default removes only EdgeLink agent/watchdog files in dry-run preview.
Podkop and sing-box are left intact unless --remove-podkop is explicitly passed.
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

run_or_print() {
  if [ "$DRY_RUN" -eq 1 ]; then
    printf 'would_run=%s\n' "$*"
  else
    "$@" || true
  fi
}

printf 'dry_run=%s\n' "$DRY_RUN"
printf 'remove_podkop=%s\n' "$REMOVE_PODKOP"

BACKUP_DIR="/etc/vpn-agent/backups/uninstall-$(date -u +%Y%m%d-%H%M%S 2>/dev/null || date +%Y%m%d-%H%M%S)"
if [ "$DRY_RUN" -eq 0 ]; then
  mkdir -p "$BACKUP_DIR"
  cp /etc/vpn-agent/config "$BACKUP_DIR/config.before" 2>/dev/null || true
  cp /usr/bin/vpn-agent "$BACKUP_DIR/vpn-agent.before" 2>/dev/null || true
  cp /usr/bin/vpn-agent-watchdog "$BACKUP_DIR/vpn-agent-watchdog.before" 2>/dev/null || true
fi

run_or_print /etc/init.d/vpn-agent stop
run_or_print /etc/init.d/vpn-agent disable
run_or_print rm -f /usr/bin/vpn-agent /usr/bin/vpn-agent-apply /usr/bin/vpn-agent-healthcheck /usr/bin/vpn-agent-watchdog

if [ "$REMOVE_PODKOP" -eq 1 ]; then
  printf 'podkop_cleanup=explicit_requested\n'
  run_or_print /etc/init.d/podkop stop
  printf 'podkop_package_removal=manual_review_required\n'
else
  printf 'podkop_left_intact=yes\n'
fi

printf 'network_firewall_wan_changes=no\n'
printf 'final_status=complete\n'
