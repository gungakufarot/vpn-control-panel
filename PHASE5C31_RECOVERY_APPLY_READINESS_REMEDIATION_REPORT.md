# Phase 5C.3.1 Recovery Apply Readiness Remediation Report

## Status

Status: PASS

Date: 2026-07-01

Phase 5C.3.1 fixed the recovery apply readiness blocker from Phase 5C.3 and safely remediated the exact pending version `4` state that already existed.

The remediation applied only the already-created pending profile/config version `4` for the selected scope. It did not run a provider refresh, provider PATCH, second canary, simulated failure, scheduled refresh, mass push, or broader automation.

Phase 5D was not started.

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Deployment path: `/opt/vpn-control-panel`
- Deployment tree git state: not a git checkout
- Previous Phase 5C.3 report commit: `66fa41e Add phase 5C.3 watchdog triggered canary report`
- Fix commit: `b187e13 Fix recovery apply readiness for profile path failures`
- Deploy marker after fix: `b187e13`

## Fresh Backup

A fresh production backup was run before deploying the readiness fix and before applying the pending version.

- Backup command: `/opt/vpn-control-panel/scripts/backup-now.sh`
- Backup result: success
- Backup timestamp: `20260701T110224Z`
- Snapshot ID: `4db3836c`
- Backup DB row id: `0ed12a2b-f272-4e9d-98f5-e0dfb7e32cfe`
- Backup DB status: `success`
- Backup DB size_bytes: `38482898`
- Backup DB checksum present: yes
- Backup started_at: `2026-07-01 11:02:24.481326+00`
- Backup finished_at: `2026-07-01 11:03:55.68702+00`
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

## Pre-Remediation State

Server health before remediation:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Guardrails before remediation:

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

Pending router/profile state before remediation:

- last_healthcheck_status: `profile_path_failed`
- watchdog_status: `failing`
- watchdog_consecutive_failures at precheck: `137`
- watchdog_failed_seconds at precheck: `1370`
- sing_box_status: `running`
- local sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- vpn-agent running: yes
- vpn-agent enabled: yes
- router applied_config_version: `3`
- profile/config version: `4`
- encrypted access URL present: yes
- open incidents: `1`
- critical incidents: `0`
- queued commands: `0`
- running commands: `0`

No provider refresh, apply command, or newer config version existed after Phase 5C.3 closure before remediation:

- provider refresh after `2026-07-01 10:30:49.442195+00`: `0`
- router apply after `2026-07-01 10:30:49.442195+00`: `0`
- newer versions greater than `4`: `0`

Pre-remediation router config hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `f16459eb40daf3e37ed7dc31ea5311d197d719f7e43f70b2b27d561286164c90`

Full router configs were not printed.

## Root Cause

Phase 5C.3 successfully advanced the assigned profile/config version from `3` to `4`, but no apply command was queued.

Root cause:

- Normal `router_apply_readiness()` required the last router healthcheck to be proxy-verified or `success_verified`.
- The failure being recovered was `profile_path_failed`, so health was intentionally not in the normal success state.
- The active recovery path therefore rejected the same state it needed to recover from and returned `last_healthcheck_not_proxy_verified`.

Safety conclusion:

- The blocked apply was not a vpn-agent polling failure.
- The blocked apply was not a router substrate failure.
- It was a backend readiness-gate design issue before command creation.

## Readiness Fix

Files changed in fix commit `b187e13`:

- `apps/backend/app/main.py`
- `apps/backend/app/cli.py`
- `apps/backend/tests/test_phase3e.py`

Backend changes:

- Split normal apply readiness from recovery apply readiness.
- Kept normal apply/canary readiness strict: last healthcheck must still be success/proxy verified.
- Added recovery readiness that can allow `profile_path_failed` only for the exact pending version and only with healthy local substrate.
- Added exact pending-version checks so recovery cannot create or choose a different version.
- Added dirty queue, critical incident, stuck lock, agent recency, backend reachability, listener, sing-box, and WAN/substrate guards.
- Added `queue_pending_recovery_apply(...)` to queue the exact existing pending version without provider refresh.
- Added CLI `automation-apply-pending-recovery` with the dangerous-action confirmation flag.

