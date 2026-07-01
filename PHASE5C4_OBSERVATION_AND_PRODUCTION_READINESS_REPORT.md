# Phase 5C.4 Observation And Production Readiness Report

## Status

Status: PASS

Date: 2026-07-01

Phase 5C.4 ran a read-only observation window, performed a fresh backup, measured current storage usage, and added production readiness packaging for backup storage, router provisioning, disaster recovery, migration, public release, and installer skeletons.

Phase 5D was not started.

No provider refresh/PATCH, router apply, mass push, scheduled refresh, active canary, simulated failure canary, new profile/config version, or broader automation ran during this phase.

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Starting commit: `52b4611 Add autonomous audit stabilization report`
- Production deploy marker: `dcabef4`
- Deployment path: `/opt/vpn-control-panel`

## Observation Window

- Observation start: `2026-07-01 13:49:24.102895+00`
- Observation end: `2026-07-01 13:54:36.929056+00`
- Duration: about `5m 12s`
- Poll ticks: `6`

Observation result:

- health stayed `success_verified`: yes
- applied_config_version stayed `4`: yes
- watchdog stayed `healthy`: yes
- consecutive failures stayed `0`: yes
- failed seconds stayed `0`: yes
- queue stayed clean: yes
- incidents stayed `0`: yes
- active locks stayed `0`: yes
- stuck locks stayed `0`: yes
- provider refresh count during observation: `0`
- router apply count during observation: `0`

Final server state after documentation and backup work:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

## Fresh Backup

Fresh backup command:

```bash
/opt/vpn-control-panel/scripts/backup-now.sh
```

Backup result:

- Snapshot ID: `7cf584e2`
- Backup timestamp: `20260701T135503Z`
- Backup DB row id: `61fddb8a-f8fb-407d-aa92-fe2a7993dea9`
- Backup DB status: `success`
- Backup DB size_bytes: `39213515`
- Backup DB checksum present: yes
- Backup started_at: `2026-07-01 13:55:03.841012+00`
- Backup finished_at: `2026-07-01 13:59:34.539766+00`
- Remote confirmed: yes
- Restic locks after backup: `0`

No backup secrets, rclone config, restic password, app master key value, or decrypted values were printed.

## Size Measurements

Project directory:

- `/opt/vpn-control-panel`: `2.6M`
- largest child paths:
- `/opt/vpn-control-panel/deploy-backups`: `1.2M`
- `/opt/vpn-control-panel/apps`: `876K`
- `/opt/vpn-control-panel/scripts`: `112K`
- `/opt/vpn-control-panel/docs`: `28K`
- `/opt/vpn-control-panel/deploy`: `28K`

Database:

- PostgreSQL database size: `53 MB`
- PostgreSQL database size bytes: `55106583`
- largest tables:
- `public.audit_logs`: `18 MB`
- `public.automation_decisions`: `14 MB`
- `public.commands`: `12 MB`
- `public.incidents`: `168 kB`
- `public.automation_actions`: `152 kB`

Docker disk usage:

- Images: `2.96GB`, reclaimable `2.739GB`
- Containers: `147.5kB`
- Local volumes: `112.5MB`
- Build cache: `2.451GB`, reclaimable `1.249GB`
- PostgreSQL volume: `112.5MB`
- Caddy data volume: `34.38kB`
- Caddy config volume: `2.346kB`
- Redis volume: `176B`

Backup repository:

- Restic snapshots count: `28`
- Latest snapshot restore-size: `37.397 MiB`
- Latest snapshot file count: `35`
- Latest snapshot raw-data uncompressed size: `37.411 MiB`
- Latest snapshot raw-data total size: `1.470 MiB`
- Latest snapshot raw-data blob count: `44`
- Compression ratio: `25.44x`
- Compression space saving: `96.07%`
- Rclone repository size bytes: `12041273`
- Rclone repository size: about `11.48 MiB`

Retention estimate for daily `7`, weekly `4`, monthly `12`:

- Approximate retained snapshots before overlap: `23`
- Conservative worst case: `37.397 MiB * 23 = about 860 MiB`
- Recommended conservative allocation for current workload with growth reserve: at least `2 GiB`
- Observed deduplicated repository: about `11.48 MiB` for `28` snapshots
- Observed average physical size per snapshot: about `0.41 MiB`
- Realistic deduplicated estimate at current churn: below `25 MiB`
- Practical planning envelope until real traffic grows: `50-250 MiB`

Restic deduplication means realistic size is much lower than logical snapshot size. Recalculate after real customer activity and larger audit logs.

## Router Health

Final backend router state:

- health_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- watchdog_failed_seconds: `0`
- sing_box_status: `running`
- last_seen_at: `2026-07-01 14:14:05.413271+00`
- queued commands: `0`
- running commands: `0`
- stale commands: `0`

Final router substrate:

- sing-box process: running
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- vpn-agent process: running
- vpn-agent enabled: yes

No WAN/firewall/network changes were made.

## Guardrails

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

## Incidents

Final incident state:

- open incidents: `0`
- critical incidents: `0`
- warning incidents: `0`

No incidents were deleted.

No audit logs were deleted.

## Docs And Scripts Created

Created docs:

