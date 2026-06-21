#!/usr/bin/env bash
set -euo pipefail

APPLY="no"
if [[ "${1:-}" == "--apply" ]]; then
  APPLY="yes"
fi

if [[ -z "${TIMEWEB_API_TOKEN:-}" ]]; then
  printf 'TIMEWEB_API_TOKEN is required in environment.\n' >&2
  exit 1
fi

CURRENT_IP="${CURRENT_IP:-$(curl -4 -fsS --max-time 15 https://api.ipify.org)}"
API_BASE="https://api.timeweb.cloud/api/v1"
DOMAIN="auto.ulukman.top"

record_json="$(curl -fsS --max-time 20 -H "Authorization: Bearer ${TIMEWEB_API_TOKEN}" "${API_BASE}/domains/${DOMAIN}/dns-records")"
record_id="$(printf '%s' "${record_json}" | jq -r '.dns_records[] | select(.type == "A") | .id' | head -n 1)"
record_ip="$(printf '%s' "${record_json}" | jq -r '.dns_records[] | select(.type == "A") | .data.value' | head -n 1)"

printf 'Current server IP: %s\n' "${CURRENT_IP}"
printf 'Timeweb %s A record: %s (id=%s)\n' "${DOMAIN}" "${record_ip}" "${record_id}"

if [[ "${CURRENT_IP}" == "${record_ip}" ]]; then
  printf 'No DNS change needed.\n'
  exit 0
fi

printf 'DRY RUN: would update %s A from %s to %s.\n' "${DOMAIN}" "${record_ip}" "${CURRENT_IP}"

if [[ "${APPLY}" != "yes" ]]; then
  exit 0
fi

if [[ "${CONFIRM_TIMEWEB_DNS_APPLY:-no}" != "yes" ]]; then
  printf 'Refusing --apply without CONFIRM_TIMEWEB_DNS_APPLY=yes.\n' >&2
  exit 1
fi

printf 'Applying DNS update is intentionally not implemented until Timeweb update payload is verified in a separate maintenance window.\n' >&2
exit 1
