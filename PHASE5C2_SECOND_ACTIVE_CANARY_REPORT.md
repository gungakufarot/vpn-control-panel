# Phase 5C.2 Second Active Canary Report

## Status

Status: PASS WITH CAVEATS

Date: 2026-07-01

The separately approved second controlled active canary was executed exactly once for the exact selected scope. Provider refresh succeeded, one router apply command was queued, one router one-shot agent run applied it, and final health was verified.

Broader automation was not enabled. Phase 5D was not started.

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Deployment path: `/opt/vpn-control-panel`
- Deployed commit marker during canary: `1dacbf0`
- Previous Phase 5C.1 report commit: `a320779 Add phase 5C.1 canary secret storage fix report`

## Selected Exact Scope

Validated scope used:

- client_id: `d964ad7d-8d00-497e-8184-18b43d455017`
- site_id: `e223ed3e-ebf5-4365-9dab-1ca8c5708c84`
- router_id: `eea7432f-634e-4411-99bb-af433d35f8aa`
- channel_id: `87740697-1496-4ca1-a584-b35dda0b618a`
- profile_id: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`
- provider_credential_id: `dc3dd79b-80cf-4acb-bfef-66e1ea337925`
- provider config id: `221961`

No broader allowlists were used.

## Previous Failed Action Preservation

The previous Phase 5C failed action remains preserved for audit.

- failed action id: `633e4da0-178a-4de5-8308-dab7cdedeeeb`
- final state: `refresh_failed`
- error_message: `secret_storage_recovery_mode`
- actual_refresh_executed: `true`
- actual_push_executed: `false`
- push_command_id: none
- finished_at: `2026-07-01 07:20:25.818138+00`

No failed canary action, incident, or audit log was deleted.

## Fresh Backup

Fresh production backup was run immediately before the second active canary.

- Backup command: `/opt/vpn-control-panel/scripts/backup-now.sh`
- Backup result: success
- Backup timestamp: `20260701T081633Z`
- Snapshot ID: `51413b00`
- Snapshot time: `2026-07-01T08:16:45.996713315Z`
- Backup DB row id: `b24c9328-c6c3-4a76-b189-4feebfd4c535`
- Backup DB status: `success`
- Backup DB file_name: `51413b00`
- Backup DB size_bytes: `37217580`
- Backup DB checksum present: yes
- Remote confirmed: yes
- Restic locks after backup: none

No restic password, rclone config, `.env`, app master key, or decrypted values were printed.

## Pre-Canary State

Server health before canary:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Guardrails before canary:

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
- running actions: `0`
- scheduled refresh policies: `0`

Profile and router before canary:

- profile/config version: `2`
- router applied_config_version: `2`
- router health_status: `success_verified`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- local sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- open incidents: `0`
- critical incidents: `0`

Pre-canary config hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `25dfd50b7f29521b61d9b6cf4a0260baf21766c7d3fb0ef415b257a61ca50ef7`

Full router configs were not printed.

## Final Preflight

The final preflight-only runner check immediately before the active canary passed.

- status: `ready`
- mode: `preflight`
- preflight status: `ready`
- destructive_executed: `false`
- fresh backup found: `51413b00`
- active execution secret storage readiness: true
- provider credential decrypt probe: pass
- access URL decrypt probe: pass
- encryption self-check: pass
- router health: `success_verified`
- active lock: none
- running action: none
- provider PATCH cap: `1`
- router apply cap: `1`
- reasons: none

Provider PATCH executed during preflight: no

Router apply executed during preflight: no

## Canary Command

Command type:

- `python -m app.cli automation-canary-run`

Execution mode:

- active canary execution: yes
- destructive flags used: yes
- exact scope used: yes
- `--execute-active`: yes
- `--i-understand-this-can-change-customer-access`: yes
- `--wait-seconds`: `420`
- provider/apply caps: provider `1`, apply `1`

Only one active canary command was started in Phase 5C.2.

The CLI did not support explicit `--max-provider-refreshes` or `--max-apply-commands` flags; the runner's built-in preflight caps were used.

## Execution Result

Result: PASS

Automation action:

- action id: `0fa5ab8d-0807-4b1f-88b6-84d139a21182`
- action_type: `active_auto_refresh`
- final state: `success_verified`
- active command return code: `0`
- actual_refresh_executed: `true`
- actual_push_executed: `true`
- push_command_id: `b423790f-701a-4e8a-90d7-473f0753cc88`
- refresh_started_at: `2026-07-01 08:21:28.841646+00`
- refresh_finished_at: `2026-07-01 08:21:29.252645+00`
- push_started_at: `2026-07-01 08:21:43.392980+00`
- push_finished_at: `2026-07-01 08:23:25.119210+00`
- finished_at: `2026-07-01 08:23:25.221026+00`
- error_message: none

State transitions recorded:

- `observed_failure`
- `eligible_for_refresh`
- `refresh_started`
- `refresh_succeeded`
- `push_started`
- `push_succeeded`
- `healthcheck_started`
- `success_verified`

No raw access URL was printed in the report or terminal output. The action stored a masked access URL marker only.

## Provider Result

- Provider refresh attempt recorded by automation action: yes
- External provider HTTP result: success
- Provider status code: `200`
- Provider PATCH cap exceeded: no
- Old profile/config version: `2`
- New profile/config version: `3`
- Masked access URL marker present: yes
- Raw access URL printed: no
- Provider API key printed: no

## Apply Result

- Apply command id: `b423790f-701a-4e8a-90d7-473f0753cc88`
- command_type: `apply_connection_url`
- command status: `success`
- result_status: `success_verified`
- config_version: `3`
- picked_up_at: `2026-07-01 08:23:02.288423+00`
- started_at: `2026-07-01 08:23:02.288423+00`
- finished_at: `2026-07-01 08:23:25.063751+00`
- router backup_path: `/etc/vpn-agent/backups/apply-20260701-082302`
- error_message: none

Router command-polling daemon state:

- `vpn-agent`: not running before the apply
- One queued apply command was confirmed before running the router one-shot agent
- `/usr/bin/vpn-agent` was run exactly once as a one-shot
- one-shot output status: `success_verified`

Rollback:

- rollback executed: no
- rollback_result: `{}`

## Versions

- Old profile/config version: `2`
- New profile/config version: `3`
- Old router applied_config_version: `2`
- New router applied_config_version: `3`
- Profile provider_refresh_status after canary: `success`
- Profile last_refreshed_at: `2026-07-01 08:21:29.238722+00`
- Router last_apply_status after canary: `success_verified`
- Router last_backup_path after canary: `/etc/vpn-agent/backups/apply-20260701-082302`
- Pending/unapplied state: no

## Post-Canary Health

Immediate post-canary router health:

- sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- backend-recorded health_status: `success_verified`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- applied_config_version: `3`

Observation after closure:

- health_status remained: `success_verified`
- watchdog_status remained: `healthy`
- watchdog_consecutive_failures remained: `0`
- sing_box_status remained: `running`
- applied_config_version remained: `3`
- watchdog_last_check_at observed after closure: `2026-07-01 08:40:45.612224+00`
- new active actions after closure: `0`
- provider refresh attempts after closure: `0`
- push attempts after closure: `0`
- apply commands after closure: `0`
- active locks after observation: `0`
- stuck locks after observation: `0`
- critical incidents after observation: `0`

## Final Guardrails

Final guardrails after canary success and observation:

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
- mass push count after closure: `0`
- scheduled refresh policies: `0`

## Safety Counts

During canary window:

- active canary commands started: `1`
- automation actions created during window: `6`
- mutating active canary action: `1`
- cooldown-blocked watchdog bookkeeping actions: `5`
- internal provider refresh attempts: `1`
- successful provider refreshes: `1`
- auto push/apply attempts: `1`
- router apply command count: `1`
- rollback count: `0`
- mass push count: `0`
- scheduled refresh count: `0`

Cooldown-blocked actions during active window:

- `81266776-4d75-4e7b-93e2-3ea6f71bff94`: `blocked_by_cooldown`, no refresh, no push
- `53054ecc-3213-4e9d-889e-7b86b83e9527`: `blocked_by_cooldown`, no refresh, no push
- `fba57e65-512b-4675-a031-057fa23d6518`: `blocked_by_cooldown`, no refresh, no push
- `b46a7be9-40f3-464b-acec-e718bb85d8f1`: `blocked_by_cooldown`, no refresh, no push
- `7941781d-0a7b-4a6f-b281-bc5fb5e5d51f`: `blocked_by_cooldown`, no refresh, no push

After closure:

- new active actions after closure: `0`
- provider refresh attempts after closure: `0`
- push attempts after closure: `0`
- apply commands after closure: `0`
- active locks: `0`
- stuck locks: `0`

## Config Safety

Post-canary config hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `f16459eb40daf3e37ed7dc31ea5311d197d719f7e43f70b2b27d561286164c90`

Config change result:

- `/etc/config/network` changed: no
- `/etc/config/firewall` changed: no
- WAN/PPPoE changed: no
- `/etc/config/podkop` changed: yes, expected through the safe apply path for profile/config version `3`
- Full router configs printed: no
- Manual router config edits made: no

## Incidents

Before canary:

- open incidents: `0`
- critical incidents: `0`

After canary and observation:

- open incidents: `1`
- critical incidents: `0`

Open warning incident:

- incident id: `44ad7aad-ec15-48f5-815f-c30eebee4ebc`
- incident_type: `profile_path_failed`
- severity: `warning`
- status: `open`
- created_at: `2026-07-01 08:22:07.011466+00`
- last_seen_at: `2026-07-01 08:23:01.849298+00`
- failed_seconds: `70`

Assessment:

- The warning appeared during the apply/restart window.
- The final canary action still reached `success_verified`.
- Router health remained `success_verified` after multiple watchdog ticks.
- No critical incident is open.
- The incident was not deleted or mutated.

## Secret Scan

Canary output files scanned on the server:

- `/tmp/phase5c2-active.json`
- `/tmp/phase5c2-active.err`
- `/tmp/phase5c2-preflight.json`

Scan results:

- raw access URL hits: `0`
- literal bearer secret hits: `0`
- private key block hits: `0`
- restic password assignment hits: `0`
- Timeweb token assignment hits: `0`
- app master key assignment hits: `0`
- long token-like hits: `0`

No raw access URLs, provider API keys, router tokens, app master key, rclone secrets, restic password, decrypted values, private key blocks, or raw URL schemes were printed.

## Caveats

- One non-critical warning incident remains open and should be reviewed in the next safety step; it was not deleted.
- Five watchdog-created action rows were recorded during the active window, but all were `blocked_by_cooldown` and none performed provider refresh or router apply.
- The router command-polling daemon was inactive, so one router agent one-shot was required after exactly one queued apply command was confirmed.
- The active canary itself passed, but this does not approve broader automation.

## Blockers

No blocker remains for declaring the second controlled active canary itself successful.

Blockers remain for broader automation:

- The open warning incident needs review/resolution by the normal incident process.
- Watchdog-triggered simulated failure canary has not been started.
- Scheduled refresh and broader auto-push remain disabled and must stay disabled until separately approved.

## Recommendation

Second controlled active canary: PASS WITH CAVEATS.

Broader automation: NO-GO.

Next exact phase if approved:

- Review the warning incident and run the separately approved watchdog-triggered simulated failure canary, without enabling scheduled refresh or broader automation.

Do not start watchdog-triggered simulated failure canary, broader automation, or Phase 5D without separate approval.
