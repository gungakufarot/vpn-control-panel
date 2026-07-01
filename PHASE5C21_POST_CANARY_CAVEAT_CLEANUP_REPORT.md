# Phase 5C.2.1 Post-Canary Caveat Cleanup Report

## Status

Status: PASS

Date: 2026-07-01

Phase 5C.2.1 resolved the remaining post-canary warning incident through a safe audited success-health path, restored router command-polling daemon readiness, and verified that no provider refresh, router apply, rollback, active canary, scheduled refresh, mass push, or broader automation ran in this phase.

Phase 5C.3 was not started.

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Local HEAD after fix: `71077a1 Fix post-canary incident recovery handling`
- Previous Phase 5C.2 report commit: `fe34db2 Add phase 5C.2 second active canary report`
- Deployment path: `/opt/vpn-control-panel`
- Deployment tree git state: not a git checkout
- Deploy marker before fix: `1dacbf0`
- Deploy marker after fix: `71077a1`

## Phase 5C.2 Summary

- Second controlled active canary result: `PASS WITH CAVEATS`
- Action id: `0fa5ab8d-0807-4b1f-88b6-84d139a21182`
- Provider refresh: success
- Router apply: `success_verified`
- Version change: `2 -> 3`
- Rollback: not executed
- Router health after observation: `success_verified`
- Guardrails restored: yes
- Broader automation enabled: no
- Scheduled refresh enabled: no
- Phase 5D started: no

## Current Safety Precheck

Server health before cleanup:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Guardrails before cleanup:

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
- active actions after Phase 5C.2 closure: `0`
- provider refresh attempts after Phase 5C.2 closure: `0`
- router apply commands after Phase 5C.2 closure: `0`
- mass push after Phase 5C.2 closure: `0`
- scheduled refresh: `0`

Router health before cleanup:

- health_status: `success_verified`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- applied_config_version: `3`
- local sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes

Baseline router config hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `f16459eb40daf3e37ed7dc31ea5311d197d719f7e43f70b2b27d561286164c90`

Precheck result: safe to continue.

## Backup Before DB-Mutating Fix

A fresh production backup was run before deploying the incident lifecycle fix because the fixed watchdog success path would resolve the stale incident in the database.

- Backup command: `/opt/vpn-control-panel/scripts/backup-now.sh`
- Backup result: success
- Backup timestamp: `20260701T090758Z`
- Snapshot ID: `eb269be1`
- Backup DB row id: `c385b207-5319-41d3-8cfb-763a5e0ddd4c`
- Backup DB status: `success`
- Backup DB file_name: `eb269be1`
- Backup DB size_bytes: `37339488`
- Backup DB checksum present: yes
- Backup started_at: `2026-07-01 09:07:59.062027+00`
- Backup finished_at: `2026-07-01 09:12:41.074217+00`

No backup secrets or decrypted values were printed.

## Warning Incident Investigation

Incident investigated:

- incident id: `44ad7aad-ec15-48f5-815f-c30eebee4ebc`
- incident_type: `profile_path_failed`
- severity: `warning`
- baseline status: `open`
- first_seen: `2026-07-01 08:22:07.011466+00`
- last_seen before cleanup: `2026-07-01 08:23:01.849298+00`
- occurrences: `5`
- failed_seconds: `70`
- router_id: `eea7432f-634e-4411-99bb-af433d35f8aa`
- channel_id: `87740697-1496-4ca1-a584-b35dda0b618a`
- linked profile in decision scope: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`
- linked active action via final decision: `7941781d-0a7b-4a6f-b281-bc5fb5e5d51f`

Timing classification:

- Created during Phase 5C.2 canary apply/restart window.
- Last seen before Phase 5C.2 canary closure at `2026-07-01 08:23:25.221026+00`.
- No incident or non-success automation action was seen after canary closure.
- Current router health was `success_verified`.
- Watchdog consecutive failures were `0`.

Classification:

- `C. expected temporary canary artifact not auto-resolved`
- `D. bug in incident lifecycle/auto-resolve`

Root cause:

- Actual router `success_verified` reports updated router health and audit, but did not resolve open health incidents.
- The existing admin recovery simulation path did resolve incidents, so the actual success-health path was missing equivalent incident lifecycle behavior.

Fix implemented:

- Added `resolve_health_incidents_after_success()` in `apps/backend/app/main.py`.
- Actual `success_verified` watchdog reports now resolve only open or acknowledged health incidents for the same router/channel.
- Health incident types resolved by this path are limited to router/channel health failures.
- Critical automation incidents are not resolved by this path.
- Each resolved incident gets an audit entry: `incident_resolved_by_watchdog_success`.
- Added regression test `test_watchdog_success_resolves_open_health_incidents_without_commands`.
- Test verifies no automation action or command row is created by the success-resolution path.

Deployment:

- Fix commit: `71077a1 Fix post-canary incident recovery handling`
- Backend rebuilt/recreated successfully.
- Deploy marker updated after backend health became healthy: `71077a1`

Resolution result:

- final status: `resolved`
- resolved_at: `2026-07-01 09:16:34.844701+00`
- last_seen_at after resolution: `2026-07-01 09:16:34.844701+00`
- audit preserved: yes
- audit action: `incident_resolved_by_watchdog_success`
- audit source: `watchdog`
- incidents deleted: no
- audit logs deleted: no

## Watchdog Blocked-By-Cooldown Action Analysis

Five watchdog-created action rows from the Phase 5C.2 active window were reviewed.

Actions:

- `81266776-4d75-4e7b-93e2-3ea6f71bff94`: created_at `2026-07-01 08:22:07.180585+00`, state `blocked_by_cooldown`
- `53054ecc-3213-4e9d-889e-7b86b83e9527`: created_at `2026-07-01 08:22:20.888309+00`, state `blocked_by_cooldown`
- `fba57e65-512b-4675-a031-057fa23d6518`: created_at `2026-07-01 08:22:34.633643+00`, state `blocked_by_cooldown`
- `b46a7be9-40f3-464b-acec-e718bb85d8f1`: created_at `2026-07-01 08:22:48.338932+00`, state `blocked_by_cooldown`
- `7941781d-0a7b-4a6f-b281-bc5fb5e5d51f`: created_at `2026-07-01 08:23:02.060273+00`, state `blocked_by_cooldown`

Common scope:

- router_id: `eea7432f-634e-4411-99bb-af433d35f8aa`
- channel_id: `87740697-1496-4ca1-a584-b35dda0b618a`
- profile_id: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`
- incident_id: `44ad7aad-ec15-48f5-815f-c30eebee4ebc`

Findings:

- Reason: `blocked_by_cooldown`
- Provider refresh attempted: no
- Router apply attempted: no
- Push command id: none
- Active lock acquired: no
- Stuck lock created: no
- They overlapped with the successful active canary action while its successful refresh put the scope into cooldown.
- They updated the incident decision/audit trail but did not mutate provider/router state.
- They did not affect active refresh counters because active attempt counting uses `automation_actions.actual_refresh_executed=true`, and these rows have `actual_refresh_executed=false`.
- They did not affect apply counters because `actual_push_executed=false` and no apply command was created.

Classification:

- `B. noisy but acceptable`

Fix decision:

- No code change was required before Phase 5C.3.
- The rows are audit/bookkeeping noise, not mutating behavior.
- A future cleanup can suppress duplicate cooldown action rows while an active controlled canary is already in progress, but this is not a blocker for the next controlled test.

## Router Command-Polling Daemon Investigation

Expected command-polling service:

- init service: `/etc/init.d/vpn-agent`
- daemon command: `/usr/bin/vpn-agent daemon`
- init script present: yes
- agent script present: yes
- apply script present: yes
- healthcheck script present: yes
- expected behavior: resident procd daemon polling `/api/router/next-command`
- poll interval source: router config, default `20` seconds

Baseline status:

- `vpn-agent` enabled at boot: no
- `vpn-agent` running: no
- `/etc/init.d/vpn-agent status` rc: `3`
- status text: `inactive`
- watchdog service enabled/running separately: yes
- command queue before start: clean
- queued commands before start: `0`
- running commands before start: `0`
- pending apply commands before start: `0`
- completed Phase 5C.2 apply command: `b423790f-701a-4e8a-90d7-473f0753cc88`, status `success`, result `success_verified`, config_version `3`

