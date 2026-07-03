# Phase 5C.6.3 Lab Router Cleanup And Controlled Install Prep Report

Date: 2026-07-03

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Starting commit: `8fb9c6a Fix staging OpenWrt installer base URL`
- Production deploy marker: `fbeb820`

## Summary

Status: PARTIAL.

The lab AX3000T dirty-state cleanup and controlled real-install preparation are ready for operator execution. The installer detection bug was fixed, staging artifacts were rebuilt and republished, and a fresh one-time lab execute enrollment was created.

Partial caveat: the deployed backend remains at `fbeb820`, whose enrollment endpoint accepts only `status=active` tokens and returns `agent_token`. For a real lab execute against the current production API, the fresh token was created as short-lived `active` instead of `pending`, and the installer was made compatible with the legacy `agent_token` response. This deviates from the desired post-5C.6.1 `pending` token semantics but keeps the lab execute command functional without deploying backend changes in this phase.

No installer was executed by automation. No lab-router `--execute` command was run. Production router was not used or contacted.

## Lab Router Inventory Summary

The operator-reported lab router is a separate Xiaomi AX3000T, not the production router.

OpenWrt:

- release: `24.10.7`
- model: `Xiaomi Mi Router AX3000T`
- board_name: `xiaomi,mi-router-ax3000t`
- target: `mediatek/filogic`
- arch: `aarch64_cortex-a53`
- kernel: `6.6.141`

Podkop:

- `/etc/config/podkop`: present, mode `600`, date `Jun 25 16:55`
- package listing: no Podkop package confirmed
- init service: not found/no status output
- `/usr/bin/podkop`: not found
- interpretation: stale Podkop config exists, but Podkop package/service is not confirmed installed

sing-box:

- package listing: no sing-box package confirmed
- process: not running
- listener `127.0.0.1:2080`: absent
- interpretation: sing-box missing/not running

EdgeLink:

- `/etc/init.d/vpn-agent`: present, old date
- `/usr/bin/vpn-agent`: present, old date
- `/usr/bin/vpn-agent-apply`: present, old date
- `/usr/bin/vpn-agent-watchdog`: absent
- `/etc/init.d/vpn-agent-watchdog`: absent
- `/etc/vpn-agent/config`: present, contents not printed
- interpretation: old partial EdgeLink/vpn-agent installation exists

## Dirty State Interpretation

- Podkop config only: yes.
- Podkop package installed: no evidence.
- Podkop init installed: no evidence.
- Podkop running: no evidence.
- sing-box installed/running: no.
- old EdgeLink files present: yes.
- cleanup required before real install: yes.

## Chosen Cleanup Strategy

Strategy: Option A.

Reason:

- The router has a stale `/etc/config/podkop` but no confirmed Podkop package/init/binary.
- The router has old partial EdgeLink files but no complete current watchdog install.
- A clean preinstall backup plus removal/move of only known stale EdgeLink files avoids relying on `--force` to overwrite unknown old state.
- Moving the stale Podkop config only when Podkop package/init are missing prevents deleting or overwriting a real Podkop install.
- After cleanup, normal installer `--execute` can run without `--force`.

## Installer Detection Fix

Updated `scripts/openwrt-install.sh` so Podkop config alone is no longer treated as installed.

New/updated detection outputs:

- `podkop_config_present=yes/no`
- `podkop_package_installed=yes/no`
- `podkop_init_present=yes/no`
- `podkop_running=yes/no`
- `podkop_installed=yes/no`, now means package/init/binary presence, not config-only
- `stale_podkop_config_without_package=yes/no`
- `vpn_agent_script_present=yes/no`
- `vpn_agent_apply_script_present=yes/no`
- `vpn_agent_init_present=yes/no`
- `vpn_agent_config_present=yes/no`
- `vpn_agent_install_state_present=yes/no`
- `vpn_agent_installed_current=yes/no`, based on current install-state when possible
- `watchdog_script_present=yes/no`
- `watchdog_init_present=yes/no`
- `watchdog_installed_current=yes/no`

Installer compatibility fix:

- Enrollment payload sends both `enrollment_token` and legacy `token`.
- Enrollment response prefers `router_token` and falls back to legacy `agent_token`.
- Stored local config still uses `ROUTER_TOKEN`.

## Staging Artifact Status

Artifacts were rebuilt and republished to the existing staging install path:

- install URL: `https://install.ulukman.top/staging/openwrt.sh`
- manifest URL: `https://install.ulukman.top/staging/openwrt/stable/manifest.json`
- checksums URL: `https://install.ulukman.top/staging/checksums.stable.txt`

