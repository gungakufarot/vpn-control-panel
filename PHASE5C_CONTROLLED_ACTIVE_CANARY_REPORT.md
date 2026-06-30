# Phase 5C Controlled Active Canary Report

Date: 2026-06-30

Status: FAIL - preflight backup gate failed, active canary not executed

Broader automation status: NO-GO

## Repository And Deployment

- Repository: `gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Local HEAD at preflight time: `99a87bd245e9d8c573dbc8e258d484c87b65212d`
- Deployment path: `/opt/vpn-control-panel`
- Deployment path git state: no git checkout
- Deployed implementation marker: `5e5189705aca751f31e8929bfd6d242c54d8e176`
- Phase 5C preflight start: `2026-06-30T18:01:59Z`

Required Phase 5B reports were present:

- `PHASE5B_IMPLEMENTATION_REPORT.md`
- `PHASE5B_DEPLOYMENT_GUARDRAIL_REPORT.md`
- `PHASE5B2_ROUTER_SINGBOX_DIAG_REPORT.md`
- `PHASE5B3_ROUTER_SERVICE_RESTORE_REPORT.md`
- `PHASE5B4_REBOOT_PERSISTENCE_REPORT.md`

Local working tree was clean before report work.

## Preflight Status

Server health before active canary:

- Backend container: running, healthy
- Frontend container: running
- Postgres container: running, healthy
- Redis container: running, healthy
- Caddy container: running
- Public `/health`: `{"status":"ok"}`
- Public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Guardrail baseline before active canary:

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
- active actions running: `0`

Safety counters since Phase 5B.1 deploy lower bound `2026-06-29T18:14:00Z`:

- active actions: `0`
- active refreshes: `0`
- active pushes: `0`
- provider PATCH events: `0`
- automation apply commands: `0`
- active canary events: `0`
- mass push events: `0`
- all apply commands for selected router: `0`

Safety counters since Phase 5C preflight start `2026-06-30T18:01:59Z`:

- active actions: `0`
- active refreshes: `0`
- active pushes: `0`
- provider PATCH events: `0`
- automation apply commands: `0`
- active canary events: `0`
- mass push events: `0`
- all apply commands for selected router: `0`

## Router Preflight

Router target:

- Target: `root@192.168.1.1:22`
- Router time: `2026-06-30T18:04:14+00:00`
- Router uptime: `up 33 min`

Router runtime before active canary:

- Podkop autostart: enabled
- sing-box autostart: disabled
- Podkop local init status: `not running`
- sing-box local init status: `running`
- sing-box process: running
- Podkop resident process: absent
- `127.0.0.1:2080` listener: present
- backend reachable from router: yes
- healthcheck result: `success_verified`
- direct/proxy distinction: valid per healthcheck
- backend `watchdog_status=healthy`
- backend `watchdog_consecutive_failures=0`
- backend `watchdog_failed_seconds=0`
- old router `applied_config_version=2`

Config hashes before active canary:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `25dfd50b7f29521b61d9b6cf4a0260baf21766c7d3fb0ef415b257a61ca50ef7`

Router command consumer caveat:

- `vpn-agent` command-polling service status: inactive
- `vpn-agent` autostart: disabled
- `vpn-agent-watchdog` status: running
- `vpn-agent-watchdog` autostart: enabled
- planned safe apply consumer, if canary had proceeded: one explicit `/usr/bin/vpn-agent` one-shot run to consume the single queued active command, without enabling the daemon

## Incident And Action Baseline

Before active canary:

- open incidents: `0`
- open critical incidents: `0`
- open `sing_box_down` incidents: `0`
- stale `sing_box_down` final status: `resolved`
- latest active automation actions for selected router: none
- latest dry-run decisions: `health_status_not_eligible`
- Phase 5C canary-related events: none
- active lock: none

## Selected Canary Scope

Exactly one scope was selected and validated:

- client_id: `d964ad7d-8d00-497e-8184-18b43d455017`
- site_id: `e223ed3e-ebf5-4365-9dab-1ca8c5708c84`
- router/device_id: `eea7432f-634e-4411-99bb-af433d35f8aa`
- channel_id: `87740697-1496-4ca1-a584-b35dda0b618a`
- profile_id: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`
- provider_credential_id: `dc3dd79b-80cf-4acb-bfef-66e1ea337925`
- provider type: `stealthsurf`
- provider config id: `221961`
- old profile/config version: `2`
- old router applied_config_version: `2`
- routers bound to selected channel: `1`
- channels assigned to selected profile: `1`
- current encrypted access URL present: yes
- current access URL decryptable: yes, in memory only
- current access URL allowed scheme: yes
- current access URL length: `271`

