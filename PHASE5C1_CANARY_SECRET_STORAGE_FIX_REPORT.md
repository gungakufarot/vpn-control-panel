# Phase 5C.1 Canary Secret Storage Fix Report

## Status

Status: PASS

Date: 2026-07-01

Phase 5C.1 repaired the canary runner secret-storage initialization path, deployed the fix, and verified production backup, preflight-only, and dry-run behavior.

No second active canary was run.

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Deployment path: `/opt/vpn-control-panel`
- Fix commit: `1dacbf0 Fix canary runner secret storage initialization`
- Deploy marker after fix: `1dacbf0`

## Previous Failed Phase 5C Summary

- Phase 5C report commit: `d899c89 Add phase 5C active canary execution report`
- Failed action id: `633e4da0-178a-4de5-8308-dab7cdedeeeb`
- Final state: `refresh_failed`
- Failure reason: `secret_storage_recovery_mode`
- External provider PATCH: `0`
- Router apply count: `0`
- Rollback: no
- Router stayed healthy: yes
- Guardrails restored after failure: yes

## Root Cause

The active canary runner was executed as `python -m app.cli`, which imports the application module but does not run the FastAPI lifespan handler.

The FastAPI lifespan initializes the Fernet secret-storage globals, but the CLI path did not. As a result, active provider refresh entered `get_secret()` with uninitialized secret storage and failed with `secret_storage_recovery_mode` before provider HTTP/PATCH construction.

The manual decrypt probe passed because it explicitly initialized the app master key in-process before probing. Preflight-only and dry-run had passed because they checked secret references and metadata, but did not probe the same active execution secret-storage path.

## Fix Summary

Changed files:

- `apps/backend/app/main.py`
- `apps/backend/tests/test_phase3e.py`

Implementation summary:

- Added `initialize_secret_storage(require_existing_key=True)` for CLI/active runner use.
- The initializer reads the mounted app master key, initializes Fernet, checks the stored installation fingerprint, and refuses recovery-mode/missing/invalid key states.
- Added `canary_secret_storage_readiness(context)`.
- Canary preflight now uses the same secret-storage readiness path required by active execution.
- Preflight now decrypt-probes the provider credential using the initialized active secret-storage path.
- Preflight now decrypt-probes the current access URL using the initialized active secret-storage path.
- Preflight now performs a non-persistent encrypt/decrypt self-check.
- If secret storage is unavailable, recovery-mode, provider credential decrypt fails, access URL decrypt fails, or encrypt self-check fails, preflight blocks before opening the active canary window.
- Failure remains redacted and does not include raw secret values.

Behavior after fix:

- `preflight-only` verifies active execution secret-storage readiness without provider/router mutation.
- `dry-run` verifies the same path without provider/router mutation.
- Destructive execution remains gated by `--execute-active` and `--i-understand-this-can-change-customer-access`.
- Guardrail restoration remains in the active execution finally/exception path.

## Tests Added

Added regression tests for:

- Secret readiness initializes before decrypt probes.
- Preflight blocks before active window if secret storage is unavailable.
- Missing app master key blocks preflight before provider refresh.
- Invalid/recovery-mode app master key blocks preflight before provider refresh.
- Provider credential decrypt failure blocks provider PATCH and router apply.
- Access URL decrypt failure blocks provider PATCH and router apply.
- Access URL encrypt self-check failure blocks provider PATCH and router apply.
- Valid secret readiness no longer returns `secret_storage_recovery_mode`.
- Preflight verifies active secret-storage readiness without opening the active window or executing provider refresh.

Existing tests also continue to cover:

- Dangerous confirmation gating.
- Dry-run non-mutation.
- Guardrail restore on exception.
- Active path provider/apply caps.
- No stuck lock in tested exception paths.

## Local Validation

Commands run locally:

- `python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py`
- `bash -n scripts/backup-now.sh`
- `PYTHONPATH=apps/backend DATABASE_URL='postgresql://test:test@localhost/test' REDIS_URL='redis://localhost:6379/0' /tmp/opencode/phase3f-venv/bin/python -m pytest apps/backend/tests`
- `scripts/public-export.sh --dry-run`
- `git diff --check`

Results:

- Python compile: passed
- Backup script syntax: passed
- Backend tests: `44 passed, 4 skipped`
- Public export dry-run: `term_hits=0`, `secret_hits=0`, `scan_status=passed`, `publish_status=not_published`
- Diff whitespace check: passed
- Frontend build: not run locally because frontend code was not changed in this phase

Changed-file secret scan:

- No raw access URLs were added.
- No provider API keys were added.
- No router tokens were added.
- No app master key value was added.
- No rclone secrets were added.
- No restic password value was added.
- No decrypted secret values were added.
- No private key blocks were added.
- Broad scan hits were existing code references to token/key variable names, not secret values.

## Deployment Result

Deployment method:

