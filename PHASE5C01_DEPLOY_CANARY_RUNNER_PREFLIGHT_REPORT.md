# Phase 5C.0.1 Deploy Canary Runner Preflight Report

## Status

Status: PASS

Date: 2026-07-01

No active canary was executed in this phase.

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Deployment path: `/opt/vpn-control-panel`
- Previous deploy marker: `5e5189705aca751f31e8929bfd6d242c54d8e176`
- New deploy marker: `d9676cd`
- Deployed commit: `d9676cd Add backup repair and controlled canary runner`

## Deployment

Deployment method:

- Created a server-side backup tar of the files replaced by this deployment under `/opt/vpn-control-panel/deploy-backups/`.
- Copied only the changed Phase 5C.0 files into `/opt/vpn-control-panel` while preserving paths.
- Rebuilt/recreated services with Docker Compose using the existing deployment command.
- Updated `/opt/vpn-control-panel/.deploy-commit` only after backend health became healthy.

Changed files deployed:

- `apps/backend/app/main.py`
- `apps/backend/app/cli.py`
- `apps/backend/tests/test_phase3e.py`
- `scripts/backup-now.sh`
- `PHASE5C0_BACKUP_REPAIR_AND_CANARY_RUNNER_REPORT.md`

No server `.env`, app master key, rclone config, backup secrets, provider credentials, access URLs, router tokens, or router config files were printed or edited.

## Service Health

Pre-deploy services:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running

Post-deploy services:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running

Final service check:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running

## Public Endpoints

Pre-deploy:

- `/health`: `{"status":"ok"}`
- `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Post-deploy:

- `/health`: `{"status":"ok"}`
- `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

## Guardrails

Pre-deploy guardrails:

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
- provider PATCH count since Phase 5B deploy lower bound: `0`
- auto push count since Phase 5B deploy lower bound: `0`
- router apply count since Phase 5B deploy lower bound: `0`
- active canary count since Phase 5B deploy lower bound: `0`
- mass push count since Phase 5B deploy lower bound: `0`
- scheduled refresh policies: `0`

Post-deploy guardrails:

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
- provider PATCH count since Phase 5B deploy lower bound: `0`
- auto push count since Phase 5B deploy lower bound: `0`
- router apply count since Phase 5B deploy lower bound: `0`
- active canary count since Phase 5B deploy lower bound: `0`
- mass push count since Phase 5B deploy lower bound: `0`
- scheduled refresh policies: `0`

Final guardrails after preflight and dry-run:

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
- provider PATCH count since Phase 5B deploy lower bound: `0`
- auto push count since Phase 5B deploy lower bound: `0`
- router apply count since Phase 5B deploy lower bound: `0`
- active canary count since Phase 5B deploy lower bound: `0`
- mass push count since Phase 5B deploy lower bound: `0`
- scheduled refresh policies: `0`

## Fresh Backup

Command run:

- `/opt/vpn-control-panel/scripts/backup-now.sh`

Result:

- Backup result: success
- Backup timestamp: `20260701T055424Z`
- Snapshot ID: `ea1c4f9d`
- Snapshot time: `2026-07-01T05:54:38.503608742Z`
- DB backup row id: `efcf8715-bfab-4c2b-b994-a06ac5ad0779`
- DB status: `success`
- DB file_name: `ea1c4f9d`
- DB size_bytes: `37040448`
- DB checksum present: yes
- DB started_at: `2026-07-01 05:54:24.846027+00`
- DB finished_at: `2026-07-01 05:55:29.861949+00`
- Remote confirmed: yes
- Restic locks after backup: none
- Retry behavior observed: no retry failure messages were emitted during this run
- Stale-lock cleanup: script ran the cleanup path by design; no remaining lock was found after backup

No restic password, rclone config, `.env`, master key, or decrypted values were printed.

## Canary Runner Verification

Command checked:

- `python -m app.cli automation-canary-run --help`

Result:

- Command exists: yes
- Safe default behavior documented: yes
- `--dry-run` option present: yes
- `--execute-active` option present: yes
- `--i-understand-this-can-change-customer-access` option present: yes
- Destructive execution was not run: yes

## Selected Scope

Selected scope used for preflight-only and dry-run checks:

