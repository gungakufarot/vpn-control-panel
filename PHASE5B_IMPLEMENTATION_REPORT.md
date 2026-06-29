# Phase 5B Implementation Report

Date: 2026-06-30

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Product: EdgeLink Manager

Starting HEAD before Phase 5B local implementation: `4fdcce8e837cc17dd1fea9679cdbe34840739c94`

Current pre-commit HEAD: `4fdcce8e837cc17dd1fea9679cdbe34840739c94`

## Summary

Phase 5B implemented a guarded active automation path behind strict policy gates, exact scope allowlists, a default-on kill switch, scoped locks, active action state tracking, and separate active/dry-run counters.

Active automation remains disabled by default. No real active canary was run. No watchdog provider refresh or automatic router push was executed.

## Code Changes

Changed files:

- `apps/backend/migrations/012_phase5b_active_guardrails.sql`
- `apps/backend/app/main.py`
- `apps/backend/app/cli.py`
- `apps/backend/tests/test_phase3e.py`
- `apps/frontend/src/App.jsx`

Backend changes:

- Added Phase 5B policy fields and safe defaults.
- Added active eligibility evaluator with deny-by-default semantics.
- Added exact allowlist evaluation for client, site, device, channel, and profile scope.
- Added active action state tracking.
- Added scoped locks with TTL and stale lock recovery.
- Added scoped active counter reset markers without deleting action/audit history.
- Split dry-run decision counters from active attempt counters.
- Added guarded provider refresh and independently gated auto-push path.
- Refactored profile refresh persistence so manual and guarded active paths share encrypted storage and redacted metadata handling.
- Added active command-result handling for push success, push failure, rollback success, and rollback failure.
- Added read-only status APIs.

CLI changes:

- Added read-only automation show/counter/eligibility/simulation commands.
- Added safe dry-run enable, disable-all, and stop-switch engage commands.
- Added dangerous scoped active metadata, allowlist, active counter reset, kill-switch disable, and manual refresh commands.
- Dangerous commands require `--i-understand-this-can-change-customer-access`.
- Disabling the kill switch also requires `--disable-kill-switch`.
- Active metadata configuration keeps the kill switch enabled unless `--disable-kill-switch` is explicitly provided.

Frontend changes:

- Channel detail shows Phase 5B state/counters/locks/results.
- UI can enable/disable dry-run monitoring and engage the stop switch.
- UI cannot enable active execution.
- UI cannot disable the kill switch.
- UI cannot run provider refresh from the active automation path.
- UI cannot trigger automatic push or mass push.

## Migration Summary

Migration: `apps/backend/migrations/012_phase5b_active_guardrails.sql`

The migration is additive and safe for existing production data:

- Adds nullable or defaulted columns to `channel_automation_policies`.
- Creates `automation_actions`.
- Creates `automation_locks`.
- Creates `automation_counter_resets`.
- Adds Phase 5B metadata columns to `automation_decisions`.
- Adds indexes for scope/state lookups.
- Does not drop, truncate, or delete existing data.
- Does not store plaintext secrets.
- Does not store raw access URLs.

Verification method after deploy:

- `schema_migrations` contains `012_phase5b_active_guardrails.sql`.
- `channel_automation_policies` has Phase 5B columns.
- `automation_actions`, `automation_locks`, and `automation_counter_resets` exist.

## Policy Defaults

Required safe defaults are implemented:

- `mode = dry_run`
- `global_automation_enabled = false`
- `dry_run_only = true`
- `kill_switch_enabled = true`
- `auto_refresh_allowed = false`
- `auto_push_allowed = false`
- allowlists default to empty UUID arrays
- `active_enabled_at = null`
- active action default state is `observed_failure`, not running
- locks are created only by explicit active execution attempts and have no active default rows

Unknown, missing, null, or malformed policy values deny active action because every active path requires explicit truthy safe values and exact allowlist matches. Missing allowlist values fail closed.

## Kill Switch Behavior

The kill switch blocks active provider refresh and active auto-push.

Default policy has `kill_switch_enabled = true`.

CLI behavior:

- `automation-configure-active` keeps `kill_switch_enabled = true` by default.
- Disabling the kill switch requires both `--i-understand-this-can-change-customer-access` and `--disable-kill-switch`.
- Engaging the kill switch is treated as a safe action and does not require dangerous confirmation.

Rollback failure behavior:

- Sets `kill_switch_enabled = true`.
- Sets `global_automation_enabled = false`.
- Sets `auto_refresh_allowed = false`.
- Sets `auto_push_allowed = false`.
- Creates a critical incident with sanitized metadata.

## State Machine

Supported states:

- `observed_failure`
- `eligible_for_refresh`
- `refresh_started`
- `refresh_failed`
- `refresh_succeeded`
- `push_started`
- `push_failed`
- `push_succeeded`
- `healthcheck_started`
- `healthcheck_failed`
- `rollback_started`
- `rollback_failed`
- `rollback_succeeded`
- `success_verified`
- `blocked_by_policy`
- `blocked_by_kill_switch`
- `blocked_by_cooldown`
- `blocked_by_attempt_limit`
- `blocked_by_allowlist`
- `blocked_by_ineligible_health_status`

