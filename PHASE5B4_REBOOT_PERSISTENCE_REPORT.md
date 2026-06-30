# Phase 5B.4 Reboot Persistence Report

Date: 2026-06-30

Status: PASS with caveats

Phase 5C status: GO with separate approval and fresh preflight

## Repository

- Repository: `gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Local HEAD at report time: `1be21215cf036a422530f82739ee39ccc6d63676`
- Deployment marker: `5e5189705aca751f31e8929bfd6d242c54d8e176`
- Deployment path git state: no git checkout

## Router Target

- Target: `root@192.168.1.1:22`

## Reason For Phase 5B.4

Phase 5B.3 restored the runtime after the operator-confirmed manual Podkop/autostart disablement. Podkop autostart was enabled in Phase 5B.3, but reboot persistence had not yet been proven. A stale `sing_box_down` warning incident also needed review after the runtime returned to `success_verified`.

## Server Guardrail Precheck

Server deployment and service state before router reboot:

- Deploy marker: `5e5189705aca751f31e8929bfd6d242c54d8e176`
- Backend container: running, healthy
- Frontend container: running
- Postgres container: running, healthy
- Redis container: running, healthy
- Caddy container: running
- Public `/health`: `{"status":"ok"}`
- Public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Automation policy before router reboot:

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

Safety counters since Phase 5B.3 lower bound `2026-06-30T17:00:00Z`:

- active actions: `0`
- active refreshes: `0`
- active pushes: `0`
- provider PATCH events: `0`
- automation apply commands: `0`
- active canary events: `0`
- mass push events: `0`
- all apply commands for router: `0`

Guardrail decision: safe to perform the one allowed router reboot persistence test.

## Stale Incident Baseline

Incident baseline before reboot and before resolution:

- Incident ID: `c931ed43-a185-4d92-9849-4ed660c6c829`
- Type: `sing_box_down`
- Severity: `warning`
- Status: `open`
- Router ID: `eea7432f-634e-4411-99bb-af433d35f8aa`
- Channel ID: `87740697-1496-4ca1-a584-b35dda0b618a`
- Profile ID: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`
- First seen: `2026-06-29 17:27:25.283103+00:00`
- Last seen: `2026-06-30 17:01:58.785236+00:00`
- Last updated: `2026-06-30 17:01:58.911260+00:00`
- Occurrence count: `6613`
- Failed seconds: `65960`
- Details keys only: `events`, `last_event`

Current backend state at stale review time:

- `last_healthcheck_status=success_verified`
- `sing_box_status=running`
- `watchdog_status=healthy`
- `watchdog_consecutive_failures=0`
- `watchdog_failed_seconds=0`
- `applied_config_version=2`
- active action count since Phase 5B.1: `0`
- provider PATCH count since Phase 5B.1: `0`
- automation apply count since Phase 5B.1: `0`

Stale determination: stale. The incident represented a local runtime-disabled condition from the known manual Podkop/autostart disablement period. Its last occurrence predates the Phase 5B.3 restoration, and current health had already returned to `success_verified` with zero watchdog failures.

## Backup Before Incident Mutation

A fresh backup was run before resolving the incident.

- Backup start timestamp: `20260630T173523Z`
- Backup command: `/opt/vpn-control-panel/scripts/backup-now.sh`
- Backup result: `rc=0`
- Backup completion timestamp: `20260630T173523Z`
- Latest restic snapshot ID: `0fb1628c`
- Backup caveat: the backup log included a stale Docker image warning, but the backup script completed successfully and produced a snapshot.

## Router Pre-Reboot Baseline

- Router time: `2026-06-30T17:30:05+00:00`
- Router uptime: `up 1 day, 6:22`
- Podkop local init status: `not running`
- Podkop process: transient `podkop check_logs` process observed
- sing-box local init status: `running`
- sing-box process: running
- `127.0.0.1:2080` listener: present
- Podkop autostart: enabled
- sing-box autostart: disabled
- `/etc/rc.d`: `S99podkop -> ../init.d/podkop`
- Healthcheck: `success_verified`
- Backend reachable from router: yes
- `applied_config_version=2`

Config hashes before reboot:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `3fbb6f36d35da4bed57819e1fe20c10ac144570eb501faeb8fcc1b9270320a00`

Safe Podkop metadata before reboot:

- `/etc/config/podkop` line count: `30`
- section and option names were listed with values redacted
- no raw access URL or full config content was printed

## Reboot Action

- Reboot performed: yes
- Command: `reboot`
- Manual service start before post-reboot evidence: no
- Router SSH returned at: `2026-06-30T17:32:26+00:00`

## Post-Reboot Runtime

Post-reboot evidence was collected before any manual service start.

- Router time after reconnect: `2026-06-30T17:32:56+00:00`
- Router uptime after reconnect: `up 1 min`
- Podkop local init status: `not running`
- Podkop process: absent
- sing-box local init status: `running`
- sing-box process: running
- `127.0.0.1:2080` listener: present
- Podkop autostart: enabled
- sing-box autostart: disabled
- `/etc/rc.d`: `S99podkop -> ../init.d/podkop`
- Healthcheck: `success_verified`
- Backend reachable from router: yes
- Direct/proxy distinction: valid per healthcheck
- `applied_config_version=2`
- Manual service start after reboot: no

Post-reboot backend correlation:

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

## Podkop Status Caveat