- client_id: `d964ad7d-8d00-497e-8184-18b43d455017`
- site_id: `e223ed3e-ebf5-4365-9dab-1ca8c5708c84`
- router_id: `eea7432f-634e-4411-99bb-af433d35f8aa`
- channel_id: `87740697-1496-4ca1-a584-b35dda0b618a`
- profile_id: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`
- provider_credential_id: `dc3dd79b-80cf-4acb-bfef-66e1ea337925`

Provider credential scope resolution:

- Exact linked provider credential row count: `1`
- Ambiguous provider credential: no
- No raw provider API key printed: yes
- No raw access URL printed: yes

Secret capability probes:

- Provider credential decrypt probe: pass
- Access URL decrypt probe: pass
- Provider refresh metadata present: true
- Decrypted values printed: no

## Preflight-Only Canary Check

Command mode:

- preflight-only
- no `--execute-active`

Result:

- status: `ready`
- preflight status: `ready`
- exact scope valid: yes
- relationships valid: yes
- fresh backup found: yes
- provider credential present: yes
- provider credential decrypt probe: pass
- access URL decrypt probe: pass
- provider refresh metadata present: true
- router health from backend state: `success_verified`
- sing-box status from backend state: `running`
- router readiness: enabled
- active lock: none
- running active action: none
- provider PATCH cap: `1`
- router apply cap: `1`
- destructive action executed: false
- guardrails remained safe: yes

## Dry-Run Canary Check

Command mode:

- `--dry-run`
- no `--execute-active`

Result:

- status: `ready`
- mode: `dry_run`
- preflight status: `ready`
- reasons: none
- provider PATCH cap: `1`
- router apply cap: `1`
- destructive action executed: false
- provider PATCH count after dry-run: `0`
- router apply count after dry-run: `0`
- rollback count after dry-run: `0`
- active actions after dry-run: `0`
- active locks after dry-run: `0`
- kill switch remained on: yes
- active automation remained disabled: yes

## Router Health

Router read-only checks:

- sing-box process: running
- `127.0.0.1:2080` listener: present
- backend reachable from router: yes

Backend-recorded router health:

- health_status: `success_verified`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- applied_config_version: `2`

No provider refresh, router apply, rollback, service restart, firewall reload, network reload, or router configuration edit was performed.

## Validation

Production validation results:

- Backend syntax: passed, `python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py`
- Backup script syntax: passed, `bash -n scripts/backup-now.sh`
- Backend pytest suite: passed in a disposable backend test container, `35 passed, 4 skipped`
- Frontend build: passed in a disposable Node container because the production host does not have `npm`
- Public export dry-run: passed, `term_hits=0`, `secret_hits=0`, `scan_status=passed`, `publish_status=not_published`
- Changed deployed file scan: passed
- Deployed frontend restricted-term scan: `0`
- Deployed frontend sourcemaps: `0`

Validation caveat:

- The first backend pytest invocation inherited production admin environment variables and mounted tests at a shortened path. It failed due to test harness environment issues, not due to the Phase 5C.0.1 deployment. It was rerun with production admin variables unset, the deployed repository mounted read-only at its normal path shape, and `rsync` installed only inside the disposable test container. The rerun passed.

## Restricted And Secret Scan

Changed deployed file scan results:

- raw access URL hits: `0`
- literal bearer secret hits: `0`
- private key block hits: `0`
- restic password assignment hits: `0`
- Timeweb token assignment hits: `0`
- app master key assignment hits: `0`
- missing changed files in scan: `0`

Deployed frontend scan results:

- restricted term hits: `0`
- sourcemap files: `0`

## Safety Proof

- Active canary run: no
- `--execute-active` used: no
- Active canary window opened: no
- Kill switch disabled: no
- Provider PATCH count: `0`
- Provider refresh: no
- Router apply count: `0`
- Router profile push: no
- Rollback: no
- Mass push: `0`
- Scheduled refresh: `0`
- `/etc/config/network` changed: no
- `/etc/config/firewall` changed: no
- WAN/PPPoE changed: no
- Provider credentials edited: no
- Access URLs edited: no
- Raw access URLs printed: no
- Provider API keys printed: no
- Router tokens printed: no
- App master key printed: no
- Rclone config secrets printed: no
- Restic password printed: no
- Decrypted secret values printed: no
- Active automation disabled at end: yes
- Kill switch remains on at end: yes

## Blockers

No blockers remain for a separately approved Phase 5C active canary attempt.

## Recommendation

Recommendation for Phase 5C active canary: GO, subject to separate explicit operator approval.

Next phase must not start automatically. If approved, rerun the fresh preflight immediately before the active canary and use the exact selected scope above. The destructive command must include both `--execute-active` and `--i-understand-this-can-change-customer-access`.
