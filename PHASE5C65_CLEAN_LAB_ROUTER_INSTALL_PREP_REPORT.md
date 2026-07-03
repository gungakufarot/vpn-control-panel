# Phase 5C.6.5 Clean Lab Router Install Prep Report

Date: 2026-07-03

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Starting commit: `ff8e1c4 Harden lab router install flow after validation`
- Production deploy marker during prep: `fbeb820`
- Production backend version during prep: `0.5.1-observation`

## Summary

Status: PASS.

The separate lab Xiaomi AX3000T has been factory reset to clean OpenWrt and is ready for clean installer validation. Phase 5C.6.5 prepared a fresh short-lived lab-only enrollment token, verified production safety, verified the current staging installer artifacts after `ff8e1c4`, and prepared masked dry-run, execute, and post-install verification commands.

No installer was executed by automation. No production router was used or contacted. Phase 5D remains NO-GO.

## Production Safety Readback

Production server state:

- deploy marker: `fbeb820`
- backend container: up and healthy
- frontend container: up
- postgres container: up and healthy
- redis container: up and healthy
- caddy container: up
- backend `/health`: `{"status":"ok"}`
- backend `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Production router DB readback:

- last_healthcheck_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- router status: `podkop_running`
- podkop_status: `podkop_running`
- last_seen_at: `2026-07-03 16:39:03.210845+00:00`

Production queues and incidents:

- queued commands: `0`
- running commands: `0`
- stale queued/running commands: `0`
- open incidents: `0`
- warning incidents: `0`
- critical incidents: `0`

Safety counters since Phase 5C.6.4 commit time `2026-07-03T15:30:44+00:00`:

- provider refresh/PATCH audit count: `0`
- production router apply command count: `0`
- new production profile/config versions greater than `4`: `0`

Automation guardrails:

- policy count: `1`
- dry_run_only: true
- kill_switch_enabled: true
- global_automation_enabled: false
- auto_refresh_allowed: false
- auto_push_allowed: false
- allowlists empty: yes
- active locks: `0`
- stuck locks: `0`

## Staging Artifact Status

Staging URLs verified:

- installer: `https://install.ulukman.top/staging/openwrt.sh`
- manifest: `https://install.ulukman.top/staging/openwrt/stable/manifest.json`
- checksums: `https://install.ulukman.top/staging/checksums.stable.txt`

Validation result:

- URL fetch: ok
- manifest required fields missing: `0`
- checksum validation: passed
- publishable_execute: `true`
- placeholder domains: absent
- artifact secret scan: passed
- generated installer shell syntax: passed
- installer base URL: `https://install.ulukman.top/staging`
- `--podkop-luci-ru` support: present
- `--podkop-remove-https-dns-proxy` support: present
- `--profile-assigned` support: present
- production root installer publish: not performed

Current staging hashes:

- `openwrt.sh`: `6a2b0d4987ff6c85917edda315b13ebf2802831062ca9c8319a348f6356cc571`
- `manifest.json`: `3bfda0127255fb219017fe2f3102cb5528693b49dfc1ce9fa7ad614e59530ffb`
- `checksums.stable.txt`: `8c1dae869371a0515178807e431cdf0ee3adc8ab1e0959bc5b42e1121140f4eb`

## Fresh Lab Enrollment

- created: yes
- enrollment id: `3f190afb-4677-4415-a19d-6d934948aaf5`
- scope: `Lab / Installer Validation` / `Lab Router Site`
- router name: `Clean Reset Lab AX3000T OpenWrt 24.10.7`
- status: `active`, compatibility with deployed `fbeb820` backend
- desired future status after backend deploy: `pending`
- expires_at: `2026-07-03 22:43:09.707260+00:00`
- max_uses: `1`
- used_count before use: `0`
- router_id assigned before use: no
- token hash present: yes
- plaintext token committed: no
- plaintext token stored in this report: no
- plaintext token found in enrollment text fields: `0`
- plaintext token found in audit metadata: `0`
- old unused lab AX3000T tokens revoked: yes, `1`
- remaining old unused active/pending lab AX3000T tokens: `0`