Build context:

```text
OUTPUT_DIR=/tmp/opencode/phase5c63-openwrt-artifacts
INSTALL_BASE_URL=https://install.ulukman.top/staging
CHANNEL=stable
PODKOP_INSTALLER_FILE=install-artifacts/sources/podkop-install.sh
```

Validation:

- publishable_execute: `true`
- manifest validation: passed
- missing manifest fields: `0`
- checksum validation: passed
- artifact shell syntax: passed
- artifact secret scan: passed
- public URL checksum verification: passed
- artifact total size: `65616` bytes

Key SHA256 values:

- `openwrt.sh`: `7f6ed9ee13bf6551e9d74cf4f6c97c773df465afb52232a9ca1f379f67909a04`
- `manifest.json`: `2ba5ab290f282dd746dd34c34b0c6408e76efa5ff47765d54ac094812a9bd826`
- `checksums.stable.txt`: `5164cb893f9cd8380610c0df57d978aa181800b76187b4497e39385122261db8`
- `podkop-install.sh`: `292da42b060f2eea935de80e3dd9ace4bb980a9559afb1af175f4468b7c9263f`

## Fresh Execute Enrollment

- created: yes
- enrollment id: `00a15468-524e-4980-a725-54661d690560`
- scope: `Lab / Installer Validation` / `Lab Router Site`
- router name: `Lab AX3000T OpenWrt 24.10.7`
- status: `active`, compatibility with deployed `fbeb820` backend
- desired future status after backend deploy: `pending`
- max_uses: `1`
- used_count: `0`
- router_id assigned: no
- router_token generated: no
- expires_at: `2026-07-04T01:29:10.218426+00:00`
- previous dry-run enrollment revoked if still pending/active: yes
- plaintext token stored in this report: no
- plaintext token committed to git: no

Token masked form:

- `5C63_Execute_***Z1cB0wY`

## Operator Cleanup Command

This command is safe to store because it contains no secrets and does not print config contents:

```sh
sh -c 'set -eu; TS=$(date -u +%Y%m%d-%H%M%S 2>/dev/null || date +%Y%m%d-%H%M%S); B="/root/edgelink-lab-preinstall-backup-$TS"; mkdir -p "$B"; chmod 700 "$B"; echo "backup_dir=$B"; if [ -x /etc/init.d/vpn-agent ]; then /etc/init.d/vpn-agent stop >/dev/null 2>&1 || true; /etc/init.d/vpn-agent disable >/dev/null 2>&1 || true; fi; if [ -x /etc/init.d/vpn-agent-watchdog ]; then /etc/init.d/vpn-agent-watchdog stop >/dev/null 2>&1 || true; /etc/init.d/vpn-agent-watchdog disable >/dev/null 2>&1 || true; fi; for p in /etc/vpn-agent /usr/bin/vpn-agent /usr/bin/vpn-agent-apply /usr/bin/vpn-agent-watchdog /etc/init.d/vpn-agent /etc/init.d/vpn-agent-watchdog; do if [ -e "$p" ]; then n=$(printf "%s" "$p" | sed "s#^/##; s#/#_#g"); mv "$p" "$B/$n"; echo "moved=$p"; fi; done; PODKOP_PKG=0; opkg list-installed 2>/dev/null | awk "{print \$1}" | grep -qx podkop && PODKOP_PKG=1 || true; PODKOP_INIT=0; [ -x /etc/init.d/podkop ] && PODKOP_INIT=1 || true; if [ "$PODKOP_PKG" = 0 ] && [ "$PODKOP_INIT" = 0 ] && [ -f /etc/config/podkop ]; then mv /etc/config/podkop "$B/etc_config_podkop.stale"; echo "stale_podkop_config_moved=yes"; else echo "stale_podkop_config_moved=no"; fi; chmod -R go-rwx "$B" 2>/dev/null || true; echo "network_firewall_wan_changes=no"; echo "cleanup_status=complete"'
```

## Operator Execute Command

The committed report stores only a masked command:

```text
wget -O /tmp/edgelink-install.sh https://install.ulukman.top/staging/openwrt.sh && sh /tmp/edgelink-install.sh --panel-url https://api.ulukman.top --enrollment-token '5C63_Execute_***Z1cB0wY' --channel stable --execute
```

Only run the unmasked execute command after the cleanup command completes successfully.

## Post-Install Verification Command

Read-only operator command for after execute:

