# Phase 5C.0 Backup Repair And Canary Runner Report

## Status

Phase 5C.0 implementation and validation are complete.

No active canary was executed in this phase.

## Scope

Phase 5C.0 was limited to:

- Repairing the backup path so a fresh successful snapshot can be used as a hard precondition.
- Adding an explicit one-shot controlled canary runner with safe defaults.
- Validating the runner with preflight/dry-run tests only.
- Preserving production guardrails and avoiding customer-impacting actions.

The following were not performed:

- No provider PATCH request was made by this phase.
- No router apply command was triggered by this phase.
- No active canary window was opened by this phase.
- No kill switch was disabled in production by this phase.
- No scheduled refresh was enabled.
- No router network, firewall, WAN, provider credential, or access URL was changed.
- No rollback was triggered.

## Backup Repair

Changed file:

- `scripts/backup-now.sh`

Implemented repair details:

- `RESTIC_REPOSITORY` now honors `BACKUP_RESTIC_REPOSITORY` from the deployment environment.
- Restic calls now use retry/backoff settings.
- Restic calls now use `--retry-lock`.
- Rclone retry and timeout environment defaults are exported for restic's rclone backend.
- Stale-lock cleanup now runs before repository probe.
- Backup now confirms the saved snapshot before accepting success.
- A confirmed saved snapshot is accepted even if restic returns a non-zero result after the snapshot was saved and verified.
- Repository probe/init/backup/snapshot-confirmation paths now use retry wrappers.

Fresh backup result after repair:

- Result: success
- Snapshot: `d9453ace`
- Backup timestamp/path: `20260630T183138Z`
- DB row id: `ab04202d-ff3b-43cb-8018-f3233a51b6fa`
- DB status: `success`
- DB file name: `d9453ace`
- Size: `36238013`
- Checksum: present

Non-fatal caveat observed during backup:

- Docker printed a stale image warning for a missing image digest.
- The warning did not prevent the backup from completing or snapshot confirmation from succeeding.

## Canary Runner

Changed files:

- `apps/backend/app/main.py`
- `apps/backend/app/cli.py`
- `apps/backend/tests/test_phase3e.py`

New CLI command:

- `automation-canary-run`

Safe default behavior:

- Running the command without `--execute-active` is preflight-only.
- `--dry-run` performs the same safety checks and prints planned caps without provider or router mutation.
- Destructive execution requires both `--execute-active` and `--i-understand-this-can-change-customer-access`.

Required exact scope:

- `--client-id`
- `--site-id`
- `--router-id`
- `--channel-id`
- `--profile-id`
- `--provider-credential-id`

Preflight gates:

- Valid UUIDs for all scope IDs.
- Exact client, site, router, channel, profile, and provider credential relationship match.
- Exactly one active primary router binding for the channel.
- Exactly one channel assigned to the profile.
- Provider key secret reference present.
- Access profile secret reference present.
- Provider config id present.
- Provider refresh metadata payload present.
- Fresh successful backup row present, default max age 24 hours.
- Router apply readiness passes without re-running backup subprocess checks.
- Current automation policy is safe before opening any canary window.
- No live active automation lock for the exact scope.
- No running active automation action for the exact scope.

Execution safety model for the future active path:

- Opens active guardrails only after all preflight gates pass.
- Opens guardrails for exactly the supplied client/site/router/channel/profile scope.
- Caps provider refresh at one call through one `execute_active_auto_refresh` invocation.
- Caps router apply at one queued apply command through the existing active execution path.
- Restores safe guardrails in `finally` on success, failure, timeout, or exception.
- Releases the exact-scope lock on exception and timeout paths.
- Marks timeout as `push_failed` and cancels a still-queued apply command to prevent late pickup.
- Keeps CLI and audit output sanitized through existing `sanitize_value` handling.
- Uses only masked access URL metadata; no decrypted access URL is printed.

No schema migration was required because Phase 5B already added policy, action, decision, lock, and counter tables.

## Tests Added

Added tests in `apps/backend/tests/test_phase3e.py` for:

- Safe default parser behavior for `automation-canary-run`.
- Destructive active execution requiring the dangerous confirmation flag.
- Missing fresh successful backup blocking preflight.
- Dry-run not opening guardrails or executing active refresh.
- Active path passing explicit provider/apply caps and restoring guardrails.
- Exception path restoring guardrails and releasing the scope lock.

## Validation

Commands run:

- `python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py`
- `bash -n scripts/backup-now.sh`
- `PYTHONPATH=apps/backend DATABASE_URL='postgresql://test:test@localhost/test' REDIS_URL='redis://localhost:6379/0' /tmp/opencode/phase3f-venv/bin/python -m pytest apps/backend/tests`
- `npm run build` from `apps/frontend`
- `scripts/public-export.sh --dry-run`
- `git diff --check`

Results:

- Python compile: passed
- Backup shell syntax: passed
- Backend tests: `35 passed, 4 skipped`
- Frontend build: passed
- Public export dry-run: `term_hits=0`, `secret_hits=0`, `scan_status=passed`, `publish_status=not_published`
- Diff whitespace check: passed

Changed-file secret scan summary:

- No new raw provider API keys, router tokens, restic password values, Timeweb token values, SSH private keys, app master key values, backup archives, DB dumps, or decrypted access URLs were added.
- Existing broad-scan hits in `apps/backend/app/main.py` are pre-existing token-handling code and a public install command template, not newly introduced secret values.

## Guardrail Result

Final implementation state preserves the Phase 5C.0 restrictions:

- Destructive active canary is not the default.
- Destructive active canary requires exact scope and explicit confirmation.
- Fresh successful backup is a hard precondition.
- Active guardrails are automatically restored after any future one-shot run.
- Current phase did not run the destructive canary path.

## Files Changed

- `scripts/backup-now.sh`
- `apps/backend/app/main.py`
- `apps/backend/app/cli.py`
- `apps/backend/tests/test_phase3e.py`
- `PHASE5C0_BACKUP_REPAIR_AND_CANARY_RUNNER_REPORT.md`

## Next Phase Gate

Phase 5C active canary remains blocked until a new explicit operator decision is made to run:

- `automation-canary-run --execute-active --i-understand-this-can-change-customer-access ...`

That command must be run only after a fresh preflight confirms backup freshness, router readiness, exact scope, no active locks, and safe guardrails.