The local Podkop init status remained `not running` after boot, and no resident Podkop process remained. This matches the Phase 5B.3 caveat: Podkop appears to act as the orchestrating launcher path for sing-box rather than as the resident runtime daemon.

This local init-status ambiguity does not invalidate the reboot persistence result because:

- Podkop autostart is enabled.
- sing-box starts after reboot without manual intervention.
- `127.0.0.1:2080` is present after reboot.
- router healthcheck returns `success_verified`.
- backend reports `podkop_status=podkop_running` and `sing_box_status=running`.
- watchdog remains healthy with zero consecutive failures.

## Config Safety

Config hashes after reboot:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `25dfd50b7f29521b61d9b6cf4a0260baf21766c7d3fb0ef415b257a61ca50ef7`

Config safety conclusions:

- `/etc/config/network` changed during reboot test: no
- `/etc/config/firewall` changed during reboot test: no
- `/etc/config/podkop` changed during reboot/autostart: yes
- WAN/PPPoE changed: no evidence; network hash unchanged and no WAN command was run
- Firewall config changed: no; firewall hash unchanged and no firewall config edit was run
- Network config edit run: no
- Firewall config edit run: no
- Provider refresh run: no
- Profile push run: no
- Rollback run: no
- Active automation enabled: no
- Kill switch remained on: yes

Podkop hash caveat:

- Pre-reboot line count: `30`
- Post-reboot line count: `34`
- Values were redacted; no raw access URL or full config was printed.
- New/extra option names observed after reboot included `routing_excluded_ips`, `user_domain_list_type`, `user_subnet_list_type`, and `resolve_real_ip_for_routing`.
- This appears to be Podkop boot/startup metadata normalization. It is recorded as a caveat rather than a routing/WAN/firewall mutation.

## Stale Incident Handling

The stale incident was resolved after post-reboot health was confirmed clean.

- Incident ID: `c931ed43-a185-4d92-9849-4ed660c6c829`
- Before status: `open`
- After status: `resolved`
- Resolved at: `2026-06-30 17:38:02.369884+00:00`
- Method: guarded DB update matching the existing `/api/incidents/{incident_id}/resolve` semantics, plus an explicit audit record with sanitized reason metadata
- Audit preserved: yes
- Audit action: `incident_resolved`
- Audit phase metadata: `5B.4`
- Sanitized reason: `Resolved after operator-confirmed manual Podkop/autostart disablement was restored and post-reboot health returned success_verified.`
- Incident row deleted: no
- Audit logs deleted: no
- Global counters reset: no

Final incident state:

- open incidents: `0`
- critical open incidents: `0`

## Runtime Observation

- Observation start: `2026-06-30T17:38:53+00:00`
- Observation end: `2026-06-30T17:39:38+00:00`
- Rolling log watchdog success count: `21 -> 21`
- Rolling log watchdog success delta: `0`
- Rolling log watchdog failure count: `0 -> 0`
- Rolling log watchdog failure delta: `0`
- Healthcheck at end of observation: `success_verified`
- sing-box process stable: yes
- `127.0.0.1:2080` listener stable: yes
- active actions started: `0`
- provider PATCH events: `0`
- automation apply commands: `0`
- open incidents: `0`
- critical incidents: `0`

## Final Server Guardrail Check

Final public endpoints and service state:

- Public `/health`: `{"status":"ok"}`
- Public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`
- Backend container: running, healthy
- Frontend container: running
- Postgres container: running, healthy
- Redis container: running, healthy
- Caddy container: running

Final automation policy:

- `mode=dry_run`
- `dry_run_only=true`
- `kill_switch_enabled=true`
- `global_automation_enabled=false`
- `auto_refresh_allowed=false`
- `auto_push_allowed=false`
- `active_enabled_at=null`
- active locks: `0`
- stuck locks: `0`

Final safety counters since Phase 5B.1 deploy lower bound `2026-06-29T18:14:00Z`:

- active actions: `0`
- provider PATCH events: `0`
- automation apply commands: `0`
- active canary events: `0`
- mass push events: `0`

## Automation Safety

- Active automation enabled: no
- Kill switch enabled: yes
- Provider refresh run: no
- Profile push run: no
- Rollback run: no
- Active canary run: no
- Mass push run: no
- Provider PATCH count: `0`
- Automatic push/apply count: `0`
- Active actions count: `0`

## Blockers And Caveats

Blockers:

- none for Phase 5B.4

Caveats:

- Local `/etc/init.d/podkop status` reports `not running` after boot even though the Podkop autostart path starts sing-box successfully and backend/router health is good.
- `/etc/config/podkop` hash changed during Podkop boot/autostart metadata normalization; network and firewall configs did not change.
- The incident resolve path used a guarded DB update plus audit metadata because the existing API resolve endpoint preserves audit but does not accept a resolution reason field.

## Recommendation

- Phase 5B.4 reboot persistence: PASS with caveats
- Phase 5C controlled active canary: GO with separate explicit approval and fresh preflight
- Required Phase 5C prerequisites:
- confirm public `/health` and `/version` remain safe
- confirm active automation is still disabled before any deliberate Phase 5C enablement
- confirm kill switch is still enabled
- confirm provider PATCH, automatic push/apply, active action, active canary, and mass push counts remain `0`
- confirm router health is still `success_verified`
- confirm `applied_config_version=2`
- explicitly approve Phase 5C before any active canary or active automation change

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
