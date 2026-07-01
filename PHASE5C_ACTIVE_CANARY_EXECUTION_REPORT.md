# Phase 5C Active Canary Execution Report

## Status

Status: FAIL

Date: 2026-07-01

The single approved controlled active canary was executed once for the exact selected scope. It failed at provider refresh before any provider HTTP PATCH, encrypted access URL storage, router apply, or rollback.

No second canary was run.

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Deployment path: `/opt/vpn-control-panel`
- Deployed commit marker: `d9676cd`
- Deployed commit: `d9676cd Add backup repair and controlled canary runner`
- Previous Phase 5C.0.1 report commit: `19da9f6 Add phase 5C.0.1 canary runner deploy preflight report`

## Fresh Backup

Fresh backup was run immediately before the canary.

- Backup result: success
- Backup timestamp: `20260701T071351Z`
- Snapshot ID: `7c9f28b1`
- Snapshot time: `2026-07-01T07:14:39.205550622Z`
- Backup DB row id: `78faf336-ac18-48d1-b7f3-035a16562340`
- Backup DB status: `success`
- Backup DB file_name: `7c9f28b1`
- Backup DB size_bytes: `37136469`
- Backup DB checksum present: yes
- Remote confirmed: yes
- Restic locks after backup: none

No restic password, rclone config, `.env`, app master key, or decrypted values were printed.

## Selected Exact Scope

Validated scope used:

