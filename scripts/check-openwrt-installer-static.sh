#!/usr/bin/env bash
set -euo pipefail

INSTALLER="${1:-scripts/openwrt-install.sh}"

require_text() {
  local needle="$1"
  if ! grep -Fq -- "$needle" "${INSTALLER}"; then
    printf 'missing_required_text=%s\n' "${needle}" >&2
    exit 1
  fi
}

line_number() {
  local pattern="$1"
  awk -v pattern="${pattern}" '$0 == pattern { print NR; exit }' "${INSTALLER}"
}

require_text '--podkop-luci-ru'
require_text '--podkop-remove-https-dns-proxy'
require_text '--podkop-install-timeout'
require_text 'prepare_noninteractive_podkop_installer'
require_text 'run_podkop_installer_with_timeout'
require_text 'podkop_output_has_prompt'
require_text 'podkop_luci_ru_answer'
require_text 'podkop_remove_https_dns_proxy_answer'
require_text 'podkop_install_noninteractive_failed'
require_text 'interactive_prompt_detected=yes'
require_text 'podkop_install_timeout'
require_text 'INSTALL_RESULT_REPORTED="no"'
require_text 'profile_path_failed|mixed_listener_missing|proxy_listener_missing|sing_box_down'

if grep -Fq 'printf '\''%s\n'\'' "$PODKOP_LUCI_RU" | sh "$tmp"' "${INSTALLER}"; then
  printf 'unsafe_direct_podkop_stdin_pipe=present\n' >&2
  exit 1
fi

podkop_call="$(line_number 'install_podkop_if_needed')"
register_call="$(line_number 'register_router')"
agent_call="$(line_number 'install_agent_files')"

if [[ -z "${podkop_call}" || -z "${register_call}" || -z "${agent_call}" ]]; then
  printf 'main_flow_line_detection=failed\n' >&2
  exit 1
fi

if (( podkop_call >= register_call )); then
  printf 'main_flow_order=invalid_podkop_after_register\n' >&2
  exit 1
fi

if (( register_call >= agent_call )); then
  printf 'main_flow_order=invalid_agent_before_register\n' >&2
  exit 1
fi

printf 'openwrt_installer_static_check=passed\n'
