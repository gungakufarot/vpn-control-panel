# Autonomous Audit & Stabilization Report

## Status

Status: PASS

Date: 2026-07-01

Autonomous Audit & Stabilization Mode completed within the approved safety boundary. The audit found and fixed safe stabilization issues in readiness gates, command queue handling, incident closure safety, CLI preflight ordering, backup status/permissions, public export scanning, frontend public identifiers, and vpn-agent script handling.

No Phase 5D work was started.

No provider refresh/PATCH, router apply, mass push, scheduled refresh, new profile/config version, or broader automation ran during this audit.

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Start HEAD: `7b4cc25 Add phase 5C.3.1 recovery apply remediation report`
- Code fix commit: `dcabef4 Harden audit readiness and public export safety`
- Deployed marker after stabilization: `dcabef4`
- Deployment path: `/opt/vpn-control-panel`
- Deployment tree git state: not a git checkout

## Backups

Initial audit backup:

- Snapshot ID: `2da6e9ce`
- Backup DB row id: `f4597f23-a08e-4521-99be-b2da4a8dfa40`
- Status: `success`
- Size bytes: `39068825`
- Checksum present: yes
- Started at: `2026-07-01 12:04:41.55966+00`
- Finished at: `2026-07-01 12:06:52.101505+00`
- Snapshot visible remotely: yes
- Restic locks: `0`

Post-deploy backup with the hardened backup script:

- Snapshot ID: `0a3ed536`
- Backup DB row id: `7a5c1bbf-3e90-423f-8285-1450016061e5`
- Status: `success`
- Size bytes: `39125710`
- Checksum present: yes
- Started at: `2026-07-01 12:47:58.875966+00`
- Finished at: `2026-07-01 12:51:58.661452+00`
- Snapshot visible remotely: yes
- Restic locks: `0`

Backup readiness findings:

- Backup script retry behavior exists for stale-lock cleanup, repository probe/init, backup, and snapshot confirmation.
- Backup command timeout settings are configurable through `BACKUP_RESTIC_COMMAND_TIMEOUT_SECONDS`.
- Stabilization added `umask 077`, `700` work/restore directories, and `600` modes for copied secret-bearing files.
- Backend backup status probes now return structured failure/not-ready states on subprocess timeout or command errors instead of raising a 500/hanging readiness check.

No backup secrets, rclone config, restic password, app master key value, or decrypted values were printed.

## Server Health

Final server state:

- deploy marker: `dcabef4`
- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Post-deploy logs:

- backend log error-line hits: `0`
- backend log raw access URL hits: `0`
- backend log long-token-like hits: `0`
- frontend log error-line hits: `0`
- frontend log raw access URL hits: `0`
- frontend log long-token-like hits: `0`

## Guardrails

Final guardrail state for the selected channel:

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

Audit mutation counts since `2026-07-01 12:00:00+00`:

- provider refresh/PATCH: `0`
- router apply commands: `0`
- mass push: `0`
- active actions: `0`
- queued/running commands: `0`

## Router Health

Final backend router state:

- last_healthcheck_status: `success_verified`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- watchdog_failed_seconds: `0`
- sing_box_status: `running`
- applied_config_version: `4`
- last_apply_status: `success_verified`
- last_seen_at: `2026-07-01 12:56:57.724244+00`

Final router substrate state:

- sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- vpn-agent process: running
- vpn-agent enabled: yes

Router config hashes after stabilization:

- `/etc/config/network`: `b7b27efd79a2f0cb329f59f586839fab86cbaa81327ce0e3302ce77e889f08d7`
- `/etc/config/firewall`: `229b81aacd264f9826cb3ad89754ce1e93b0f685c14502113ef2700e7b352bec`
- `/etc/config/podkop`: `431f537d3c0ff4204caf69147461d9bf3bc822543501203f64274b362f3ba611`

Config safety result:

- `/etc/config/network` changed: no
- `/etc/config/firewall` changed: no
- WAN/PPPoE changed: no
- `/etc/config/podkop` changed during this audit: no
- full router configs printed: no
- raw access URL printed: no

## Queue And vpn-agent

Final queue state:

- queued commands: `0`
- running commands: `0`
- stale non-terminal commands: `0`
- apply commands since audit start: `0`

vpn-agent findings and fixes:

- Queue was clean before and after agent script deployment.
- Hardened `scripts/openwrt/vpn-agent` to use private temp files for command payloads.
- Hardened `scripts/openwrt/vpn-agent-apply` to parse whitelisted command keys instead of sourcing backend command files.
- Added command payload validation for expected field and port.
- Removed literal URL-scheme wildcard patterns from the script so source raw-access scans are clean.
- Installed hardened scripts on the router after backing up previous scripts to `/etc/vpn-agent/backups/agent-scripts-20260701-125535`.
- Restarted vpn-agent only after confirming queue cleanliness.
- No command was picked up unexpectedly after restart.

## Incidents

Final incident state:

- open incidents: `0`
- open critical incidents: `0`
- open warning incidents: `0`
- stale open incidents: `0`

Incident lifecycle findings and fixes:

- Previously resolved incidents remained preserved; no incidents were deleted.
- Audit logs remained preserved; no audit logs were deleted.
- Critical incident resolve/ignore now requires admin authorization and explicit dangerous confirmation.
- Manual resolve/ignore audit entries now include sanitized reason, incident type, and severity metadata.
- Existing success-health auto-resolution behavior remains unchanged for health incidents.