- client_id: `d964ad7d-8d00-497e-8184-18b43d455017`
- site_id: `e223ed3e-ebf5-4365-9dab-1ca8c5708c84`
- router_id: `eea7432f-634e-4411-99bb-af433d35f8aa`
- channel_id: `87740697-1496-4ca1-a584-b35dda0b618a`
- profile_id: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`
- provider_credential_id: `dc3dd79b-80cf-4acb-bfef-66e1ea337925`

The prompt contained a later typoed `site_id` with `1ca1`. Per instruction, the previously validated scope was used instead.

## Pre-Canary State

Server health before canary:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running
- public `/health`: `{"status":"ok"}`
- public `/version`: `edgelink-manager`, `0.5.1-observation`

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
- active actions since Phase 5B deploy lower bound: `0`
- provider refresh attempt count since Phase 5B deploy lower bound: `0`
- auto push count since Phase 5B deploy lower bound: `0`
- router apply count since Phase 5B deploy lower bound: `0`
- active canary count since Phase 5B deploy lower bound: `0`
- mass push count: `0`
- scheduled refresh policies: `0`

Profile and router versions before canary:

- profile/config version: `2`
- router applied_config_version: `2`

Router health before canary:

- health_status: `success_verified`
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

Router command-polling daemon state:

- `vpn-agent`: not running
- One-shot path inspected: `/usr/bin/vpn-agent`
- Because no apply command was queued, the one-shot router poll was not run.

## Final Preflight

The final preflight-only runner check immediately before the active canary passed.

- status: `ready`
- mode: `preflight`
- preflight status: `ready`
- destructive_executed: `false`
- fresh backup found: `7c9f28b1`
- router health: `success_verified`
- router readiness: enabled
- active lock: none
- running active action: none
- provider PATCH cap: `1`
- router apply cap: `1`
- reasons: none

Secret capability checks immediately before the active canary:

- provider credential decrypt probe: pass
- access URL decrypt probe: pass
- provider refresh metadata present: true
- decrypted values printed: no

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
- provider/apply caps intended by runner: provider `1`, apply `1`

Only one active canary command was started.

## Execution Result

Result: FAIL

Automation action:

- action id: `633e4da0-178a-4de5-8308-dab7cdedeeeb`
- final state: `refresh_failed`
- active command return code: `1`
- actual_refresh_executed flag: `true`
- actual_push_executed flag: `false`
- push_command_id: none
- refresh_started_at: `2026-07-01 07:20:25.710182+00`
- refresh_finished_at: `2026-07-01 07:20:25.785488+00`
- finished_at: `2026-07-01 07:20:25.818138+00`
- error_message: `secret_storage_recovery_mode`

State transitions:

- `observed_failure`
- `eligible_for_refresh`
- `refresh_started`
- `refresh_failed`

Root cause:

- The CLI active execution path failed before provider HTTP/PATCH because secret storage was not initialized in the CLI process.
- The failing detail was `secret_storage_recovery_mode`.
- The pre-canary manual decrypt probes passed, so the stored credential and access URL secrets were present and decryptable when the app key was initialized.
- The issue is the canary runner CLI process initialization path, not missing provider credentials.

## Provider Result

- Provider refresh attempt recorded by automation action: yes
- External provider HTTP PATCH executed: no
- External provider PATCH count: `0`
- Provider PATCH cap exceeded: no
- Provider result: failed before provider HTTP/PATCH
- Provider failure reason: `secret_storage_recovery_mode`
- Encrypted access URL stored: no new storage event
- Raw URL printed: no
- Provider API key printed: no

Important counter caveat:

- `automation_actions.actual_refresh_executed=true` was set before the CLI failed to decrypt the provider credential.
- This is an internal refresh-attempt marker, not proof that an external provider PATCH was sent.
- The external provider PATCH count for this canary is `0` because failure occurred before provider HTTP/PATCH construction.

## Apply Result

- Router apply executed: no
- Apply command queued: no
- Apply count during canary: `0`
- Apply success/failure: not applicable
- Router one-shot agent poll run: no
- Rollback executed: no
- Rollback result: not applicable
- Pending/unapplied state: no new provider URL was stored and no new profile version was created

## Versions

- Old profile/config version: `2`
- New profile/config version: `2`
- Old applied_config_version: `2`
- New applied_config_version: `2`
- Pending/unapplied: no

## Post-Canary Health

Immediate post-canary router health:

- sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- backend-recorded health_status: `success_verified`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- applied_config_version: `2`

Observation after closure:

- health_status remained: `success_verified`
- watchdog_status remained: `healthy`
- watchdog_consecutive_failures remained: `0`
- sing_box_status remained: `running`
- applied_config_version remained: `2`
- watchdog_last_check_at observed after closure: `2026-07-01 07:23:47.82372+00`
- new active actions after closure: `0`
- provider refresh attempts after closure: `0`
- auto apply after closure: `0`
- active locks after observation: `0`
- stuck locks after observation: `0`
- open incidents after observation: `0`
- critical incidents after observation: `0`

## Final Guardrails

Final guardrails after canary failure and observation:

- mode: `dry_run`
- dry_run_only: `true`
- kill_switch_enabled: `true`
- global_automation_enabled: `false`
- auto_refresh_allowed: `false`
- auto_push_allowed: `false`
- active_enabled_at: `null`
- active locks: `0`
- stuck locks: `0`
- active action running: no
- mass push count: `0`
- scheduled refresh policies: `0`

## Safety Counts

During canary window:

- active canary commands started: `1`
- automation actions created: `1`
- internal provider refresh attempts: `1`
- external provider PATCH count: `0`
- auto push/apply count: `0`
- router apply command count: `0`
- rollback count: `0`
- mass push count: `0`
- scheduled refresh count: `0`

After closure:

- new active actions after closure: `0`
- provider refresh attempts after closure: `0`
- auto push/apply after closure: `0`
- active locks: `0`
- stuck locks: `0`

## Config Safety

Post-canary config hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `25dfd50b7f29521b61d9b6cf4a0260baf21766c7d3fb0ef415b257a61ca50ef7`

Config change result:

- `/etc/config/network` changed: no
- `/etc/config/firewall` changed: no
- WAN/PPPoE changed: no
- `/etc/config/podkop` changed: no
- Full router configs printed: no

## Incidents

- Open incidents before canary: `0`
- Critical incidents before canary: `0`
- Open incidents after canary: `0`
- Critical incidents after canary: `0`
- Incidents deleted: no
- Audit logs deleted: no

No rollback failure incident was needed because rollback was not executed.

## Secret Scan

Canary output files scanned:

- `/tmp/phase5c-active.json`
- `/tmp/phase5c-active.err`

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

- The router command-polling daemon was not running before the canary. This did not affect the final result because provider refresh failed before any apply command was queued.
- The active runner marks `actual_refresh_executed=true` before decrypting provider credentials and before sending provider HTTP/PATCH. This can overstate external provider PATCH activity when secret initialization fails early.
- The CLI runner path needs explicit secret-storage initialization before it can safely perform provider refresh.

## Blockers

Blocking issue for rerunning Phase 5C active canary:

- `automation-canary-run --execute-active` fails with `secret_storage_recovery_mode` because the CLI process does not initialize the Fernet/app master key before provider refresh.

No customer-impacting router failure is present.

## Recommendation

Broader automation: NO-GO.

Watchdog-triggered simulated failure canary still needed: yes, but only after the active canary runner is fixed and a separately approved active canary succeeds.

Next exact phase:

- Phase 5C.1: repair CLI secret-storage initialization for `automation-canary-run`, add regression tests proving active CLI can access encrypted provider credentials without printing secrets, deploy the fix, rerun backup/preflight/dry-run only, and stop for a new GO/NO-GO decision before any second active canary.

Do not rerun the active canary without separate explicit approval.