```sh
sh -c 'set -u; echo "network_firewall_wan_changes=no"; . /etc/openwrt_release 2>/dev/null || true; echo "openwrt_version=${DISTRIB_RELEASE:-unknown}"; ubus call system board 2>/dev/null | sed -n "s/.*\"model\"[[:space:]]*:[[:space:]]*\"\([^\"]*\)\".*/model=\1/p; s/.*\"board_name\"[[:space:]]*:[[:space:]]*\"\([^\"]*\)\".*/board=\1/p"; echo "kernel=$(uname -r 2>/dev/null || true)"; echo "arch=$(uname -m 2>/dev/null || true)"; opkg list-installed 2>/dev/null | awk "{print \$1}" | grep -qx podkop && echo "podkop_package_installed=yes" || echo "podkop_package_installed=no"; [ -x /etc/init.d/podkop ] && echo "podkop_init_present=yes" || echo "podkop_init_present=no"; service podkop status >/dev/null 2>&1 && echo "podkop_status=running" || echo "podkop_status=not_running"; opkg list-installed 2>/dev/null | awk "{print \$1}" | grep -qx sing-box && echo "sing_box_package_installed=yes" || echo "sing_box_package_installed=no"; pgrep -f sing-box >/dev/null 2>&1 && echo "sing_box_process=running" || echo "sing_box_process=not_running"; (ss -ltn 2>/dev/null || netstat -ltn 2>/dev/null || true) | grep -q "127.0.0.1:2080" && echo "listener_127001_2080=present" || echo "listener_127001_2080=missing"; [ -x /usr/bin/vpn-agent ] && echo "vpn_agent_script_present=yes" || echo "vpn_agent_script_present=no"; [ -x /etc/init.d/vpn-agent ] && echo "vpn_agent_init_present=yes" || echo "vpn_agent_init_present=no"; service vpn-agent status >/dev/null 2>&1 && echo "vpn_agent_status=running" || echo "vpn_agent_status=not_running"; [ -x /usr/bin/vpn-agent-watchdog ] && echo "watchdog_script_present=yes" || echo "watchdog_script_present=no"; [ -x /etc/init.d/vpn-agent-watchdog ] && echo "watchdog_init_present=yes" || echo "watchdog_init_present=no"; service vpn-agent-watchdog status >/dev/null 2>&1 && echo "watchdog_status=running" || echo "watchdog_status=not_running"; [ -f /etc/vpn-agent/config ] && echo "vpn_agent_config_present=yes" || echo "vpn_agent_config_present=no"; wget -qO- -T 8 https://api.ulukman.top/health 2>/dev/null | grep -q ok && echo "backend_reachable=yes" || echo "backend_reachable=no"; if [ -f /tmp/vpn-agent.state ]; then awk -F= "/^LAST_POLL_/ {print}" /tmp/vpn-agent.state; else echo "command_poll_state_present=no"; fi; echo "secrets_printed=no"'
```

## Safety

- Production router used: no.
- Production router SSH: no.
- Lab router installer executed by automation: no.
- `--execute` run by automation: no.
- Podkop installed by automation: no.
- sing-box installed by automation: no.
- vpn-agent/watchdog enabled by automation: no.
- WAN/firewall/network changed by automation: no.
- Provider refresh/PATCH: no.
- Production router apply queued: no.
- Production profile/config version created: no.
- Scheduled refresh enabled: no.
- Mass push run: no.
- Active automation started: no.
- Phase 5D started: no.

## Validation

Completed before final commit:

- shell syntax: passed
- artifact builder: passed
- manifest validation: passed
- checksum validation: passed
- public staging URL validation: passed
- artifact secret scan: passed
- public export dry-run: passed with `secret_hits=0`, `private_hits=0`, `reconstruction_hits=0`, `source_map_hits=0`
- changed-file secret scan: passed
- plaintext execute token hits in changed files: `0`
- `git diff --check`: passed

Backend tests were not run because no backend code was changed in this phase.

## Caveats

- Fresh execute token status is `active`, not `pending`, due deployed backend `fbeb820` compatibility.
- Desired `pending` token semantics require deploying the Phase 5C.6.1 backend enrollment changes before future production-like enrollment flows.
- The pinned Podkop installer still downloads Podkop release packages/default config from GitHub runtime endpoints unless those dependencies are mirrored or explicitly accepted.
- Real lab install remains operator-run only.

## Recommendations

- Cleanup command: GO.
- Lab real install after cleanup: GO for this separate lab router only, using the provided execute command and no production router.
- Install-domain production root publish: NO-GO.
- Phase 5D: NO-GO.
- Next exact task: operator runs the cleanup command on the lab AX3000T, then runs the execute command, then returns the post-install verification output for review.
