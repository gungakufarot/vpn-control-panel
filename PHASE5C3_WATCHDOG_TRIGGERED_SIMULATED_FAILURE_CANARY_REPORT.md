# Phase 5C.3 Watchdog-Triggered Simulated Failure Canary Report

## Status

Status: PARTIAL

Date: 2026-07-01

Phase 5C.3 ran exactly one approved watchdog-triggered simulated `profile_path_failed` canary for the selected scope. The watchdog/evaluator/provider leg succeeded, but the router apply leg did not start because router apply readiness blocked queue creation while the simulated failure was active.

No manual router agent one-shot was used. No forced manual apply was queued. Guardrails were restored immediately after terminal action state.

Phase 5D was not started.

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Deployment path: `/opt/vpn-control-panel`
- Deployed commit marker: `71077a1`
- Previous Phase 5C.2.1 report commit: `8cf3d8e Add phase 5C.2.1 post-canary caveat cleanup report`

## Fresh Backup

Fresh production backup was run before the canary.

- Backup command: `/opt/vpn-control-panel/scripts/backup-now.sh`
- Backup result: success
- Backup timestamp: `20260701T102217Z`
- Snapshot ID: `0141a9a1`
- Backup DB row id: `3fbb50e5-fc77-4a4b-add5-92d28d7df072`
- Backup DB status: `success`
- Backup DB file_name: `0141a9a1`
- Backup DB size_bytes: `37435396`
- Backup DB checksum present: yes
- Backup started_at: `2026-07-01 10:22:17.795394+00`
- Backup finished_at: `2026-07-01 10:23:39.827801+00`
- Remote confirmed: yes
- Restic locks after backup: `0`

No backup secrets or decrypted values were printed.

## Selected Exact Scope