Regression tests added:

- Recovery apply is allowed for `profile_path_failed` when local substrate is healthy and pending version exists.
- Recovery apply is blocked when sing-box is down.
- Recovery apply is blocked when the local listener is missing.
- Recovery apply is blocked when backend reachability is false.
- Recovery apply is blocked when WAN is down.
- Recovery apply is blocked when vpn-agent is down or stale.
- Recovery apply is blocked when the queue is dirty.
- Recovery apply is blocked when a critical incident is open.
- Recovery apply is blocked when the pending config is missing.
- Recovery apply is blocked on scope/version mismatch.
- Normal apply readiness still requires success/proxy verified health.
- Pending recovery apply queues exactly one command without provider refresh or new config version.

## Validation Before Deploy

Local validation for fix commit `b187e13`:

- `python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py`: passed
- Backend tests: `57 passed, 4 skipped`
- `scripts/public-export.sh --dry-run`: passed, `term_hits=0`, `secret_hits=0`
- `git diff --check`: passed
- Diff secret scan hits: `0`

## Deployment

Deployment result:

- Fix commit pushed to origin: yes
- Backend rebuilt/recreated: yes
- Backend health before marker update: healthy
- Deploy marker after fix: `b187e13`

Post-deploy checks:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`
- guardrails remained dry-run/safe
- profile/config version remained `4`
- router applied_config_version remained `3` before the remediation apply
- queued commands remained `0` before the remediation apply
- running commands remained `0` before the remediation apply
- provider refresh after Phase 5C.3 closure remained `0`
- newer versions greater than `4` remained `0`

Recovery readiness probe after deploy:

- function: `router_recovery_apply_readiness(...)`
- config_version: `4`
- enabled: `true`
- mode: `recovery_apply`
- reasons: `[]`

## Pending Version Apply

The remediation queued exactly one apply command for the already-created pending version `4`.

CLI command used:

```bash
python -m app.cli automation-apply-pending-recovery --client-id d964ad7d-8d00-497e-8184-18b43d455017 --site-id e223ed3e-ebf5-4365-9dab-1ca8c5708c84 --router-id eea7432f-634e-4411-99bb-af433d35f8aa --channel-id 87740697-1496-4ca1-a584-b35dda0b618a --profile-id 7bbfe260-6cd4-4e56-b31d-0da19c8661f9 --provider-credential-id dc3dd79b-80cf-4acb-bfef-66e1ea337925 --config-version 4 --i-understand-this-can-change-customer-access
```

Apply queue result:

- phase marker: `5C.3.1`
- remediation start timestamp: `2026-07-01 11:17:47.231675+00`
- command id: `755448fa-40bb-4827-bdb7-fe46e8d2300a`
- command_type: `apply_connection_url`
- config_version: `4`
- created_at: `2026-07-01 11:17:59.541301+00`
- initial status: `queued`
- output file: `/tmp/phase5c31-apply.json`
- access URL in output: masked placeholder only
- provider refresh command run: no
- provider PATCH run: no
- new profile/config version created: no
- new encrypted access URL created: no

Autonomous vpn-agent pickup result:

- picked_up_at: `2026-07-01 11:18:04.751363+00`
- started_at: `2026-07-01 11:18:04.751363+00`
- finished_at: `2026-07-01 11:18:28.232419+00`
- final command status: `success`
- result_status: `success_verified`
- router backup path: `/etc/vpn-agent/backups/apply-20260701-111804`
- manual one-shot used: no
- rollback executed: no

## Post-Apply Health

Post-apply backend state:

- last_healthcheck_status: `success_verified`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- watchdog_failed_seconds: `0`
- sing_box_status: `running`
- router applied_config_version: `4`
- profile/config version: `4`
- last_apply_status: `success_verified`
- last_backup_path: `/etc/vpn-agent/backups/apply-20260701-111804`
- profile provider_refresh_status: `success`
- profile last_refreshed_at: `2026-07-01 10:30:34.910281+00`
- encrypted access URL present: yes

Post-apply router substrate:

- sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- vpn-agent process: running
- vpn-agent enabled: yes

Observation window after apply:

- health remained: `success_verified`
- watchdog_status remained: `healthy`
- watchdog_consecutive_failures remained: `0`
- watchdog_failed_seconds remained: `0`
- applied_config_version remained: `4`
- queued/running commands: `0`
- open incidents: `0`
- critical incidents: `0`
- active locks: `0`
- stuck locks: `0`
- new automation actions after apply: `0`
- provider refresh after apply: `0`
- apply commands after apply: `0`

## Incident Resolution

Incident remediated by success-health flow:

- incident id: `0e4312ba-6825-45af-aef5-da6e1d33d574`
- incident_type: `profile_path_failed`
- severity: `warning`
- status before remediation: `open`
- final status: `resolved`
- created_at: `2026-07-01 10:30:33.948911+00`
- last_seen_at: `2026-07-01 11:18:19.946099+00`
- resolved_at: `2026-07-01 11:18:19.946099+00`
- failed_seconds: `2090`
- occurrence_count: `208`

Audit result:

- audit preserved: yes
- incident deleted: no
- audit logs deleted: no
- resolving audit action: `incident_resolved_by_watchdog_success`
- audit source: `watchdog`
- audit incident_type: `profile_path_failed`
- audit created_at: `2026-07-01 11:18:19.959577+00`

The incident was not manually resolved. It resolved only after the router returned `success_verified`.

## Final Guardrails

Guardrails after remediation:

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

Broader automation remained disabled.

## Safety Counts

Phase 5C.3.1 counts:

- provider refresh after Phase 5C.3 closure: `0`
- provider refresh during Phase 5C.3.1: `0`
- apply commands during Phase 5C.3.1: `1`
- mass push during Phase 5C.3.1: `0`
- queued commands after remediation: `0`
- running commands after remediation: `0`
- active locks after remediation: `0`
- stuck locks after remediation: `0`
- open incidents after remediation: `0`
- critical incidents after remediation: `0`

No second canary, simulated failure, scheduled refresh, or broader automation ran.

## Config Safety

Post-remediation config hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `431f537d3c0ff4204caf69147461d9bf3bc822543501203f64274b362f3ba611`

Config change result:

- `/etc/config/network` changed: no
- `/etc/config/firewall` changed: no
- WAN/PPPoE changed: no
- `/etc/config/podkop` changed: yes, through the normal safe apply path for version `4`
- Full router configs printed: no
- Manual router config edits: no
- sing-box stopped: no
- Podkop stopped: no
- vpn-agent disabled: no

## Secret Scan

Scanned output:

- `/tmp/phase5c31-apply.json`

Initial scan results:

- raw access URL hits: `0`
- literal bearer secret hits: `0`
- private key block hits: `0`
- secret assignment hits: `0`
- long token-like hits: `0`

No raw access URLs, provider API keys, router tokens, app master key value, rclone config, restic password, decrypted secret values, or private key blocks were printed.

## Caveats

- This phase remediated an existing pending state; it did not run another provider refresh or canary.
- The normal active canary path was not re-run after the readiness fix.
- Broader automation remains disabled and unproven.
- Scheduled refresh remains disabled and unproven.
- Phase 5D remains not started.

## Recommendation

Phase 5C.3.1 remediation: PASS.

Broader automation: NO-GO without separate approval.

Scheduled refresh: NO-GO without separate approval.

Multi-router canary: NO-GO without separate approval.

Phase 5D: not started and NO-GO without separate approval.

Stop here unless separately instructed to proceed.