- `BACKUP_STORAGE_AND_RETENTION_PLAN.md`
- `ROUTER_PROVISIONING_PLAN.md`
- `DISASTER_RECOVERY_AND_MIGRATION_PLAN.md`
- `PUBLIC_RELEASE_AND_INSTALLATION_PLAN.md`
- `PHASE5C4_OBSERVATION_AND_PRODUCTION_READINESS_REPORT.md`

Created scripts:

- `scripts/openwrt-install.sh`
- `scripts/openwrt-healthcheck.sh`
- `scripts/openwrt-uninstall.sh`
- `scripts/backup-retention.sh`

Script status:

- OpenWrt installer is an initial preview/skeleton, dry-run by default.
- OpenWrt healthcheck is read-only.
- OpenWrt uninstall is dry-run by default and leaves Podkop intact unless explicitly requested.
- Backup retention wrapper is dry-run by default.

## GitHub And Public Release Readiness

GitHub role:

- Source code.
- Documentation.
- Release history.
- Tags and changelog.
- Public/sanitized review.
- Optional release artifact mirror.

Our domain/server role:

- Stable OpenWrt installer URL, for example `https://install.<our-domain>/openwrt.sh`.
- Panel/API runtime.
- Router registration endpoint.
- Install metadata.
- Optional fallback/mirror logic.

Reason:

- GitHub raw may be blocked or unavailable. User-facing install scripts should be served from our own domain/server.

Public release readiness: PARTIAL.

Ready:

- Sanitized public export process exists.
- Public export scan covers restricted terms, secrets, private identifiers, reconstruction helpers, and source-map references.
- Public release and install hosting plan exists.

Remaining work:

- Implement install-domain artifact hosting.
- Add checksums/signatures.
- Create final public README and changelog.
- Test public release artifact from a clean checkout.

## Router Provisioning Readiness

Important correction implemented in docs/scripts:

- Do not install sing-box separately when Podkop official installer already installs it.
- Installer flow must run/support official Podkop installer, verify Podkop, then verify sing-box installed by Podkop.

Router installer production readiness: NO-GO.

Reason:

- Initial preview scripts and plan exist, but hosted install metadata, checksums/signatures, clean-router lab test, registration flow, and reboot persistence testing are still required.

## Backup Storage Switching Readiness

Backup storage switching readiness: PARTIAL.

Ready:

- Current restic/rclone/Google Drive model documented.
- Current sizes measured.
- Supported providers documented.
- Safe switching, test backup, test restore, and rollback process documented.
- Dry-run retention wrapper added.

Remaining work:

- Implement UI/API workflow for managing backup destinations.
- Encrypt and store rclone config safely if managed by the app.
- Run test backup/restore against a second storage provider.
- Add alerts for stale backup, failed backup, lock age, and repository growth.

## Disaster Recovery And Migration Readiness

Disaster recovery/migration readiness: PARTIAL.

Ready:

- Required backup materials documented.
- New server restore flow documented.
- DNS/IP migration flow documented.
- Restore drill and migration checklist documented.
- Fresh backup succeeded and is visible remotely.

Remaining work:

- Execute full restore drill on a temporary server.
- Verify decrypt probe in restored environment.
- Verify router reconnect to restored environment if safe.
- Implement install-domain release pipeline before router production rollout.

## Validation

Validation completed:

- `bash -n scripts/backup-retention.sh`: passed
- `sh -n scripts/openwrt-install.sh scripts/openwrt-healthcheck.sh scripts/openwrt-uninstall.sh`: passed
- `scripts/public-export.sh --dry-run`: passed
- Public export `term_hits`: `0`
- Public export `secret_hits`: `0`
- Public export `private_hits`: `0`
- Public export `reconstruction_hits`: `0`
- Public export `source_map_hits`: `0`
- Changed-file/report raw access URL hits: `0`
- Changed-file/report provider key value hits: `0`
- Changed-file/report router token value hits: `0`
- Changed-file/report app master key value hits: `0`
- Changed-file/report rclone/restic secret value hits: `0`
- Changed-file/report bearer secret hits: `0`
- Changed-file/report private key block hits: `0`
- Changed-file/report long-token-like hits: `0`
- `git diff --check`: passed

Backend code was not touched in Phase 5C.4, so backend tests are not required for this docs/scripts-only phase.

Frontend code was not touched in Phase 5C.4, so frontend build is not required for this docs/scripts-only phase.

## Caveats

- Observation window was short, about `5m 12s`.
- No active canary was run.
- No provider refresh/PATCH was run.
- No router apply was queued.
- No clean-router provisioning test was run.
- No full restore drill was run.
- Installer scripts are preview/skeleton scripts, not production-ready install artifacts.

## Blockers

- Phase 5D remains blocked pending separate approval.
- Broader automation remains blocked.
- Scheduled refresh remains blocked.
- Router installer production rollout remains blocked until hosted installer and lab validation are complete.
- Disaster recovery remains partial until a full restore drill is executed.

## Recommendation

Phase 5D limited production policy: NO-GO.

Reason:

- System is healthy and stable, but Phase 5D should wait for separate approval after Phase 5C.4 reporting and any desired longer observation.

Broader automation: NO-GO.

Scheduled refresh: NO-GO.

Router installer production readiness: NO-GO.

Exact next task:

- Review Phase 5C.4 outputs, then choose one separately approved path: longer read-only observation, hosted installer pipeline/lab-router validation, full restore drill, or a tightly scoped Phase 5D plan.

Stop here. Do not start Phase 5D without separate approval.