## Watchdog And Evaluator

Audit findings:

- `profile_path_failed` classification is now supported by the Phase 5C.3.1 recovery readiness path.
- Dry-run and active paths remained separated during this audit.
- Cooldown and attempt-limit dry-run bookkeeping was observed only in historical rows; no new active action rows were created during the audit.
- Lock state was clean before and after deployment.
- Source attribution remained auditable in existing incident/action history.

Fixes:

- Normal apply readiness now uses stricter live-substrate gates: recent vpn-agent heartbeat, clean command queue, no critical incident, no stuck automation lock, and running local service state.
- Canary timeout handling now marks both queued and running canary commands as timed out.
- Late or mismatched command results for already-terminal automation actions are now audited and ignored instead of rewriting terminal state.

## Readiness Gates

Dry-run canary readiness check after deploy:

- mode: `dry_run`
- status: `ready`
- destructive_executed: `false`
- preflight_status: `ready`
- preflight_ready: `true`
- preflight_reasons: none
- secret storage readiness: pass
- provider credential decrypt probe: pass without value printing
- access URL decrypt probe: pass without value printing
- encryption self-check: pass
- backup gate: pass
- router readiness gate: pass
- queue readiness gate: pass
- vpn-agent readiness gate: pass
- provider patch cap: `1`
- router apply cap: `1`

No active canary was run.

No provider refresh/PATCH was run.

No router apply was queued.

## Code Fixes Made

Backend:

- Restricted generic `/queue-command` to admin-only non-mutating diagnostics.
- Added neutral `/commands/audit` aliases.
- Added stricter normal router apply readiness gates.
- Added delivery-time command secret scope validation and terminal failure handling.
- Preserved router operational status on heartbeat when no explicit operational status is reported.
- Made late automation command results idempotent for terminal actions.
- Hardened backup status subprocess probes.
- Hardened critical incident resolve/ignore authorization and audit metadata.
- Reordered CLI manual refresh so push preflight happens before provider mutation.

Frontend/public export:

- Removed hard-coded production API fallback from frontend source.
- Replaced hard-coded real admin email in UI hint with `admin@example.com`.
- Updated diagnostics button to neutral `/commands/audit` route.
- Explicitly disabled Vite production sourcemaps.
- Changed public export to generate a clean neutral frontend skeleton instead of copying the private frontend tree.
- Extended public export scan for private deployment identifiers, reconstruction helpers, and source-map references.

Scripts:

- Added restrictive umask and file modes to backup and restore-test scripts.
- Hardened OpenWrt vpn-agent command temp-file handling.
- Hardened OpenWrt vpn-agent apply command parsing and validation.

Tests:

- Added regression coverage for generic queue mutation blocking.
- Added regression coverage for normal apply readiness queue/agent/critical gates.
- Added command delivery scope and terminal failure tests.
- Added late terminal action result idempotency test.
- Added heartbeat liveness/status preservation test.
- Added backup probe timeout test.
- Added critical incident confirmation test.
- Added CLI manual refresh preflight-before-provider test.
- Extended public export test to verify sanitized generated frontend source.

## Validation

Local validation:

- Backend syntax: passed
- CLI syntax: passed
- Shell syntax for touched scripts: passed
- Backend tests: `68 passed, 4 skipped`
- Frontend dependency audit from `npm ci`: `0` vulnerabilities
- Frontend build: passed
- Frontend source maps in `dist`: `0`
- Public export dry-run: passed
- Public export `term_hits`: `0`
- Public export `secret_hits`: `0`
- Public export `private_hits`: `0`
- Public export `reconstruction_hits`: `0`
- Public export `source_map_hits`: `0`
- Source secret scan raw access URL hits: `0`
- Source secret scan bearer secret hits: `0`
- Source secret scan private key block hits: `0`
- Source secret scan secret assignment hits: `0`
- Source secret scan long-token-like hits: `0`
- Dry-run canary output raw access URL hits: `0`
- Dry-run canary output secret hits: `0`
- `git diff --check`: passed

Production validation:

- Backend/frontend rebuilt and recreated successfully.
- Backend became healthy before marker update.
- Deploy marker updated to `dcabef4`.
- Public endpoints stayed healthy/neutral.
- Router health stayed `success_verified`.
- Queue stayed clean.
- Incidents stayed clean.
- Provider refresh/apply/mass counts stayed `0` during audit.

## Commits

- Code fix commit: `dcabef4 Harden audit readiness and public export safety`
- Report commit: pending at time of report creation

## Remaining Blockers

- Phase 5D was not started.
- The active canary path was not re-run after this stabilization pass.
- Broader automation remains unproven and disabled.
- Scheduled refresh remains unproven and disabled.
- Multi-router behavior remains unproven.
- Production policy activation remains blocked until a separate approved next phase completes.

## Recommendation

Phase 5C.4 observation: GO.

Recommended next exact task:

- Run Phase 5C.4 as read-only observation after stabilization, with no provider refresh/PATCH and no router apply, watching health, queue, incidents, watchdog, dry-run decisions, backup freshness, and guardrails over a longer window.

Phase 5D limited production policy: NO-GO for now.

Reason:

- System is healthy and readiness preflight is green, but active automation should not proceed directly after stabilization without a dedicated Phase 5C.4 observation window and explicit separate approval.

Broader automation: NO-GO.

Scheduled refresh: NO-GO.

Mass push: NO-GO.

Stop here unless separately instructed to proceed.