- client_id: `d964ad7d-8d00-497e-8184-18b43d455017`
- site_id: `e223ed3e-ebf5-4365-9dab-1ca8c5708c84`
- router_id: `eea7432f-634e-4411-99bb-af433d35f8aa`
- channel_id: `87740697-1496-4ca1-a584-b35dda0b618a`
- profile_id: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`
- provider_credential_id: `dc3dd79b-80cf-4acb-bfef-66e1ea337925`

No broader allowlists were used.

## Pre-Canary State

Server health:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Guardrails before staging:

- mode: `dry_run`
- dry_run_only: `true`
- kill_switch_enabled: `true`
- global_automation_enabled: `false`
- auto_refresh_allowed: `false`
- auto_push_allowed: `false`
- active_enabled_at: `null`
- allowlist counts: `0,0,0,0,0`
- active locks: `0`
- stuck locks: `0`
- active action running: no
- mass push: `0`
- scheduled refresh: `0`

Router and agent readiness:

- health_status: `success_verified`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- local sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- applied_config_version: `3`
- vpn-agent running: yes
- vpn-agent enabled: yes
- command queue: clean
- queued commands: `0`
- running commands: `0`
- stale non-terminal commands: `0`
- open incidents: `0`
- critical incidents: `0`

Version state before canary:

- profile/config version: `3`
- router applied_config_version: `3`

Pre-canary config hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `f16459eb40daf3e37ed7dc31ea5311d197d719f7e43f70b2b27d561286164c90`

Full router configs were not printed.

## Simulation Hook

Safe hook used:

- Router watchdog script: `/usr/bin/vpn-agent-watchdog`
- Hook type: environment-forced health status for one invocation
- Forced value: `profile_path_failed`
- State isolation: temporary watchdog state file under `/tmp`, removed after invocation
- Threshold method: temporary state seeded at two prior failures so one forced invocation emitted one incident-candidate tick
- Trigger source recorded by backend: `watchdog`

Safety properties:

- Scoped to selected router through the router's existing authenticated watchdog config.
- Scoped to selected channel through the backend watchdog policy response.
- Scoped to selected profile through the channel's assigned profile and exact active allowlist.
- Provider/router mutation before active window: no
- WAN/firewall/network mutation: no
- Podkop stopped: no
- sing-box stopped: no
- Router config manually edited: no
- Access URL manually edited: no
- Provider credential manually edited: no
- Raw URL exposure: no
- Auditable: yes
- Distinguishable from a real outage: yes, report records forced one-shot watchdog invocation and trigger timestamp.

Trigger output:

- watchdog_status: `profile_path_failed`
- consecutive_failures: `3`
- failed_seconds: `30`
- check_interval_seconds: `10`
- trigger stderr bytes: `0`

## Preflight And Staging

Canary runner dry-run before active staging:

- status: `ready`
- mode: `dry_run`
- destructive_executed: `false`
- fresh backup found: `0141a9a1`
- secret storage readiness: pass
- provider credential decrypt probe: pass
- access URL decrypt probe: pass
- encryption self-check: pass
- router readiness: enabled
- active lock: none
- running action: none
- provider patch cap: `1`
- router apply cap: `1`

Read-only evaluator check before the simulated incident:

- decision_mode: `dry_run`
- current reason: `min_devices_down_not_reached`
- interpretation: expected, because the simulated incident did not exist yet.

Temporary exact active policy was staged with kill switch still enabled:

- mode: `active`
- dry_run_only: `false`
- kill_switch_enabled: `true`
- global_automation_enabled: `true`
- auto_refresh_allowed: `true`
- auto_push_allowed: `true`
- max_attempts_per_window: `1`
- attempt_window_seconds: `900`
- cooldown_seconds: `300`
- allowlist counts: `1,1,1,1,1`
- queued commands after staging: `0`
- provider refresh count after staging: `0`
- apply count after staging: `0`
- active locks after staging: `0`

Bounded active window:

- window_started_at: `2026-07-01 10:30:27.439433+00`
- active_enabled_at: `2026-07-01 10:30:29.723593+00`
- kill_switch_enabled during window: `false`
- provider refresh cap: `1`
- router apply cap: `1`
- timeout monitor: bounded local monitor with guardrail-restore trap

## Execution Result

Result: PARTIAL

Automation action:

- action id: `db6eef63-9585-469f-bf5c-13754faff2ed`
- incident id: `0e4312ba-6825-45af-aef5-da6e1d33d574`
- source: `watchdog`
- decision_mode: `active`
- final state: `push_failed`
- actual_refresh_executed: `true`
- actual_push_executed: `false`
- push_command_id: none
- refresh_started_at: `2026-07-01 10:30:34.271767+00`
- refresh_finished_at: `2026-07-01 10:30:34.926262+00`
- push_finished_at: `2026-07-01 10:30:49.405001+00`
- finished_at: `2026-07-01 10:30:49.442195+00`

State transitions:

- `observed_failure`
- `eligible_for_refresh`
- `refresh_started`
- `refresh_succeeded`
- `push_failed`

Terminal blocker:

- push_result status: `blocked`
- push_result reason: `last_healthcheck_not_proxy_verified`

Interpretation:

- The watchdog/evaluator selected the exact scope and started active recovery.
- Provider refresh succeeded.
- The system then called router apply readiness while the simulated health state was `profile_path_failed`.
- `router_apply_readiness()` requires the last healthcheck to be proxy-verified, so the same failure condition that should be recovered blocked apply command creation.
- No apply command was queued.
- No manual one-shot was used.
- No forced manual apply was performed, per failure rules.

## Provider Result

- Provider PATCH executed: yes
- Provider PATCH count during Phase 5C.3: `1`
- Provider status: success
- Provider status code: `200`
- Old profile/config version: `3`
- New profile/config version: `4`
- Encrypted URL stored: yes
- Masked URL marker present: yes
- Raw URL printed: no
- Provider API key printed: no

## Apply Result

- Apply command queued: no
- vpn-agent picked up apply automatically: no, because no apply command existed
- Manual one-shot used: no
- Apply executed: no
- Apply count during Phase 5C.3: `0`
- Apply after closure: `0`
- Rollback executed: no
- Rollback result: `{}`
- Pending/unapplied state: yes

Reason no apply was queued:

- `last_healthcheck_not_proxy_verified`

## Versions

- Old profile/config version: `3`
- New profile/config version: `4`
- Old router applied_config_version: `3`
- New router applied_config_version: `3`
- Pending/unapplied: yes
- Profile provider_refresh_status: `success`
- Profile last_refreshed_at: `2026-07-01 10:30:34.910281+00`

## Health Result

Final health after observation:

- backend services: healthy/running
- public endpoints: healthy/neutral
- health_status: `profile_path_failed`
- watchdog_status: `failing`
- watchdog_consecutive_failures: `31`
- watchdog_failed_seconds: `310`
- sing_box_status: `running`
- local sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- vpn-agent running: yes
- vpn-agent enabled: yes
- applied_config_version: `3`

Health assessment:

- The router process and local listener are up.
- The profile path remains failing because the provider refresh invalidated or superseded the previously applied profile, but the new version was not applied.
- This confirms a pending/unapplied failure state and blocks broader automation.

## Final Guardrails

Guardrails were restored immediately after terminal action state.

- mode: `dry_run`
- dry_run_only: `true`
- kill_switch_enabled: `true`
- global_automation_enabled: `false`
- auto_refresh_allowed: `false`
- auto_push_allowed: `false`
- active_enabled_at: `null`
- allowlist counts: `0,0,0,0,0`
- active locks: `0`
- stuck locks: `0`
- active action running: no

## Safety Counts

During Phase 5C.3 window:

- active actions: `1`
- provider refresh/PATCH count: `1`
- encrypted URL storage events inferred from version/secret state: `1`
- push attempts: `0`
- apply commands: `0`
- rollback: `0`
- mass push: `0`
- scheduled refresh: `0`

After closure:

- active actions after closure: `0`
- provider refresh after closure: `0`
- apply commands after closure: `0`
- queued commands: `0`
- running commands: `0`
- active locks: `0`
- stuck locks: `0`

Additional observation:

- Dry-run decision task rows continued after closure because the warning incident remained open and the system was safely back in dry-run mode.
- These rows did not run provider refresh or apply.

## Config Safety

Post-canary config hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `f16459eb40daf3e37ed7dc31ea5311d197d719f7e43f70b2b27d561286164c90`

Config change result:

- `/etc/config/network` changed: no
- `/etc/config/firewall` changed: no
- WAN/PPPoE changed: no
- `/etc/config/podkop` changed: no
- Full router configs printed: no
- Manual router config edits: no

## Incidents

Before canary:

- open incidents: `0`
- critical incidents: `0`

After canary:

- open incidents: `1`
- critical incidents: `0`

Profile-path incident:

- incident id: `0e4312ba-6825-45af-aef5-da6e1d33d574`
- incident_type: `profile_path_failed`
- severity: `warning`
- final status: `open`
- created_at: `2026-07-01 10:30:33.948911+00`
- last_seen_at observed: `2026-07-01 10:37:41.694997+00`
- occurrence_count observed: `31`
- failed_seconds observed: `310`
- critical: no

The incident was not deleted or manually resolved because current health is still failing.

## Secret Scan

Canary-related output scanned:

- router trigger stdout/stderr files
- local restore stdout/stderr files

Scan results:

- raw access URL hits: `0`
- literal bearer secret hits: `0`
- private key block hits: `0`
- secret assignment hits: `0`
- long token-like hits: `0`

No raw access URLs, provider API keys, router tokens, app master key value, rclone config, restic password, decrypted secret values, or private key blocks were printed.

## Caveats

- The full automatic recovery chain was not proven.
- The provider refresh succeeded and advanced the assigned profile to version `4`.
- The router still has applied version `3` because apply command creation was blocked.
- The health state is currently `profile_path_failed` with one open warning incident.
- The command-polling daemon is healthy, but it had no command to pick up.
- The failure is not an agent-polling failure; it is a backend readiness-gate blocker before command creation.

## Blockers

Phase 5C.3 blocker:

- `router_apply_readiness()` blocks active recovery apply when `last_healthcheck_status` is `profile_path_failed`.

Why this blocks recovery:

- The watchdog-triggered failure that should be recovered sets router health to `profile_path_failed`.
- Active recovery then refreshes the provider profile successfully.
- Before queueing apply, readiness rejects the router because the last healthcheck is no longer proxy-verified.
- This prevents the new encrypted profile version from reaching the router.

Current pending state:

- profile/config version: `4`
- router applied_config_version: `3`
- command queue: clean
- active automation: disabled
- warning incident: open

No additional canary should be run until this is fixed or explicitly remediated.

## Recommendation

Broader automation: NO-GO.

Scheduled refresh: NO-GO.

Multi-router canary: NO-GO.

Next exact phase:

- Phase 5C.3.1: fix or explicitly handle the readiness-gate design for active recovery from `profile_path_failed`, then safely remediate the pending/unapplied version `4` state under a fresh backup and explicit approval.

Expected Phase 5C.3.1 scope:

- Adjust apply readiness so a controlled active recovery can queue the exact scoped apply when the failure being recovered is `profile_path_failed`, while still blocking unsafe router states such as missing listener, stopped sing-box, wrong port, missing encrypted URL, stale queue, or missing backup.
- Add tests proving profile-path failure recovery can queue exactly one apply while unsafe states remain blocked.
- Decide separately whether to queue the pending version `4` apply or perform another approved recovery path.

Do not start another canary, broader automation, scheduled refresh, mass push, or Phase 5D without separate approval.
