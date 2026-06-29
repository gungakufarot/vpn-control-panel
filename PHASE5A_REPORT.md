# Phase 5A Report

Date: 2026-06-29

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Product name: `EdgeLink Manager`

Deployment path: `/opt/vpn-control-panel`

Router target used: `root@192.168.1.1:22`

## Status

Phase 5A is complete.

Automatic dry-run health monitoring, incident detection, incident deduplication, task creation, and dry-run auto-refresh decision evaluation were implemented and deployed. The watchdog is enabled on the test router in dry-run-only mode and observed healthy without false incidents.

No automatic provider PATCH, automatic profile refresh, automatic profile push, mass push, scheduled refresh, WAN/PPPoE change, `/etc/config/network` change, `/etc/config/firewall` change, old failover cron enablement, raw access URL reveal, or Phase 5B work was performed.

## Commits

- Phase 5A runtime code: `aa295f0 Add phase 5A watchdog dry-run flow`.
- Server deployment marker: `/opt/vpn-control-panel/.deploy-commit = aa295f0`.
- This report records the final Phase 5A verification after runtime deployment.

## Server Preflight

- Server path `/opt/vpn-control-panel` is a deployed copy, not a git checkout.
- Server deploy marker before Phase 5A runtime deploy: `8c60a45`.
- Compose status before work: backend healthy, frontend running, postgres healthy, redis healthy, caddy running.
- Public `/health`: `{"status":"ok"}`.
- Public `/version`: `{"name":"edgelink-manager","version":"0.3.0-phase3e"}`.

## Pre-Phase Backup

- Command: `/opt/vpn-control-panel/scripts/backup-now.sh`.
- Result: success.
- Backup timestamp: `20260629T115217Z`.
- Snapshot ID: `1592da95`.
- `restic -r rclone:gdrive:control-panel-backups snapshots` was run after backup and listed snapshot `1592da95` as latest.
- No backup secrets were printed.

## Pre-Watchdog Router Health

Pre-watchdog health before enabling service:

```text
status=success_verified
listener=127.0.0.1:2080
direct_ip=94.143.198.167
proxy_ip=77.90.60.67
direct_proxy_distinct=true
backend_health=ok
router_status=podkop_running
podkop_status=podkop_running
sing_box_status=running
last_apply_status=success_verified
applied_config_version=2
```

The precondition was healthy, so Phase 5A watchdog installation and dry-run enablement continued.

## Code Changes

Backend:

- Added migration `011_phase5a_watchdog.sql`.
- Added `channel_automation_policies` with Phase 5A dry-run-only defaults.
- Added router watchdog state fields on `routers`.
- Added incident dedup metadata: occurrence count, last seen, failed seconds, event JSON, and dry-run decision JSON.
- Added `automation_decisions` to record dry-run evaluations and simulated cooldown/attempt windows.
- Added router-auth policy endpoint: `GET /api/router/watchdog-policy`.
- Added router-auth incident endpoint: `POST /api/router/incidents`.
- Added authenticated channel policy endpoints under `/api/channels/{channel_id}/automation-policy`.
- Added safe simulation endpoint: `POST /api/channels/{channel_id}/simulate-watchdog`.
- Added `evaluate_auto_refresh_decision(incident)`.
- Added audit events for watchdog, incidents, and dry-run decisions.
- Watchdog decisions never call provider refresh and never queue apply commands.

Router scripts:

- Updated `/usr/bin/vpn-agent-healthcheck` classification to Phase 5A statuses.
- Added `/usr/bin/vpn-agent-watchdog`.
- Added `/etc/init.d/vpn-agent-watchdog`.
- Watchdog checks policy first, runs healthcheck, tracks local consecutive failures, reports classifications/incidents, and never changes Podkop config.

Frontend:

- Added channel automation controls.
- Added dry-run simulation buttons.
- Added device watchdog status fields.
- Added incident dry-run decision columns.
- Kept active auto-refresh disabled in UI.

## Policy Model

Default policy created for the selected channel:

```text
enabled=false
mode=dry_run
fail_threshold_seconds=30
check_interval_seconds=10
cooldown_seconds=300
max_attempts_per_window=3
attempt_window_seconds=900
min_devices_down=1
```

Policy after enabling dry-run monitoring:

```text
enabled=true
mode=dry_run
fail_threshold_seconds=30
check_interval_seconds=10
cooldown_seconds=300
max_attempts_per_window=3
attempt_window_seconds=900
min_devices_down=1
```

Phase 5A rejects attempts to set `auto_refresh_allowed=true`, `auto_push_allowed=true`, `dry_run_only=false`, or active mode.

## Health Classification

Updated router health classifications:

```text
success_verified
wan_down
backend_unreachable
sing_box_down
mixed_listener_missing
profile_path_failed
unknown
```

Only `profile_path_failed` is considered refresh-eligible by the dry-run decision engine. `wan_down` and backend/service/listener failures are not refresh-eligible.

## Deployment

- Backend and frontend were rebuilt/recreated from deployed source.
- Migration applied: `011_phase5a_watchdog.sql=True`.
- Server deployment marker: `aa295f0`.
- Runtime status after deploy:

```text
backend=healthy
frontend=running
postgres=healthy
redis=healthy
caddy=running
public_health={"status":"ok"}
public_version={"name":"edgelink-manager","version":"0.3.0-phase3e"}
```

Deployed frontend assets:

```text
assets/index-CpD0t5o-.js
assets/index-JRhvTruZ.css
```

Deployed frontend scan:

```text
frontend_sourcemaps=
frontend_forbidden_hits=
```

## Router Install

Router files changed or created:

```text
/usr/bin/vpn-agent-healthcheck
/usr/bin/vpn-agent-watchdog
/etc/init.d/vpn-agent-watchdog
/etc/rc.d/S99vpn-agent-watchdog
/tmp/vpn-agent-watchdog.state
```

Router files not changed by Phase 5A:

```text
/etc/config/network
/etc/config/firewall
WAN/PPPoE settings
Podkop profile config
old failover cron
```

Router install/status:

```text
watchdog_file_present=true
watchdog_init_present=true
watchdog_enabled=true
watchdog_service_status=running
healthcheck_status=success_verified
```

## Simulation Tests

API-level simulation start:

```text
phase5a_validation_started_at=2026-06-29T12:25:24.461959+00:00
```

Profile-path failure simulation:

```text
sim_profile_first_incident_id=701a07e8-7d99-4ddd-8f1d-f82fce27c9ba
sim_profile_first_occurrence_count=1
sim_profile_first_task_type=dry_run_auto_refresh_decision
sim_profile_first_would_refresh=True
sim_profile_first_blocked_by_policy=True
sim_profile_first_reason=dry_run_only
```

Deduplication and cooldown simulation:

```text
sim_profile_second_incident_id=701a07e8-7d99-4ddd-8f1d-f82fce27c9ba
sim_profile_second_occurrence_count=2
sim_profile_second_reason=dry_run_would_be_blocked_by_cooldown
sim_profile_second_cooldown_active=True
```

Attempt-limit simulation:

```text
sim_attempt_limit_reason=dry_run_would_be_blocked_by_attempt_limit
sim_attempt_limit_active=True
```

WAN down simulation:

```text
sim_wan_incident_type=wan_down
sim_wan_would_refresh=False
sim_wan_reason=health_status_not_eligible
```

Recovery simulation:

```text
sim_recovery_status=ok
sim_recovery_task_type=watchdog_recovery_simulation
```

Simulation incident/task summary:

```text
incident_1=profile_path_failed:resolved:occurrences=3:failed_seconds=30:would_refresh=false:reason=dry_run_would_be_blocked_by_attempt_limit
incident_2=wan_down:resolved:occurrences=1:failed_seconds=30:would_refresh=false:reason=health_status_not_eligible
task_1=dry_run_auto_refresh_decision:completed:dry_run_only
task_2=dry_run_auto_refresh_decision:completed:dry_run_would_be_blocked_by_cooldown
task_3=dry_run_auto_refresh_decision:completed:dry_run_would_be_blocked_by_attempt_limit
task_4=dry_run_auto_refresh_decision:completed:health_status_not_eligible
task_5=watchdog_recovery_simulation:completed:success_verified
```

Simulation safety checks:

```text
auto_apply_commands_after_validation_start=0
provider_patch_events_after_validation_start=0
```

## Real Watchdog Observation

Observation window:

```text
watchdog_observation_started_at=2026-06-29T12:26:38.239027+00:00
duration_seconds=210
```

Pre-enable one-shot watchdog check:

