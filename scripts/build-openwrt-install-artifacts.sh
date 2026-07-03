#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR="${OUTPUT_DIR:-${ROOT_DIR}/dist/openwrt-install}"
INSTALL_BASE_URL="${INSTALL_BASE_URL:-https://install.example-control.test}"
CHANNEL="${CHANNEL:-stable}"
VERSION="${VERSION:-0.5.1-observation}"
PODKOP_INSTALLER_FILE="${PODKOP_INSTALLER_FILE:-}"

usage() {
  cat <<'EOF_USAGE'
Usage: scripts/build-openwrt-install-artifacts.sh [options]

Build install-domain artifacts for OpenWrt lab/release publishing.

Environment/options:
  OUTPUT_DIR=path                Output directory. Default: dist/openwrt-install.
  INSTALL_BASE_URL=url           Published install base URL.
  CHANNEL=stable|beta            Channel. Default: stable.
  VERSION=value                  Artifact version label.
  PODKOP_INSTALLER_FILE=path     Mirrored/pinned Podkop installer file to include.
  -h, --help                     Show help.

The generated manifest is publishable for execute-mode only when PODKOP_INSTALLER_FILE is provided.
EOF_USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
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

case "${CHANNEL}" in
  stable|beta) ;;
  *)
    printf 'error=invalid_channel\n' >&2
    exit 2
    ;;
esac

INSTALL_BASE_URL="${INSTALL_BASE_URL%/}"
ARTIFACT_DIR="${OUTPUT_DIR}/openwrt/${CHANNEL}"
mkdir -p "${ARTIFACT_DIR}"

copy_artifact() {
  local source="$1"
  local name="$2"
  cp "${source}" "${ARTIFACT_DIR}/${name}"
  chmod 0644 "${ARTIFACT_DIR}/${name}"
}

sha256_file() {
  sha256sum "$1" | awk '{print $1}'
}

copy_artifact "${ROOT_DIR}/scripts/openwrt/vpn-agent" "vpn-agent"
copy_artifact "${ROOT_DIR}/scripts/openwrt/vpn-agent-apply" "vpn-agent-apply"
copy_artifact "${ROOT_DIR}/scripts/openwrt/vpn-agent-healthcheck" "vpn-agent-healthcheck"
copy_artifact "${ROOT_DIR}/scripts/openwrt/vpn-agent-watchdog" "vpn-agent-watchdog"
copy_artifact "${ROOT_DIR}/scripts/openwrt/vpn-agent.init" "vpn-agent.init"
copy_artifact "${ROOT_DIR}/scripts/openwrt/vpn-agent-watchdog.init" "vpn-agent-watchdog.init"
copy_artifact "${ROOT_DIR}/scripts/openwrt-healthcheck.sh" "openwrt-healthcheck.sh"
copy_artifact "${ROOT_DIR}/scripts/openwrt-uninstall.sh" "openwrt-uninstall.sh"
awk -v install_base_url="${INSTALL_BASE_URL}" '
  /^INSTALL_BASE_URL="\$\{INSTALL_BASE_URL:-/ {
    print "INSTALL_BASE_URL=\"${INSTALL_BASE_URL:-" install_base_url "}\""
    next
  }
  { print }
' "${ROOT_DIR}/scripts/openwrt-install.sh" > "${OUTPUT_DIR}/openwrt.sh"
chmod 0644 "${OUTPUT_DIR}/openwrt.sh"

podkop_sha=""
podkop_url="${INSTALL_BASE_URL}/openwrt/${CHANNEL}/podkop-install.sh"
publishable="false"
if [[ -n "${PODKOP_INSTALLER_FILE}" ]]; then
  if [[ ! -f "${PODKOP_INSTALLER_FILE}" ]]; then
    printf 'error=podkop_installer_file_missing\n' >&2
    exit 1
  fi
  copy_artifact "${PODKOP_INSTALLER_FILE}" "podkop-install.sh"
  podkop_sha="$(sha256_file "${ARTIFACT_DIR}/podkop-install.sh")"
  publishable="true"
fi

cat > "${ARTIFACT_DIR}/manifest.json" <<EOF_MANIFEST
{
  "name": "edgelink-openwrt-installer",
  "version": "${VERSION}",
  "channel": "${CHANNEL}",
  "generated_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "publishable_execute": "${publishable}",
  "checksums_url": "${INSTALL_BASE_URL}/checksums.${CHANNEL}.txt",
  "podkop_install_url": "${podkop_url}",
  "podkop_install_sha256": "${podkop_sha}",
  "openwrt_healthcheck_url": "${INSTALL_BASE_URL}/openwrt/${CHANNEL}/openwrt-healthcheck.sh",
  "openwrt_healthcheck_sha256": "$(sha256_file "${ARTIFACT_DIR}/openwrt-healthcheck.sh")",
  "openwrt_uninstall_url": "${INSTALL_BASE_URL}/openwrt/${CHANNEL}/openwrt-uninstall.sh",
  "openwrt_uninstall_sha256": "$(sha256_file "${ARTIFACT_DIR}/openwrt-uninstall.sh")",
  "vpn_agent_url": "${INSTALL_BASE_URL}/openwrt/${CHANNEL}/vpn-agent",
  "vpn_agent_sha256": "$(sha256_file "${ARTIFACT_DIR}/vpn-agent")",
  "vpn_agent_apply_url": "${INSTALL_BASE_URL}/openwrt/${CHANNEL}/vpn-agent-apply",
  "vpn_agent_apply_sha256": "$(sha256_file "${ARTIFACT_DIR}/vpn-agent-apply")",
  "vpn_agent_healthcheck_url": "${INSTALL_BASE_URL}/openwrt/${CHANNEL}/vpn-agent-healthcheck",
  "vpn_agent_healthcheck_sha256": "$(sha256_file "${ARTIFACT_DIR}/vpn-agent-healthcheck")",
  "vpn_agent_watchdog_url": "${INSTALL_BASE_URL}/openwrt/${CHANNEL}/vpn-agent-watchdog",
  "vpn_agent_watchdog_sha256": "$(sha256_file "${ARTIFACT_DIR}/vpn-agent-watchdog")",
  "vpn_agent_init_url": "${INSTALL_BASE_URL}/openwrt/${CHANNEL}/vpn-agent.init",
  "vpn_agent_init_sha256": "$(sha256_file "${ARTIFACT_DIR}/vpn-agent.init")",
  "vpn_agent_watchdog_init_url": "${INSTALL_BASE_URL}/openwrt/${CHANNEL}/vpn-agent-watchdog.init",
  "vpn_agent_watchdog_init_sha256": "$(sha256_file "${ARTIFACT_DIR}/vpn-agent-watchdog.init")"
}
EOF_MANIFEST

(
  cd "${OUTPUT_DIR}"
  sha256sum openwrt.sh openwrt/${CHANNEL}/* > "checksums.${CHANNEL}.txt"
)

printf 'artifact_dir=%s\n' "${ARTIFACT_DIR}"
printf 'openwrt_sh=%s\n' "${OUTPUT_DIR}/openwrt.sh"
printf 'manifest=%s\n' "${ARTIFACT_DIR}/manifest.json"
printf 'checksums=%s\n' "${OUTPUT_DIR}/checksums.${CHANNEL}.txt"
printf 'publishable_execute=%s\n' "${publishable}"
if [[ "${publishable}" != "true" ]]; then
  printf 'warning=podkop_installer_file_missing_manifest_is_dry_run_only\n'
fi