Safety decision:

- Safe to start/enable the command-polling daemon because there were no queued/running/stale commands.

Action performed:

- `/etc/init.d/vpn-agent enable`
- `/etc/init.d/vpn-agent start`

No router apply command was queued. No provider refresh was run.

Final daemon status:

- `vpn-agent` enabled at boot: yes
- `vpn-agent` running: yes
- `/etc/init.d/vpn-agent status` rc: `0`
- status text: `running`
- stale commands executed: no
- queued commands after start: `0`
- running commands after start: `0`
- completed commands after Phase 5C.2 closure: `0`
- apply commands after Phase 5C.2 closure: `0`
- router last_seen_at after daemon start: `2026-07-01 09:19:17.306115+00`

Heartbeat note:

- There is no dedicated daemon heartbeat column.
- The command-poll endpoint updates router `last_seen_at`; this advanced after the daemon was started.
- Watchdog health reporting also updates router liveness fields.

## Config Safety

Final router config hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `f16459eb40daf3e37ed7dc31ea5311d197d719f7e43f70b2b27d561286164c90`

Config change result:

- `/etc/config/network` changed: no
- `/etc/config/firewall` changed: no
- WAN/PPPoE changed: no
- `/etc/config/podkop` changed: no
- Manual access URL edit: no
- Manual provider credential edit: no
- Full router configs printed: no

## Final Safety

Final server health:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Final router health:

- health_status: `success_verified`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- local sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- applied_config_version: `3`
- last_apply_status: `success_verified`
- watchdog_last_check_at: `2026-07-01 09:18:11.78753+00`

Final incidents:

- open incidents: `0`
- critical incidents: `0`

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

Final closure counts after Phase 5C.2 closure:

- active actions after closure: `0`
- provider refresh attempts after closure: `0`
- push attempts after closure: `0`
- router apply commands after closure: `0`
- mass push after closure: `0`
- queued commands: `0`
- running commands: `0`

## Validation

Local validation after code change:

- `python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py`: passed
- `PYTHONPATH=apps/backend DATABASE_URL='postgresql://test:test@localhost/test' REDIS_URL='redis://localhost:6379/0' /tmp/opencode/phase3f-venv/bin/python -m pytest apps/backend/tests`: `45 passed, 4 skipped`
- `scripts/public-export.sh --dry-run`: `term_hits=0`, `secret_hits=0`, `scan_status=passed`, `publish_status=not_published`
- `git diff --check`: passed

Frontend build was not run because no frontend files were changed.

Deployment validation:

- Backend rebuilt and recreated from `/opt/vpn-control-panel/apps/backend`.
- Backend health reached `healthy` before deploy marker update.
- Public endpoints remained correct after deploy.
- Normal watchdog success report resolved the stale incident.

Secret scan:

- Diff-only scan for changed backend files: no raw access URLs or secret assignments in new content.
- Server canary output files were not reprinted.
- Report scan performed before commit.
- No provider API keys, router tokens, app master key value, rclone config, restic password, decrypted secret values, private key blocks, or raw access URLs were printed.

## Blockers

No Phase 5C.2.1 blocker remains.

Remaining prerequisite for Phase 5C.3:

- Phase 5C.3 still requires separate explicit approval.
- The watchdog-triggered simulated failure canary has not been started.
- Broader automation and scheduled refresh must remain disabled unless separately approved.

## Recommendation

Phase 5C.3 watchdog-triggered simulated failure canary: GO, subject to separate explicit operator approval.

Required preconditions for Phase 5C.3:

- Fresh backup immediately before the test.
- Confirm guardrails remain safe before temporarily enabling exact controlled scope.
- Confirm command-polling daemon remains running and enabled.
- Confirm command queue is clean before starting.
- Run only the approved watchdog-triggered simulated failure canary.
- Do not enable scheduled refresh, broader automation, mass push, or Phase 5D.

Stop here. Phase 5C.3 was not started.
