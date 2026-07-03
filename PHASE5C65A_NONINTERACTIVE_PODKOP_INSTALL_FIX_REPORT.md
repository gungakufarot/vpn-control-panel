# Phase 5C.6.5A Noninteractive Podkop Install Fix Report

Date: 2026-07-04

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Starting commit: `5aad0d7 Add clean lab router install prep report`
- Production deploy marker during prep: `fbeb820`
- Production backend version during prep: `0.5.1-observation`

## Summary

Status: PASS_WITH_CAVEATS.

The clean reset lab AX3000T dry-run passed, but the execute attempt was interrupted before enrollment because the mirrored Podkop installer entered an interactive prompt loop. Phase 5C.6.5A fixed the wrapper so the Podkop installer is patched into a temporary noninteractive copy, run under a timeout, and checked for prompt text before the router is enrolled.

No installer was executed by automation. No production router was touched. Phase 5D remains NO-GO.

## Clean Dry-Run Result

Operator-reported dry-run result: PASS.

Clean dry-run confirmed:

- `install_base_url=https://install.ulukman.top/staging`
- `manifest_fetch=ok`
- `manifest_publishable_execute=true`
- `sing_box_config_present=no`
- `sing_box_package_installed=no`
- `stale_sing_box_config_present=no`
- `podkop_config_present=no`
- `podkop_package_installed=no`
- `podkop_init_present=no`
- `stale_podkop_config_without_package=no`
- `vpn_agent_installed_current=no`
- `watchdog_installed_current=no`
- `router_registered=no`
- `network_firewall_wan_changes=no`
- `final_status=dry_run_complete`

## Interrupted Execute Failure

Operator ran execute on the same reset lab AX3000T using the fresh Phase 5C.6.5 token. The install was interrupted with Ctrl+C after the Podkop installer repeatedly printed:

```text
Введите y или n
```

The failed run did not reach EdgeLink enrollment.

## Root Cause

The Phase 5C.6.4 wrapper normalized `--podkop-luci-ru no` to the literal string `no` and piped that to the mirrored Podkop installer. The Podkop Russian LuCI prompt accepts only single-letter `y` or `n`, not `yes` or `no`. The unsupported `no` answer fell into the installer's default prompt branch and looped.

Additional issue: the old wrapper relied only on stdin piping and had no timeout or prompt-output detector. If the mirrored installer prompts unexpectedly, the wrapper could block or loop before failing.

Conclusion:

- The official/mirrored installer did not need to ignore stdin for this failure to happen.
- The EdgeLink wrapper flags were wrapper-level controls, not official Podkop installer flags.
- `--podkop-luci-ru no` was not enforced correctly because it was translated to `no` instead of `n`.

## Failed Enrollment And Backend State

Failed Phase 5C.6.5 enrollment id: `3f190afb-4677-4415-a19d-6d934948aaf5`.

Backend state before revocation:

- status: `active`
- used_at: unset
- router_id: unset
- token hash present: yes
- max_uses: `1`
- used_count: `0`
- router record created: no
- router token generated: no
- install-result audit since failed execute: `0`
- heartbeat audit since failed execute: `0`
- command polling audit since failed execute: `0`
- lab queued/running commands: `0` / `0`
- audit token-like hits: `0`
- audit raw access URL hits: `0`

Action taken:

- failed token revoked: yes
- failed token reused: no

## Lab Interrupted-State Interpretation

Operator-provided interrupted-state diagnostics were not available beyond the Podkop prompt-loop output. Because Ctrl+C happened during the package installer, the lab router may have partial Podkop, `sing-box`, opkg, config, or lock state.

Current safe interpretation:

- clean enough for retry without reset: no
- factory reset recommended before retry: yes
- alternate cleanup path: possible only after operator provides read-only diagnostics proving opkg is idle, locks are clear, and partial Podkop/`sing-box`/agent state is safe to remove

No lab router mutation was performed from the server.

