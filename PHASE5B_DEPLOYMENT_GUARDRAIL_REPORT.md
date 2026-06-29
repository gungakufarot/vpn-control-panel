# Phase 5B Deployment Guardrail Report

Date: 2026-06-30

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Product name: EdgeLink Manager

Deployment path: `/opt/vpn-control-panel`

Router target used for non-mutating validation: `root@192.168.1.1:22`

## Commits

Starting local HEAD before Phase 5B.1: `4fdcce8e837cc17dd1fea9679cdbe34840739c94`

Phase 5B implementation commit HEAD: `5e5189705aca751f31e8929bfd6d242c54d8e176`

Implementation push result: pushed to `origin/UI-control-panel-ulukman`

Previous deploy marker before deploy: `15749f9`

New deploy marker after deploy: `5e5189705aca751f31e8929bfd6d242c54d8e176`

## Backup

Fresh backup before deploy: PASS

Backup timestamp: `20260629T180903Z`

Backup snapshot ID: `4f78aef0`

Notes:

- Backup completed successfully after transient Google Drive/rclone rate-limit retries.
- No restic password, rclone config, `.env`, master key, decrypted values, or secret material was printed intentionally or recorded in this report.

## Deployment

Deployment method:

- Copied only expected Phase 5B files into `/opt/vpn-control-panel`.
- Preserved server-only `.env`, `secrets`, runtime, backups, and existing volumes.
- Rebuilt/recreated backend and frontend with existing Docker Compose config.
- Did not run active canary.
- Did not call provider refresh from watchdog.
- Did not trigger router push.
- Did not change router network/firewall/WAN/PPPoE.

Implementation files deployed:

- `apps/backend/app/main.py`
- `apps/backend/app/cli.py`
- `apps/backend/migrations/012_phase5b_active_guardrails.sql`
- `apps/backend/tests/test_phase3e.py`
- `apps/frontend/src/App.jsx`
- `PHASE5B_IMPLEMENTATION_REPORT.md`

Operational note:

- An initial file-copy command placed several files at the deployment root without preserving paths. Those misplaced files were created by this deployment attempt and were immediately removed. Correct path-preserving copy was then completed. No server secret/runtime/router files were touched.

## Migration 012

Migration: `012_phase5b_active_guardrails.sql`

Result: PASS

Applied at: `2026-06-29 18:14:21.110173+00:00`

Verification method:

- Read-only query against `schema_migrations` inside the backend container.
- Result: `migration_012=applied`.

Migration safety summary:

- Additive schema only.
- No table drops.
- No data deletion.
- No migration history rewrite.
- No plaintext secrets.
- No raw access URLs.
- Safe defaults for active automation.

## Service Health

Docker Compose status after deploy:

- backend: running, healthy
- frontend: running
- postgres: running, healthy
- redis: running, healthy
- caddy: running

Backend internal `/health`: `{"status":"ok"}`

Public `/health`: `{"status":"ok"}`

Public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Deploy marker after deploy: `5e5189705aca751f31e8929bfd6d242c54d8e176`

## Runtime Automation Policy

Checked channel: `87740697-1496-4ca1-a584-b35dda0b618a`

Checked router: `eea7432f-634e-4411-99bb-af433d35f8aa`

Checked profile: `7bbfe260-6cd4-4e56-b31d-0da19c8661f9`

Runtime values after deploy:

- `mode = dry_run`
- `enabled = true`
- `global_automation_enabled = false`
- `dry_run_only = true`
- `kill_switch_enabled = true`
- `auto_refresh_allowed = false`
- `auto_push_allowed = false`
- `active_enabled_at = null`
- allowlisted clients: `0`
- allowlisted sites: `0`
- allowlisted routers: `0`
- allowlisted channels: `0`
- allowlisted profiles: `0`

Guardrail result:

- Active automation disabled by default: PASS
- Kill switch enabled by default: PASS
- Provider refresh from watchdog blocked by policy/kill switch: PASS
- Auto-push from watchdog blocked by policy/kill switch: PASS
- Empty allowlists are non-matching by default: PASS
- Unknown/missing/null policy values deny active action: PASS by code review and evaluator defaults

## Safety Proof Counts

Window lower bound used for deploy counts: `2026-06-29T18:14:00Z`

Post-deploy counts:

- active actions since deploy: `0`
- active provider refresh executions since deploy: `0`
- active push executions since deploy: `0`
- active provider audit events since deploy: `0`
- active push queued audit events since deploy: `0`
- automation apply commands since deploy: `0`
- all apply commands since deploy: `0`
- active locks: `0`
- stuck/expired unreleased locks: `0`
- real active canary count: `0`
- mass push count: `0`

Conclusion:

- Provider PATCH from watchdog after Phase 5B deploy: `0`
- Automatic push/apply from watchdog after Phase 5B deploy: `0`
- Real active canary: `0`
- Mass push: `0`

## Dry-Run And Active Counter Separation

Production history snapshot:

- dry-run decisions total: `227` at first snapshot, later increasing during observation
- active decisions total: `0`
- active actions total: `0`
- simulation actions total: `0`
- resolved simulation incidents: `2`
- active counter reset rows: `0`

Observation confirmed:

- Dry-run decisions continued to increment while router watchdog reported failures.
- Active actions stayed `0`.
- Active provider events stayed `0`.
- Active push events stayed `0`.

Old Phase 5A/5A.1 simulation history remains audit history and does not count as active attempt budget.

Active counters use `active_enabled_at` and scoped reset lower bound. `active_enabled_at` remains `null` because active automation was not enabled.

## Active Status API

Checked endpoints:

- `/api/internet-channels/87740697-1496-4ca1-a584-b35dda0b618a/automation-status`
- `/api/channels/87740697-1496-4ca1-a584-b35dda0b618a/automation-status`

API verification method:

- FastAPI TestClient inside the backend container with a read-only dependency override.
- Printed only sanitized summary fields.
- Did not print raw response JSON.
- Secret-pattern scan on response summary source: no raw access URL, provider API key, router token, or bearer value patterns detected.

Sanitized API result summary:

- policy mode: `dry_run`
- global automation: `false`
- dry-run only: `true`
- kill switch: `true`
- provider refresh allowed: `false`
- auto-push allowed: `false`
- allowlist counts: all `0`
- dry-run attempts in current window: `0`
- active attempts: `0`
- active attempts remaining: `3`
- active lock present: `false`
- recent active actions: `0`
- last provider refresh result: none
- last push result: none
- last rollback result: none

## UI Safety

Deployed frontend assets:

- `assets/index-B7lIlkM7.js`
- `assets/index-JRhvTruZ.css`

UI behavior verified by source/deployed bundle inspection:

- Shows Phase 5B state/counters/locks/results.
- Shows active automation disabled.
- Shows kill switch engaged.
- Shows provider refresh blocked.
- Shows auto-push blocked.
- Allows safe dry-run enable/disable.
- Allows engaging stop switch.
- Does not expose a UI path to enable active execution.
- Does not expose a UI path to disable kill switch.
- Does not expose a UI path to run provider refresh from active automation.
- Does not expose a UI path to automatic push or mass push.

Frontend scan results:

- frontend source restricted-term files: `0`
- deployed restricted-term files: `0`
- sourcemap files: `0`
- raw access URL files: `0`
- bearer value files: `0`
- router token marker files: `0`
- broad `api_key` marker files: `1`, file `assets/index-B7lIlkM7.js`

The `api_key` marker is a false positive for a public form/field marker category, not a secret value. No provider API key value was found or printed.

Public export dry-run after deploy:

- `term_hits=0`
- `secret_hits=0`
- `scan_status=passed`
- `publish_status=not_published`

## CLI Safety

CLI behavior from code/tests:

- Dangerous commands require `--i-understand-this-can-change-customer-access`.
- Active metadata configuration keeps `kill_switch_enabled = true` unless `--disable-kill-switch` is explicitly supplied.
- Disabling kill switch requires both the dangerous confirmation flag and `--disable-kill-switch`.
- Engaging stop switch is safe and does not require dangerous confirmation.
- Disabling automation is safe and does not require dangerous confirmation.
- Read-only commands are available for status/counters/eligibility/simulation and do not print secrets by design.

## Locking Status

Runtime lock state:

- active locks: `0`
- stuck/expired unreleased locks: `0`
- recent active actions: `0`

No active lock was created during deploy or observation.

## Active State Machine Status

Runtime active state:

- active actions total: `0`
- blocked-by-policy active actions: `0`
- blocked-by-kill-switch active actions: `0`
- refresh executions: `0`
- push executions: `0`

The active state machine was deployed but did not execute because active automation remains disabled and kill switch remains enabled.

## Provider Refresh Without Push

Implemented and tested behavior:

- Provider refresh can be independently allowed while auto-push remains blocked.
- If refresh succeeds but push is blocked, new profile material is stored encrypted and no router command is created.
- Router applied version remains unchanged until a later explicit successful push.
- Action records `refresh_succeeded` and then `blocked_by_policy` with redacted push result.
- Action is not marked `success_verified`.
- Incident is not falsely resolved as full customer recovery.

Runtime after deploy:

- No provider-refresh-without-push path was executed.
- No provider PATCH from watchdog occurred.

## Router Non-Mutating Verification

Commands were read-only only.

Before hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`

Non-mutating healthcheck result:

- `HEALTH_STATUS=sing_box_down`
- direct IP reported
- profile path IP empty
- `SING_BOX_STATUS=stopped`
- `MIXED_PROXY_PORT=2080`
- `BACKEND_OK=1`
- `BACKEND_HEALTH=ok`
- `LISTENER_2080=0`
- `PING_OK=1`

One safe read-only diagnostic pass:

- `sing_box_service=not_running`
- `sing_box_process=present`
- `listener_2080=missing`
- `watchdog_service=running`
- `last_good_config_version=2`
- old failover cron count: `0`
- podkop list update cron count from checked crontab: `0`

After hashes:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`