```text
watchdog_status=success_verified
consecutive_failures=0
failed_seconds=0
check_interval_seconds=10
```

Service state:

```text
watchdog_status_after_start=running
watchdog_status_after_observation=running
```

Observed healthy checks repeated every 10 seconds and logged only:

```text
watchdog_status=success_verified
consecutive_failures=0
failed_seconds=0
check_interval_seconds=10
```

Backend/router state after observation:

```text
router_watchdog_status=healthy
router_watchdog_last_check_at=2026-06-29 12:31:25.924477+00:00
router_watchdog_consecutive_failures=0
router_watchdog_last_health_status=success_verified
router_watchdog_failed_seconds=0
router_last_healthcheck_status=success_verified
router_applied_config_version=2
router_direct_ip=94.143.198.167
router_proxy_ip=77.90.60.67
```

Observation safety checks:

```text
watchdog_observation_new_incidents=0
watchdog_observation_open_incidents=0
watchdog_observation_provider_patch_events=0
watchdog_observation_apply_commands=0
```

## Audit Events

Audit events recorded after validation start:

```text
watchdog_enabled_dry_run=1
watchdog_health_success=23
watchdog_health_failure=4
incident_created=2
incident_updated=2
dry_run_decision_evaluated=4
dry_run_would_refresh=1
dry_run_blocked_by_policy=1
dry_run_blocked_by_cooldown=2
dry_run_blocked_by_attempt_limit=1
```

No audit metadata contains raw access URLs.

## Verification

Local verification:

```text
python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py: passed
PYTHONPATH=apps/backend /tmp/opencode/phase3f-venv/bin/python -m pytest apps/backend/tests with test DB/Redis env: 16 passed, 4 skipped
npm run build: passed
sh -n scripts/openwrt/vpn-agent-watchdog scripts/openwrt/vpn-agent-watchdog.init scripts/openwrt/vpn-agent-healthcheck scripts/openwrt/vpn-agent scripts/openwrt/vpn-agent-apply: passed
frontend restricted-term scan: no hits
frontend source maps: none
```

Runtime verification:

```text
backend=healthy
frontend=running
postgres=healthy
redis=healthy
caddy=running
public_health={"status":"ok"}
public_version={"name":"edgelink-manager","version":"0.3.0-phase3e"}
```

## Safety Results

Provider PATCH from watchdog:

```text
called=no
evidence=provider_patch_events_after_validation_start=0, watchdog_observation_provider_patch_events=0
```

Automatic profile push from watchdog:

```text
called=no
evidence=auto_apply_commands_after_validation_start=0, watchdog_observation_apply_commands=0
```

Automatic provider refresh:

```text
called=no
```

Mass push:

```text
called=no
```

Raw access URL exposure:

```text
occurred=no
```

Network/firewall/WAN/PPPoE changes:

```text
occurred=no
```

## Acceptance Criteria Status

- Fresh backup succeeds: passed, snapshot `1592da95`.
- Pre-watchdog health is `success_verified`: passed.
- Policy model exists: passed.
- Default automation mode is disabled/dry-run only: passed.
- Watchdog agent exists: passed.
- Watchdog classifies WAN/backend/service/listener/profile-path failures: passed.
- Router can report incidents: passed.
- Incident deduplication works: passed.
- Dry-run decision engine works: passed.
- UI shows automation policy: passed.
- UI shows dry-run decisions: passed.
- Simulation creates incidents/tasks without provider PATCH: passed.
- Real healthy watchdog observation creates no false incident for 3-5 minutes: passed with 210 seconds.
- Provider PATCH is never called automatically: passed.
- Auto push is never called: passed.
- No network/firewall/WAN/PPPoE changes are made: passed.
- No raw access URLs or secrets are printed/committed: passed for committed files and report.
- `PHASE5A_REPORT.md` created and pushed: passed with this report commit.

## Blockers

No Phase 5A blockers remain.

## Recommendation For Phase 5B

Do not proceed to actual auto-refresh without explicit confirmation.

Recommended next phase focus:

```text
1. observe dry-run watchdog over normal traffic for a longer period
2. review dry-run incident history and false-positive rate
3. only then design guarded auto-refresh execution with separate confirmation criteria
4. keep auto push and mass push disabled until explicit Phase 5B acceptance criteria exist
```