## Noninteractive Podkop Install Fix

Updated `scripts/openwrt-install.sh`:

- Added `--podkop-install-timeout SECONDS`, default `900`.
- Added `podkop_luci_ru_answer`, mapping `yes` to `y` and `no` to `n`.
- Added `podkop_remove_https_dns_proxy_answer`, mapping `yes` to `y` and `no` to `n`.
- Added `prepare_noninteractive_podkop_installer`, which patches the verified mirrored Podkop installer into a temporary noninteractive copy before execution.
- Replaces the Russian LuCI prompt read with deterministic `RUS="y|n"`.
- Replaces the `https-dns-proxy` prompt read with deterministic `DNSPROXY="y|n"`.
- Blocks Podkop config-update prompt by default with `CONFIG_UPDATE="no"`.
- Added `run_podkop_installer_with_timeout` with a BusyBox-compatible fallback when `timeout` is unavailable.
- Added `podkop_output_has_prompt` to detect prompt text in installer output.

Fail-fast behavior:

- prompt detected: logs `interactive_prompt_detected=yes`, logs `podkop_install_status=podkop_install_noninteractive_failed`, exits with `error=podkop_install_noninteractive_failed`
- timeout: logs `podkop_install_timed_out=yes`, exits with `error=podkop_install_timeout`
- nonzero Podkop installer exit: exits with `error=podkop_install_failed`

Safety behavior:

- enrollment is not attempted unless Podkop install completes and verifies
- router token exchange is blocked if Podkop install fails
- `vpn-agent` and watchdog install/enable/start are blocked if Podkop install fails
- network/firewall/WAN safety declaration remains unchanged: `network_firewall_wan_changes=no`

## Regression Protection

Added `scripts/check-openwrt-installer-static.sh`.

The static check verifies:

- `--podkop-luci-ru` support exists
- `--podkop-remove-https-dns-proxy` support exists
- `--podkop-install-timeout` support exists
- noninteractive Podkop patch function exists
- timeout function exists
- prompt detector exists
- fail-fast marker `podkop_install_noninteractive_failed` exists
- old direct stdin-only Podkop pipe is absent
- main flow calls `install_podkop_if_needed` before `register_router`
- main flow calls `install_agent_files` only after `register_router`
- install-result reporting still tracks actual POST result

## Staging Artifact Status

Artifacts were rebuilt and republished to the existing staging install path only.

- installer: `https://install.ulukman.top/staging/openwrt.sh`
- manifest: `https://install.ulukman.top/staging/openwrt/stable/manifest.json`
- checksums: `https://install.ulukman.top/staging/checksums.stable.txt`
- staging root `/staging/`: HTTP `404`, no directory listing
- production root installer publish: not performed

Validation result:

- local artifact build: passed
- generated installer shell syntax: passed
- local artifact checksum validation: passed
- generated installer static check: passed
- artifact secret scan: passed
- placeholder domain scan: passed
- public staging URL fetch: passed
- public staging artifact comparison against local build: passed
- public staging checksum validation: passed
- public staging static check: passed
- `publishable_execute=true`: passed

Current staging hashes:

- `openwrt.sh`: `e6af843873992f1b17061861e9e00b03dc92e80b9ca6b6e4b8c04914c524bb4b`
- `manifest.json`: `81c12ec8edbf12b05b66cfcdbaa65f5a5a78b619f28f591d4ad215318858b389`
- `checksums.stable.txt`: `161f55695b5ef785a6009fa4f3f406857d8b221dc84cfd3b58853ff5d3570dd6`
- `podkop-install.sh`: `292da42b060f2eea935de80e3dd9ace4bb980a9559afb1af175f4468b7c9263f`

## Fresh Retry Enrollment