Each state transition is recorded in `automation_actions.state_history` using sanitized metadata.

## Locking

Active lock scope is exact:

`router_id + channel_id + profile_id`

Lock behavior:

- One active operation per exact scope.
- Lock TTL: 900 seconds.
- Released or expired locks are removed/recoverable before acquiring a new lock.
- Live locks block duplicate provider refresh.

## Counter Separation

Dry-run counters:

- Count only `automation_decisions` with `decision_mode = dry_run`.
- Simulation options remain dry-run/simulation only.

Active counters:

- Count only `automation_actions` where `actual_refresh_executed = true`.
- Exclude `is_simulation = true`.
- Apply exact scope key.
- Use `active_enabled_at` lower bound.
- Also respect scoped `automation_counter_resets.reset_after` lower bound.

Existing Phase 5A/5A.1 dry-run simulation data does not become active attempt history. Existing incidents and audit history are preserved.

## Provider Refresh Gate Behavior

Provider refresh requires all of the following:

- policy enabled
- `mode = active`
- `global_automation_enabled = true`
- `dry_run_only = false`
- `kill_switch_enabled = false`
- `auto_refresh_allowed = true`
- exact allowlist match for client, site, device, channel, and profile
- eligible health status
- cooldown not active
- active attempt limit not exhausted
- provider account present
- provider credential present
- no live active lock for the exact scope
- non-simulation source

If any condition is missing or malformed, provider refresh is blocked.

## Auto-Push Gate Behavior

Auto-push is independent from provider refresh.

Auto-push requires:

- provider refresh success
- `auto_push_allowed = true`
- `dry_run_only = false`
- `kill_switch_enabled = false`
- exact allowlist match
- router apply readiness success

If auto-push is blocked, no router command is created.

## Provider Refresh Without Push

Implemented behavior when provider refresh is allowed but auto-push is blocked:

- Provider refresh may execute only after provider gates pass.
- New access URL is stored encrypted.
- Raw URL is not logged.
- Profile/config version increments according to existing refresh behavior.
- Router `applied_config_version` remains unchanged because no router command is created.
- Action records `refresh_started` then `refresh_succeeded`.
- Action then records `blocked_by_policy` with a redacted push result showing provider-refresh-only and the auto-push gate reasons.
- Action is not marked `success_verified`.
- Incident remains open/pending unless a later independent health success resolves it.
- No automatic router command is created.

This prevents provider refresh success from being misrepresented as full customer recovery.

## UI/API Changes

Read-only APIs added:

- `/api/internet-channels/{channel_id}/automation-status`
- `/api/channels/{channel_id}/automation-status`

Status includes sanitized policy/context/counters/locks/actions.

UI shows:

- mode
- dry-run state
- active state
- kill switch state
- provider refresh allowed/blocked
- auto-push allowed/blocked
- dry-run counters
- active counters
- lock status
- last active action state
- last provider/push/rollback results
- warning that active mode is CLI-only and scoped

## Tests Added

Backend tests now cover:

- active policy changes require explicit confirmation
- kill switch blocks active refresh
- allowlist mismatch blocks active refresh
- provider refresh can be allowed while auto-push remains blocked
- provider-refresh-without-push is not marked `success_verified`
- dry-run attempts do not count as active attempts
- ineligible health statuses block active refresh
- CLI dangerous action without confirmation is rejected
- confirmation alone keeps kill switch enabled
- kill switch disable requires separate flag
- kill switch disable works only with both flags
- safe stop command parses
- read-only status command parses

## Local Validation Results

- Backend syntax: PASS, `python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py`
- Backend tests: PASS, `29 passed, 4 skipped`
- Frontend build: PASS, `npm run build`
- OpenWrt shell syntax: PASS
- Frontend restricted-term scan: PASS, no matches in source or built bundle
- Public export dry-run: PASS, `term_hits=0`, `secret_hits=0`, `scan_status=passed`, `publish_status=not_published`
- Sourcemaps: PASS, no `.map` files found
- Test caches in git status: PASS, none present

## Safety Proof

Active automation disabled by default:

- migration defaults are safe
- backend defaults are safe
- CLI active configuration keeps the kill switch on unless a second explicit flag disables it
- UI cannot enable active execution

No provider PATCH occurred:

- no real active canary was run
- tests use mocks/stubs for provider-refresh paths
- no watchdog provider refresh was triggered locally

No automatic push occurred:

- no active canary was run
- no watchdog auto-push was triggered locally
- tests assert no router command is created when auto-push is blocked

No mass push occurred.

No router network, firewall, WAN, or PPPoE changes were made.

## Known Blockers

None for local implementation.

## Recommendation

Phase 5B implementation locally: PASS

Deploy with disabled defaults: GO

Phase 5C active canary: NO-GO until separate explicit approval

Stop statement:

- Phase 5C was not started.
- No real active canary was run.
- Active automation remains disabled by default.