Masked token form:

- `5C65_Clean_AX3000T_***Y1fK`

Caveat:

- Production backend is still deployed at `fbeb820`. The safest compatible token status for that deployed backend is `active`. The desired production-like `pending` enrollment semantics require deploying the Phase 5C.6.1 backend changes first.

## Masked Dry-Run Command

The committed report stores only a masked command:

```text
wget -O /tmp/edgelink-install.sh https://install.ulukman.top/staging/openwrt.sh && sh /tmp/edgelink-install.sh --panel-url https://api.ulukman.top --enrollment-token '5C65_Clean_AX3000T_***Y1fK' --channel stable --profile-assigned no --podkop-luci-ru no --podkop-remove-https-dns-proxy no --dry-run
```

Expected dry-run output:

- `install_base_url=https://install.ulukman.top/staging`
- `manifest_fetch=ok`
- `manifest_publishable_execute=true`
- `openwrt_detected=yes`
- `package_manager=opkg`
- `dns_ok=1`
- `backend_reachable=1`
- `podkop_config_present=no`
- `podkop_package_installed=no`
- `podkop_init_present=no`
- `sing_box_verified=no`
- `vpn_agent_installed_current=no`
- `watchdog_installed_current=no`
- `router_registered=no`
- `network_firewall_wan_changes=no`
- `final_status=dry_run_complete`

## Masked Execute Command

The committed report stores only a masked command:

```text
wget -O /tmp/edgelink-install.sh https://install.ulukman.top/staging/openwrt.sh && sh /tmp/edgelink-install.sh --panel-url https://api.ulukman.top --enrollment-token '5C65_Clean_AX3000T_***Y1fK' --channel stable --profile-assigned no --podkop-luci-ru no --podkop-remove-https-dns-proxy no --execute
```

Expected execute output:

- no interactive Podkop Russian LuCI prompt
- no `https-dns-proxy` prompt hang
- Podkop installed
- `sing-box` installed by Podkop
- `sing_box_verified=yes`
- `router_registered=yes`
- `router_token_stored_root_only=yes`
- `vpn_agent_installed=yes`
- `watchdog_installed=yes`
- `agent_services_enabled=yes`
- `install_result_reported` reflects actual POST result
- `network_firewall_wan_changes=no`
- `final_status=installed_cgnat_safe`
- `install_stage_status=profile_pending` if no profile is assigned

## Post-Install Verification Command

Use this script-block command after execute mode completes. It does not print `/etc/vpn-agent/config`, router tokens, provider credentials, or raw access URLs.