- created: yes
- enrollment id: `f6d7efea-a2c5-450f-b302-283ec14191d0`
- scope: `Lab / Installer Validation` / `Lab Router Site`
- router name: `Phase 5C.6.5A Retry Lab AX3000T OpenWrt 24.10.7`
- status: `active`, compatibility with deployed `fbeb820` backend
- desired future status after backend deploy: `pending`
- expires_at: `2026-07-04 00:04:17.293006+00:00`
- max_uses: `1`
- used_count before use: `0`
- router_id assigned before use: no
- token hash present: yes
- plaintext token committed: no
- plaintext token stored in this report: no
- plaintext token fragment found in enrollment text fields: `0`
- plaintext token fragment found in audit metadata: `0`
- old unused lab AX3000T tokens revoked before insertion: yes
- remaining old unused active/pending lab AX3000T tokens: `0`

Masked token form:

- `5C65A_AX3000T_Retry_***wF0`

Caveat:

- Production backend is still deployed at `fbeb820`. The safest compatible token status for that deployed backend is `active`. The desired production-like `pending` enrollment semantics require deploying the Phase 5C.6.1 backend changes first.

## Masked Retry Commands

The committed report stores only masked commands.

Dry-run command:

```text
wget -O /tmp/edgelink-install.sh https://install.ulukman.top/staging/openwrt.sh && sh /tmp/edgelink-install.sh --panel-url https://api.ulukman.top --enrollment-token '5C65A_AX3000T_Retry_***wF0' --channel stable --profile-assigned no --podkop-luci-ru no --podkop-remove-https-dns-proxy no --dry-run
```

Execute command, only after factory reset and dry-run pass:

```text
wget -O /tmp/edgelink-install.sh https://install.ulukman.top/staging/openwrt.sh && sh /tmp/edgelink-install.sh --panel-url https://api.ulukman.top --enrollment-token '5C65A_AX3000T_Retry_***wF0' --channel stable --profile-assigned no --podkop-luci-ru no --podkop-remove-https-dns-proxy no --execute
```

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

## Production Safety Readback

Production router DB readback after token/artifact work:

- last_healthcheck_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- router status: `podkop_running`
- podkop_status: `podkop_running`
- queued commands: `0`
- running commands: `0`
- stale queued/running commands: `0`
- open incidents: `0`
- warning incidents: `0`
- critical incidents: `0`
- provider refresh/PATCH audit count since failed execute window: `0`
- production router apply command count since failed execute window: `0`
- new production profile/config versions greater than `4`: `0`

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
- Broad automation enabled: no.
- Production DNS/WAN/firewall/network changed: no.
- Production root installer published: no.
- Phase 5D started: no.
- Plaintext enrollment token committed: no.
- Plaintext enrollment token stored in this report: no.

## Validation

Completed before final commit:

- `sh -n scripts/openwrt-install.sh`: passed
- `bash -n scripts/check-openwrt-installer-static.sh`: passed
- `bash scripts/check-openwrt-installer-static.sh scripts/openwrt-install.sh`: passed
- artifact builder: passed
- generated `openwrt.sh` syntax: passed
- generated `openwrt.sh` static check: passed
- artifact checksum validation: passed
- staging publish: passed
- public staging URL validation: passed
- public staging static check: passed
- staging root no-directory-listing check: passed
- artifact secret scan: passed
- placeholder scan: passed
- public export dry-run: passed with `secret_hits=0`, `private_hits=0`, `reconstruction_hits=0`, `source_map_hits=0`
- changed-file plaintext retry token scan: passed
- changed-file secret pattern scan: passed
- `git diff --check`: passed

Backend tests were not run because no backend code was changed.

## Recommendations

- Factory reset lab router before retry: yes.
- Dry-run after factory reset: GO.
- Execute after dry-run passes: GO for the separate lab AX3000T only.
- Lab profile assignment/apply: NO-GO until fixed clean install output and post-install verification are returned and reviewed.
- Production one-line install approval: NO-GO.
- Production root installer publish: NO-GO.
- Phase 5D: NO-GO.