- Verified production guardrails were safe before deployment.
- Created a server-side backup tar for replaced files under `/opt/vpn-control-panel/deploy-backups/`.
- Copied only the changed code/test files into `/opt/vpn-control-panel`.
- Rebuilt/recreated services with the existing Docker Compose deployment command.
- Updated `/opt/vpn-control-panel/.deploy-commit` only after backend health was healthy.

Fix commit deployed:

- `1dacbf0 Fix canary runner secret storage initialization`

Deploy marker:

- `1dacbf0`

Post-deploy services:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running

Public endpoints after deploy:

- `/health`: `{"status":"ok"}`
- `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

## Fresh Backup After Fix

Production backup command run:

- `/opt/vpn-control-panel/scripts/backup-now.sh`

Result:

- Backup result: success
- Backup timestamp: `20260701T074602Z`
- Snapshot ID: `327bab1a`
- Snapshot time: `2026-07-01T07:48:00.557538252Z`
- Backup DB row id: `40bf62bd-4a4c-4ad5-95d9-f7ec14d27267`
- Backup DB status: `success`
- Backup DB file_name: `327bab1a`
- Backup DB size_bytes: `37180411`
- Backup DB checksum present: yes
- Remote confirmed: yes
- Restic locks after backup: none

No restic password, rclone config, `.env`, app master key, or decrypted values were printed.

## Preflight-Only Verification After Fix

Command mode:

- preflight-only
- no `--execute-active`

Selected scope:

- client_id: `d964ad7d-8d00-497e-8184-18b43d455017`
- site_id: `e223ed3e-ebf5-4365-9dab-1ca8c5708c84`
- router_id: `eea7432f-634e-4411-99bb-af433d35f8aa`
- channel_id: `87740697-1496-4ca1-a584-b35dda0b618a`
- profile_id: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`
- provider_credential_id: `dc3dd79b-80cf-4acb-bfef-66e1ea337925`

Result:

- status: `ready`
- mode: `preflight`
- preflight status: `ready`
- destructive_executed: `false`
- fresh backup found: `327bab1a`
- active execution secret storage readiness: true
- secret storage initialized: true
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

## Dry-Run Verification After Fix

Command mode:

- `--dry-run`
- no `--execute-active`

Result:

- status: `ready`
- mode: `dry_run`
- preflight status: `ready`
- destructive_executed: `false`
- active execution secret storage readiness: true
- provider PATCH cap: `1`
- router apply cap: `1`
- reasons: none

Provider PATCH executed during dry-run: no

Router apply executed during dry-run: no

Rollback executed during dry-run: no

Active action created during dry-run: no

Active lock stuck after dry-run: no

## Final Safety

Final guardrails:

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
- scheduled refresh policies: `0`

Safety counts after failed Phase 5C and Phase 5C.1 verification:

- Failed Phase 5C action preserved: yes
- Active actions since failed Phase 5C start: `1`
- Internal refresh-attempt markers since failed Phase 5C start: `1`
- External provider success/PATCH evidence since failed Phase 5C start: `0`
- Router apply count since failed Phase 5C start: `0`
- Auto push count since failed Phase 5C start: `0`
- Mass push count since failed Phase 5C start: `0`
- Active actions after Phase 5C.1 fix deploy: `0`
- Refresh attempts after Phase 5C.1 fix deploy: `0`
- Push attempts after Phase 5C.1 fix deploy: `0`

Router final state:

- health_status: `success_verified`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- local sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- applied_config_version: `2`

Incidents:

- open incidents: `0`
- critical incidents: `0`

## Attempt And Counter Handling

- Failed Phase 5C action was preserved.
- Audit history was preserved.
- No failed canary action was deleted.
- No audit logs were deleted.
- No global counter reset was performed.
- No exact-scope counter reset/lower-bound was used in this phase.
- The failed pre-provider action does not leave a stuck lock.
- The canary runner preflight does not block on the historical failed action because it is terminal and not running.
- Generic active attempt accounting still records one internal refresh-attempt marker from the failed Phase 5C action; broader automation remains disabled and kill switch remains on.

## Secret Scan Result

Report and changed files were scanned for sensitive patterns.

Results:

- Raw access URLs: none
- Provider API keys: none
- Router tokens: none
- App master key values: none
- Rclone secrets: none
- Restic password values: none
- Decrypted secret values: none
- Private key blocks: none
- Long token-like strings: none found in new report content

No raw secrets were printed during production backup, preflight-only, or dry-run verification.

## Blockers

No blockers remain for a separately approved second controlled active canary attempt.

The second active canary was not run in this phase.

## Recommendation

Second controlled active canary: GO, subject to separate explicit operator approval.

Next exact phase if approved:

- Phase 5C.2: run one second controlled active canary for the exact selected scope, with fresh backup and preflight immediately before execution, and with no broader automation enabled afterward.

Do not start Phase 5C.2 automatically. Do not start watchdog-triggered simulated failure canary, broader automation, or Phase 5D without separate approval.
