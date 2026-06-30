# Phase 5B.3 Router Service Restore Report

Date: 2026-06-30

Status: PASS with caveats

Phase 5C status: NO-GO

## Repository

- Repository: `gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Local HEAD at report time: `eaaae32af197d7dcb5b8cfa2175df36bdc78b1e2`
- Deployment marker: `5e5189705aca751f31e8929bfd6d242c54d8e176`
- Deployment path git state: no git checkout

## Router Target

- Target: `root@192.168.1.1:22`
- Router time before restoration: `2026-06-30T17:00:47+00:00`
- Router uptime before restoration: `up 1 day, 5:52`

## Reason For Phase 5B.3

The operator confirmed that Podkop and autostart had been manually disabled before Phase 5B.2 diagnosis. Phase 5B.2 identified the current `sing_box_down` condition as a service-disabled/service-not-registered state rather than a provider, WAN, backend, package, binary, config syntax, resource, or port-conflict failure.

## Server Guardrail Precheck

Server deployment and services before router remediation:

- Deploy marker: `5e5189705aca751f31e8929bfd6d242c54d8e176`
- Backend container: running, healthy
- Frontend container: running
- Postgres container: running, healthy
- Redis container: running, healthy
- Caddy container: running
- Public `/health`: `{"status":"ok"}`
- Public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Automation policy before router remediation:

- `mode=dry_run`
- `enabled=true`
- `dry_run_only=true`
- `kill_switch_enabled=true`
- `global_automation_enabled=false`
- `auto_refresh_allowed=false`
- `auto_push_allowed=false`
- `active_enabled_at=null`
- allowlist counts: `0`
- active locks: `0`
- stuck locks: `0`

Safety counters since Phase 5B.1 deploy lower bound `2026-06-29T18:14:00Z`:

- active actions: `0`
- active refreshes: `0`
- active pushes: `0`
- provider PATCH events: `0`
- automation apply commands: `0`
- active canary events: `0`
- mass push events: `0`
- all apply commands for router: `0`

Guardrail decision: safe to proceed with the allowed router service-runtime restoration only.

## Router Baseline Before Restoration

Runtime baseline before service start:

- Podkop process: absent
- sing-box process: absent
- `127.0.0.1:2080` listener: absent
- `/etc/init.d/podkop status`: `inactive`
- `/etc/init.d/sing-box status`: `inactive`
- Podkop autostart: disabled
- sing-box autostart: disabled

Config hashes before service start:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `0c5fe8952c17f2f685597e0da3dfa6f7d46447a137425989645ef3c739ec038c`

## Allowed Remediation Performed

- Podkop start: yes
- Command path: normal init path, `/etc/init.d/podkop start`
- Podkop start result: `rc=0`
- Direct sing-box start: no
- Direct sing-box start reason: not needed; Podkop started sing-box and produced the expected local listener
- Podkop autostart enable: yes, after runtime health passed
- Podkop autostart enable result: `rc=0`
- sing-box autostart enable: no
- sing-box autostart reason: Podkop is the orchestrating service path for this runtime

No provider refresh, profile push, rollback, reboot, active canary, backend automation-policy change, access profile edit, WAN edit, firewall config edit, or network config edit was performed.

## Runtime Result

After Podkop start:

- `/etc/init.d/podkop status`: initially `running` during startup
- `/etc/init.d/sing-box status`: `running`
- sing-box process: running as `/usr/bin/sing-box run -c /etc/sing-box/config.json -D /usr/share/sing-box`
- `127.0.0.1:2080` listener: present
- backend reachable from router: yes
- direct/proxy distinction: valid per healthcheck
- healthcheck result: `success_verified`
- `applied_config_version`: `2`

After startup completed and autostart was enabled:

- `/etc/init.d/podkop status`: `not running`
- backend `podkop_status`: `podkop_running`
- `/etc/init.d/sing-box status`: `running`
- sing-box process: running
- `127.0.0.1:2080` listener: present
- healthcheck result: `success_verified`

Interpretation: Podkop successfully orchestrated sing-box startup. The local Podkop init status appears to track the transient startup process rather than the running sing-box service after startup completes. Backend health and router healthcheck both report the restored runtime as healthy.

## Autostart Result

- Podkop autostart: enabled
- sing-box autostart: disabled
- `/etc/rc.d` after enable: `S99podkop -> ../init.d/podkop`
- Runtime sing-box process after enable: running
- Runtime `127.0.0.1:2080` listener after enable: present

No reboot persistence test was performed in this phase.

## Config Safety

Config hashes after service start and autostart enable:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `3fbb6f36d35da4bed57819e1fe20c10ac144570eb501faeb8fcc1b9270320a00`

Config safety conclusions:

- `/etc/config/network` changed: no
- `/etc/config/firewall` changed: no
- `/etc/config/podkop` changed: yes, during normal Podkop service start
- WAN/PPPoE changed: no evidence; network config hash unchanged and no WAN/PPPoE command was run
- Firewall config changed: no; firewall config hash unchanged and no firewall config edit was run
- Network reload command run: no
- Firewall reload command run: no

Podkop config hash investigation:

- `/etc/config/podkop` size after start: `1159`
- `/etc/config/podkop` line count after start: `30`
- `uci changes podkop`: empty
- tracked safe UCI metadata after start matched the known expected service path:
- `podkop.main.enabled=[missing]`
- `podkop.main.connection_type=proxy`
- `podkop.main.proxy_config_type=url`
- `podkop.main.mixed_proxy_enabled=1`
- `podkop.main.mixed_proxy_port=2080`
- `podkop.settings.config_path=/etc/sing-box/config.json`
- `podkop.settings.cache_path=/tmp/sing-box-cache.db`
- `podkop.settings.service_listen_address=[redacted-address]`
- `podkop.main.proxy_string=present len=271`

The Podkop config hash rewrite is recorded as a caveat. No raw access URL or full config content was printed. The tracked safe metadata did not identify a functional config change, but the file hash changed and should be considered a service-start rewrite side effect.

## Automation Safety After Restoration

Automation policy after restoration remained safe:

- `mode=dry_run`
- `dry_run_only=true`
- `kill_switch_enabled=true`
- `global_automation_enabled=false`
- `auto_refresh_allowed=false`
- `auto_push_allowed=false`
- `active_enabled_at=null`
- active locks: `0`
- stuck locks: `0`

Safety counters since Phase 5B.1 deploy lower bound `2026-06-29T18:14:00Z` after restoration:

- active actions: `0`
- active refreshes: `0`
- active pushes: `0`
- provider PATCH events: `0`
- automation apply commands: `0`
- active canary events: `0`
- mass push events: `0`

## Backend Correlation

Backend router state after restoration:

- `status=podkop_running`
- `podkop_status=podkop_running`
- `sing_box_status=running`
- `last_healthcheck_status=success_verified`
- `watchdog_status=healthy`
- `watchdog_last_health_status=success_verified`
- `watchdog_consecutive_failures=0`
- `watchdog_failed_seconds=0`
- `applied_config_version=2`
- `last_apply_status=success_verified`
- last observed health timestamp: `2026-06-30 17:09:29.561829+00:00`

## Incidents

Open incidents after restoration:

- `sing_box_down`, severity `warning`, status `open`, last updated before successful restoration

Critical incidents after restoration:

- `0`

Incident caveat: backend runtime health is healthy, but the prior `sing_box_down` warning incident remained open after the short observation window. This appears stale relative to current health and should be reviewed before Phase 5C.

## Runtime Observation

- Observation start: `2026-06-30T17:06:21+00:00`
- Observation end: `2026-06-30T17:06:56+00:00`
- Rolling log watchdog success count: `18 -> 21`
- Rolling log watchdog success delta: `+3`
- Rolling log watchdog failure count: `1 -> 0`
- Rolling log watchdog failure delta: `-1`
- New watchdog failures observed during window: no
- Listener stable during window: yes
- sing-box process stable during window: yes
- active actions started during window: `0`
- provider PATCH events during window: `0`
- automation apply commands during window: `0`

## Validation

Non-mutating healthcheck result after runtime start:

- `STATUS=success_verified`
- `HEALTH_STATUS=success_verified`
- `SING_BOX_STATUS=running`
- `MIXED_PROXY_PORT=2080`
- `BACKEND_OK=1`
- `BACKEND_HEALTH=ok`
- `LISTENER_2080=1`
- `DIRECT_PROXY_DISTINCT=1`
- `PING_OK=1`

Backend correlation result:

- current router health returned to `success_verified`
- watchdog returned to `healthy`
- consecutive failures reset to `0`
- applied config version remained `2`
- provider PATCH count remained `0`
- automation apply count remained `0`
- active action count remained `0`
- active canary count remained `0`

## Blockers And Caveats

Runtime restoration blockers:

- none

Caveats:

- Local `/etc/init.d/podkop status` reports `not running` after the startup task completes, while backend/router health reports Podkop path healthy and sing-box remains running.
- `/etc/config/podkop` hash changed during normal Podkop service start even though tracked safe metadata, file size, and line count did not identify a functional config-path change.
- The prior `sing_box_down` warning incident remained open despite fresh healthy backend state.

## Recommendation

- Phase 5B.3 controlled router service restoration: PASS with caveats
- Phase 5B.4 reboot persistence test: GO, separately approved only
- Phase 5C controlled active canary: NO-GO until reboot persistence and stale incident handling are reviewed

## Secret Handling

This report intentionally excludes:

- raw access URLs
- provider API keys
- router/device tokens
- application master key
- rclone or Google OAuth material
- restic password
- Timeweb token
- SSH keys
- decrypted secret values
- full environment files
- full Podkop config contents
- full sing-box config contents