No raw access URL, provider key, router token, or decrypted value was printed.

## Provider Capability Preflight

Read-only provider capability checks completed without provider mutation:

- provider type supports refresh: yes
- provider credential present: yes
- provider key secret present: yes
- provider key decrypt probe: yes, in memory only
- provider key length: `39`
- provider API base metadata present: yes
- provider config id present: yes
- refresh payload metadata present: yes
- current access URL decrypt probe: yes, in memory only
- read-only provider mutation: no
- provider PATCH before backup gate: no

## Dry-Run Eligibility And Runner Discovery

Dry-run eligibility before active policy setup:

- selected router recognized: yes
- selected channel recognized: yes
- selected profile recognized: yes
- no active action running: yes
- active lock free: yes
- attempts used: `0`
- attempts remaining: `3`
- cooldown active: no
- attempt limit active: no
- dry-run/active counters separate: yes
- kill switch blocks active execution: yes
- dry_run_only blocks active execution: yes
- auto_refresh_allowed: false
- auto_push_allowed: false
- allowlist matched: no, as expected before setup
- dry-run reason: `min_devices_down_not_reached`

Canary runner discovery:

- dedicated one-shot canary CLI command found: no
- dedicated UI canary action found: no
- deployed active evaluator present: yes
- deployed lock/action/state machine present: yes
- deployed provider refresh gate present: yes
- deployed auto-push gate present: yes
- deployed command-result state completion present: yes
- planned runner if backup had passed: bounded one-off invocation of deployed active evaluator with a synthetic canary `profile_path_failed` signal, followed by one explicit one-shot router agent poll for the single queued active command
- router outage induction planned: no
- invalid profile write planned: no
- provider PATCH planned before backup gate: no

## Fresh Backup Gate

A fresh backup was required immediately before active canary policy mutation.

- Backup start timestamp: `20260630T180842Z`
- Backup command: `/opt/vpn-control-panel/scripts/backup-now.sh`
- Backup result: `rc=1`
- Fresh backup snapshot ID: none
- Backup failure category: Google Drive/rclone quota and repository open timeout
- Backup log sanitization: no secrets printed

Backup gate decision:

- required gate passed: no
- active policy configured: no
- kill switch disabled: no
- provider PATCH executed: no
- router apply command queued: no
- active canary executed: no

Per Phase 5C failure behavior, the canary was stopped before any active execution.

## Policy Setup

Policy setup was not performed because the fresh backup gate failed.

- exact allowlist configured: no
- active mode enabled: no
- active_enabled_at set: no
- kill switch remained on: yes
- global automation remained disabled: yes
- dry_run_only remained true: yes
- auto_refresh_allowed remained false: yes
- auto_push_allowed remained false: yes
- provider PATCH during policy setup: no
- auto push during policy setup: no

## Canary Window

The canary window was not opened.

- canary_window_started_at: not applicable
- canary_window_ended_at: not applicable
- kill switch off duration: `0 seconds`
- explicit confirmation flags used: no, because the gate failed before opening
- exact scope active window: not opened

## Execution Path

The controlled active canary was not executed.

- runner type: not executed
- Phase 5B active evaluator used for real action: no
- provider refresh gate reached: no
- auto-push gate reached: no
- lock acquired: no
- lock released: not applicable
- active action id: none
- final action state: none

## Provider Refresh Result

- provider refresh executed: no
- provider PATCH count during Phase 5C: `0`
- provider PATCH success: not applicable
- encrypted storage of new access URL: no
- raw URL printed: no
- provider key printed: no

## Router Apply Result

- router apply executed: no
- active apply command count during Phase 5C: `0`
- command id: none
- apply success: not applicable
- rollback executed: no
- rollback result: not applicable

## Version And Apply Result