```sh
cat > /tmp/edgelink-postinstall-verify.sh <<'EOF_VERIFY'
#!/bin/sh
set -u

echo "network_firewall_wan_changes=no"
if [ -f /etc/openwrt_release ]; then
  . /etc/openwrt_release 2>/dev/null || true
  echo "openwrt_detected=yes"
  echo "openwrt_version=${DISTRIB_RELEASE:-unknown}"
else
  echo "openwrt_detected=no"
fi

board_json="$(ubus call system board 2>/dev/null || printf '{}')"
echo "$board_json" | sed -n 's/.*"model"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/model=\1/p'
echo "$board_json" | sed -n 's/.*"board_name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/board_name=\1/p'
echo "kernel=$(uname -r 2>/dev/null || true)"
echo "arch=$(uname -m 2>/dev/null || true)"

opkg list-installed 2>/dev/null | awk '{print $1}' | grep -qx podkop && echo "podkop_package_installed=yes" || echo "podkop_package_installed=no"
[ -x /etc/init.d/podkop ] && echo "podkop_init_present=yes" || echo "podkop_init_present=no"
service podkop status >/dev/null 2>&1 && echo "podkop_status=running" || echo "podkop_status=not_running"

opkg list-installed 2>/dev/null | awk '{print $1}' | grep -qx sing-box && echo "sing_box_package_installed=yes" || echo "sing_box_package_installed=no"
pgrep -f sing-box >/dev/null 2>&1 && echo "sing_box_process=running" || echo "sing_box_process=not_running"
(ss -ltn 2>/dev/null || netstat -ltn 2>/dev/null || true) | grep -q '127.0.0.1:2080' && echo "listener_127001_2080=present" || echo "listener_127001_2080=missing"

[ -x /usr/bin/vpn-agent ] && echo "vpn_agent_script_present=yes" || echo "vpn_agent_script_present=no"
[ -x /etc/init.d/vpn-agent ] && echo "vpn_agent_init_present=yes" || echo "vpn_agent_init_present=no"
service vpn-agent status >/dev/null 2>&1 && echo "vpn_agent_status=running" || echo "vpn_agent_status=not_running"

[ -x /usr/bin/vpn-agent-watchdog ] && echo "watchdog_script_present=yes" || echo "watchdog_script_present=no"
[ -x /etc/init.d/vpn-agent-watchdog ] && echo "watchdog_init_present=yes" || echo "watchdog_init_present=no"
service vpn-agent-watchdog status >/dev/null 2>&1 && echo "watchdog_status=running" || echo "watchdog_status=not_running"

[ -f /etc/vpn-agent/config ] && echo "vpn_agent_config_present=yes" || echo "vpn_agent_config_present=no"

if wget -qO- -T 8 https://api.ulukman.top/health 2>/dev/null | grep -q 'ok'; then
  echo "backend_reachable=yes"
else
  echo "backend_reachable=no"
fi

if [ -f /tmp/vpn-agent.state ]; then
  echo "command_poll_state_present=yes"
  awk -F= '$1 == "LAST_POLL_AT" {print "last_poll_at=" $2}' /tmp/vpn-agent.state 2>/dev/null
  awk -F= '$1 == "LAST_POLL_STATUS" {print "last_poll_status=" $2}' /tmp/vpn-agent.state 2>/dev/null
else
  echo "command_poll_state_present=no"
fi

echo "secrets_printed=no"
EOF_VERIFY
chmod 700 /tmp/edgelink-postinstall-verify.sh
/tmp/edgelink-postinstall-verify.sh
```

## Safety

- Production router used: no.
- Production router touched: no.
- Production router SSH: no.
- Installer run by automation: no.
- Provider refresh/PATCH: no.
- Production router apply queued: no.
- Production profile/config version created: no.
- Scheduled refresh enabled: no.
- Mass push run: no.
- Active automation started: no.
- Production DNS/WAN/firewall/network changed: no.
- Production root installer published: no.
- Phase 5D started: no.
- Plaintext enrollment token committed: no.
- Plaintext enrollment token stored in this report: no.

## Validation

Completed before final commit:

- production safety readback: passed
- staging URL validation: passed
- manifest validation: passed
- checksum validation: passed
- `publishable_execute=true`: passed
- placeholder domain scan: passed
- artifact secret scan: passed
- generated installer shell syntax: passed
- public export dry-run: passed with `secret_hits=0`, `private_hits=0`, `reconstruction_hits=0`, `source_map_hits=0`
- report plaintext token scan: passed
- report secret pattern scan: passed
- `git diff --check`: passed

No installer code changed in this phase, so artifact builder and touched-script syntax checks are not required beyond generated installer syntax verification.

## Recommendations

- Operator clean dry-run: GO.
- Operator execute after dry-run passes: GO for the separate lab AX3000T only.
- Lab profile assignment/apply: NO-GO until dry-run, execute output, and post-install verification are returned and reviewed. It may become a lab-only next step after clean install verification.
- Production one-line install approval: NO-GO.
- Production root installer publish: NO-GO.
- Phase 5D: NO-GO.