Router DB status after deploy:

- router status: `podkop_running`
- podkop status: `podkop_running`
- sing-box status: `stopped`
- last healthcheck status: `sing_box_down`
- watchdog status: `failing`
- watchdog last health status: `sing_box_down`
- watchdog consecutive failures: `261`
- applied config version: `2`
- last apply status: `success_verified`

Router safety result:

- `/etc/config/network` unchanged: PASS
- `/etc/config/firewall` unchanged: PASS
- WAN/PPPoE changed: NO
- profile push performed: NO
- router rollback performed: NO
- active automation performed: NO

Router health result: BLOCKED by non-mutating healthcheck failure `sing_box_down`.

Recommended next debugging task:

- Separate router-only diagnosis of why `sing-box` service status is not running and `127.0.0.1:2080` listener is missing, without changing WAN/firewall/network and without running active automation.

## Runtime Observation

Observation window:

- start: `2026-06-29 18:24:11.027789+00:00`
- end: `2026-06-29 18:25:16.053221+00:00`

Observation delta:

- watchdog health success count delta: `0`
- watchdog health failure count delta: `5`
- open incidents delta: `0`
- critical incidents delta: `0`
- dry-run decisions delta: `5`
- active decisions delta: `0`
- active actions delta: `0`
- blocked-by-policy active actions delta: `0`
- blocked-by-kill-switch active actions delta: `0`
- active refresh executed delta: `0`
- active push executed delta: `0`
- active provider events delta: `0`
- active push events delta: `0`
- active locks delta: `0`
- stuck locks delta: `0`

Observation result:

- Dry-run/watchdog reporting continued.
- Active automation remained blocked/disabled.
- No provider PATCH from watchdog.
- No automatic push/apply from watchdog.
- No critical incident from Phase 5B deployment.

## Validation Results

Local pre-commit validation:

- py_compile: PASS
- pytest: PASS, `29 passed, 4 skipped`
- frontend build: PASS
- OpenWrt shell syntax: PASS
- frontend restricted-term scan: PASS
- public export dry-run: PASS
- sourcemaps: PASS, none

Post-deploy validation:

- backend py_compile inside deployed backend container: PASS
- backend pytest in disposable validation container: PASS, `29 passed, 4 skipped`
- frontend build from server compose context: PASS
- OpenWrt shell syntax on deployed scripts: PASS
- frontend source restricted-term scan: PASS, `0`
- public export dry-run: PASS, `term_hits=0`, `secret_hits=0`, `scan_status=passed`, `publish_status=not_published`
- deployed frontend restricted-term scan: PASS, `0`
- deployed sourcemaps: PASS, `0`
- deployed raw access URL scan: PASS, `0`
- router healthcheck: BLOCKED, `sing_box_down`

Validation notes:

- A first server pytest attempt failed because the disposable container lacked `PYTHONPATH`.
- A second server pytest attempt failed because production admin test env made TestClient login write audit IP `testclient` into an `inet` column.
- Final server pytest was run with `ADMIN_EMAIL` and `ADMIN_PASSWORD` explicitly empty for test parity with local validation, yielding the expected `29 passed, 4 skipped`.
- A broad deployed frontend `api_key` marker matched one public asset by category only; no secret value was found or printed.

## Incidents Summary

- open incidents: `1`
- open critical incidents: `0`
- open incident type: `sing_box_down`
- resolved simulation incidents: `2`

The open incident is router health related and not caused by active automation. Active automation did not execute.

## Blockers

Router health verification blocker:

- Step name: Router non-mutating verification
- Operation attempted: `/usr/bin/vpn-agent-healthcheck`
- Sanitized error summary: health status `sing_box_down`, service status `stopped`, listener `127.0.0.1:2080` missing, backend reachable, ping ok, config version remains `2`
- Deploy happened: yes
- Commit/push happened: yes
- Current safety state: active automation disabled, kill switch enabled, provider refresh blocked, auto-push blocked, no active actions, no active locks, no provider PATCH, no auto-push
- Recommended next debugging task: separate router-only non-mutating diagnosis of `sing-box` service/listener state before any Phase 5C canary

No database migration blocker.

No application health blocker.

No frontend sanitation blocker.

## Recommendation

Phase 5B.1 deployment guardrails: PASS for application deployment and automation guardrails; PARTIAL overall due router health verification blocker.

Later Phase 5C controlled active canary: NO-GO.

Required before Phase 5C:

- Resolve or explain router `sing_box_down` / missing listener state with a separate approved non-mutating diagnostic task.
- Reconfirm router health `success_verified`.
- Keep active automation disabled until explicit separate approval.

## Stop Statement

Phase 5C was not started.

No real active canary was run.

Active automation remains disabled.

Kill switch remains enabled.

No provider PATCH from watchdog occurred.

No automatic router push from watchdog occurred.

No mass push occurred.
