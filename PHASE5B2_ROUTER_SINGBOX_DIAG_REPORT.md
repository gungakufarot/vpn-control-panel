# Phase 5B.2 Router Sing-Box Diagnosis Report

Date: 2026-06-30

Status: PARTIAL - diagnosis complete, remediation not performed

Phase 5C status: NO-GO

## Scope

Phase 5B.2 was a router-only, non-mutating diagnosis of the current `sing_box_down` condition and missing `127.0.0.1:2080` listener.

No remediation was performed. No provider refresh, router push, rollback, service start, service restart, service reload, firewall reload, network reload, or configuration edit was performed.

## Safety Constraints Observed

- Active automation remained disabled.
- Kill switch remained enabled.
- Provider PATCH count remained zero.
- Automatic router apply/push count remained zero.
- Active automation action count remained zero.
- Router configuration was not edited.
- `/etc/config/network`, `/etc/config/firewall`, `/etc/config/podkop`, sing-box configuration, WAN/PPPoE, firewall, and network services were not modified.
- Router service start/restart/reload commands were not run.
- Router logs and metadata were sanitized; no raw access URLs, provider keys, router tokens, or full secret-bearing configs were printed or stored.

## Runtime Context

- Router ID: `eea7432f-634e-4411-99bb-af433d35f8aa`
- Channel ID: `87740697-1496-4ca1-a584-b35dda0b618a`
- Profile ID: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`
- Last known applied config version: `2`
- Deployed server marker: `5e5189705aca751f31e8929bfd6d242c54d8e176`
- Phase 5B report commit: `ff3906757483bb75534d6be1cadf3b331a593203`

## Server Guardrail Recheck

Production policy remained safe during Phase 5B.2:

- `mode=dry_run`
- `global_automation_enabled=false`
- `dry_run_only=true`
- `kill_switch_enabled=true`
- `auto_refresh_allowed=false`
- `auto_push_allowed=false`
- `active_enabled_at=null`
- allowlist counts: `0`

Safety counters since Phase 5B.1 deployment lower bound `2026-06-29T18:14:00Z`:

- active actions: `0`
- active refreshes: `0`
- active pushes: `0`
- active locks: `0`
- active provider events: `0`
- automation apply commands: `0`

Public endpoints remained neutral and healthy:

- `/health`: `{"status":"ok"}`
- `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

## Router Identity

- Model: `Xiaomi Mi Router AX3000T`
- OpenWrt: `24.10.4 r28959-29397011cc`
- Kernel: `6.6.110`
- Target: `mediatek/filogic`
- Uptime at diagnosis: approximately `1 day, 4:42`

## Router Configuration Integrity

Baseline hashes before diagnosis:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `0c5fe8952c17f2f685597e0da3dfa6f7d46447a137425989645ef3c739ec038c`

Final hashes after diagnosis:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `0c5fe8952c17f2f685597e0da3dfa6f7d46447a137425989645ef3c739ec038c`

Conclusion: read-only diagnosis did not mutate these router configuration files.

## Current Failure State

Observed current router state:

- no `sing-box` process
- no `podkop` process
- no `127.0.0.1:2080` listener
- no evidence that another process is occupying port `2080`
- `/etc/init.d/sing-box status`: `inactive`
- `/etc/init.d/podkop status`: `inactive`
- `service sing-box status`: `inactive`
- `service podkop status`: `inactive`
- `ubus call service list` for both services returned no registered procd service object
- `/etc/rc.d` contained no matching boot-enable symlinks for sing-box or podkop
- init enable checks returned:
  - `sing_box_init_enabled=no`
  - `podkop_init_enabled=no`

Backend correlation at the same time:

- `last_healthcheck_status=sing_box_down`
- `sing_box_status=stopped`
- `watchdog_status=failing`
- `watchdog_last_health_status=sing_box_down`
- watchdog consecutive failures exceeded `6200`
- open incident: `sing_box_down`
- latest dry-run automation decisions: `health_status_not_eligible`
- `last_apply_status=success_verified` is historical and stale relative to current router state