- old profile/config version: `2`
- new profile/config version: not created
- old applied_config_version: `2`
- new applied_config_version: `2`
- pending/unapplied state created: no

## Health Result

Final health after blocked preflight:

- router healthcheck: `success_verified`
- backend `last_healthcheck_status=success_verified`
- sing-box status: running
- `127.0.0.1:2080` listener: present
- backend reachable from router: yes
- direct/proxy distinction: valid per healthcheck
- watchdog status: healthy
- watchdog consecutive failures: `0`
- watchdog failed seconds: `0`

## State Machine

- transitions observed: none
- final action state: none
- blocked state: `preflight_backup_failed`
- active action created: no

## Incidents

- open incidents after blocked preflight: `0`
- critical incidents after blocked preflight: `0`
- canary-related incident created: no
- stale incidents: none open
- audit preserved: yes, no audit deletion performed

## Final Guardrails

Final policy after blocked preflight:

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
- active actions running: `0`

Final public endpoints and service state:

- Public `/health`: `{"status":"ok"}`
- Public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`
- Backend container: running, healthy
- Frontend container: running
- Postgres container: running, healthy
- Redis container: running, healthy
- Caddy container: running

## Safety Counts

Counts since Phase 5C preflight start `2026-06-30T18:01:59Z`:

- active actions: `0`
- active refreshes: `0`
- active pushes: `0`
- provider PATCH events: `0`
- automation apply commands: `0`
- active canary events: `0`
- mass push events: `0`
- open incidents: `0`
- critical open incidents: `0`

Counts after canary closure are equivalent because no canary window was opened.

## Config Safety

Final router config hashes after blocked preflight:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `25dfd50b7f29521b61d9b6cf4a0260baf21766c7d3fb0ef415b257a61ca50ef7`

Config safety conclusions:

- `/etc/config/network` changed: no
- `/etc/config/firewall` changed: no
- `/etc/config/podkop` changed during Phase 5C: no
- WAN/PPPoE changed: no
- provider profile manually edited: no
- access profile URL manually edited: no
- sing-box config manually edited: no

## Secret And Redaction Checks

Areas checked during preflight and report preparation:

- router health output with IP redaction
- backend policy/counter queries
- provider capability output with decrypt booleans only
- selected scope output with masked metadata only
- backup output sanitized
- final router health and hash output
- report file before commit

Result:

- raw access URL printed: no
- provider key printed: no
- router token printed: no
- application master key printed: no
- rclone secret printed: no
- restic password printed: no
- decrypted secret value printed: no
- full environment file printed: no
- full Podkop config printed: no
- full sing-box config printed: no

## Observation Window

No active canary observation window was needed because the canary was not opened.

Final post-blocker validation:

- health status: `success_verified`
- sing-box running: yes
- listener stable: yes
- active actions after blocker: `0`
- provider PATCH after blocker: `0`
- auto push/apply after blocker: `0`
- active locks: `0`
- stuck locks: `0`
- watchdog status: healthy

## Result

Phase 5C status: FAIL - required fresh backup failed before active canary window.

No customer-impacting active action was executed.

## Caveats

- The active canary was not attempted, so the provider refresh, encrypted storage, profile version increment, active apply, and post-apply success path remain unvalidated in production.
- The deployed system lacks a dedicated single-scope canary CLI command. A safe canary would need to use a bounded one-off invocation of the deployed active evaluator or a new explicit canary runner.
- The router command-polling daemon is inactive. If a future canary queues exactly one active apply command, one explicit one-shot router agent poll may be required unless the agent daemon is intentionally enabled by a separate approved task.

## Blockers

- Fresh backup failed with Google Drive/rclone quota and repository timeout errors.
- Required fresh snapshot was not produced.

## Recommendation

- Phase 5C complete: no
- Broader automation: NO-GO
- Next exact task: fix or retry the backup path until a fresh backup snapshot succeeds, then rerun Phase 5C from the beginning with fresh preflight.
- Dedicated canary runner recommendation: add or use an explicit single-scope active canary command that wraps the deployed active evaluator, records a canary-specific audit marker, and optionally consumes exactly one queued active apply command when the router agent daemon is inactive.
- Watchdog-triggered simulated failure canary: still needed separately after this controlled active canary succeeds.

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