## Service And Package Checks

Installed packages and binaries were present:

- `luci-app-podkop - v0.7.20-r1`
- `podkop - v0.7.20-r1`
- `sing-box - 1.12.22-r1`
- sing-box binary: `/usr/bin/sing-box`
- sing-box version: `1.12.22`, `go1.23.12 linux/arm64`

Init scripts were present:

- `/etc/init.d/podkop`
- `/etc/init.d/sing-box`

The watchdog service was running. The command-polling agent service was inactive, but no Phase 5B.2 command execution was required or performed.

## Configuration Metadata And Syntax

Safe metadata only:

- `/etc/sing-box/config.json` exists
- sing-box JSON syntax check passed with `jq`
- `sing-box check -c /etc/sing-box/config.json` returned success
- `/tmp/sing-box-cache.db` exists
- `/etc/config/sing-box` option names include `enabled`, `user`, `conffile`, and `workdir`
- `sing-box.main.enabled=1`
- `sing-box.main.conffile=/etc/sing-box/config.json`
- `sing-box.main.workdir=/usr/share/sing-box`
- `podkop.settings.config_path=/etc/sing-box/config.json`
- `podkop.settings.cache_path=/tmp/sing-box-cache.db`
- `podkop.main.mixed_proxy_enabled=1`
- `podkop.main.mixed_proxy_port=2080`
- `podkop.main.connection_type=proxy`
- `podkop.main.proxy_config_type=url`

Important distinction: UCI runtime options indicate the sing-box/podkop path is configured, but init/procd/boot state shows the services are inactive and not boot-enabled.

## Logs, Resources, And Connectivity

Sanitized log review showed repeated watchdog status updates:

- `watchdog_status=sing_box_down`
- increasing `consecutive_failures`
- increasing `failed_seconds`
- `check_interval_seconds=10`

No useful recent service-specific error was present in the reviewed log window for sing-box, podkop, or procd.

Resource checks did not indicate exhaustion:

- overlay filesystem had available space
- memory was available
- no meaningful OOM/crash evidence was found in the reviewed kernel log output

Connectivity checks from the router did not identify a WAN/backend dependency as the cause:

- DNS resolution to API endpoint succeeded
- ping to API endpoint succeeded
- backend health endpoint succeeded
- direct IP connectivity was present

## Likely Cause Classification

Most likely categories:

- `B. service disabled/not registered`
- `H. podkop service disabled/stopped`
- `M. boot-time/procd registration issue`

Supporting evidence:

- both relevant services are inactive
- neither service is boot-enabled
- neither service appears registered in procd
- no process exists for either service
- expected local listener is absent
- package, binary, generated config, and config syntax checks all passed
- no port conflict was found
- no resource exhaustion was found
- backend reachability was good

Less likely categories based on current evidence:

- binary/package missing
- invalid generated sing-box JSON
- port conflict on `2080`
- disk/memory exhaustion
- WAN/backend connectivity failure
- provider profile/API failure

## Proposed Fixes For Separate Approval Only

No fix was applied in Phase 5B.2. If remediation is approved separately, the smallest likely remediation path is:

1. Confirm desired service ownership between podkop and sing-box for the generated config and mixed local listener.
2. Enable the required service at boot if intended.
3. Start the required service once and observe whether `127.0.0.1:2080` appears.
4. Re-run the router healthcheck and confirm a fresh `success_verified` state.
5. Only after fresh health verification, reconsider Phase 5C eligibility.

Any approved remediation should still avoid provider refresh and router config push unless separately authorized.

## Phase 5C Decision

Phase 5C remains NO-GO.

Reason: the router is currently not in a fresh verified-good state. The current active condition is `sing_box_down`, with no sing-box/podkop process and no local listener on `127.0.0.1:2080`.

## Secret Handling

This report intentionally excludes:

- raw access URLs
- provider API keys
- router/device tokens
- rclone or Google OAuth material
- restic password
- Timeweb token
- SSH keys
- application master key
- database dumps or backup archives
- decrypted secret values
- full router configuration contents
