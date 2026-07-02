# Phase 5C.5.1 Deploy Public Installer Hardening Report

Date: 2026-07-02

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Commit deployed: `fbeb820 Harden public installer and backup configuration`
- Deployment path: `/opt/vpn-control-panel`
- Deployment model: copied deployment, not a git checkout

## Result

Status: PASS.

Phase 5C.5 hardening was deployed to production and verified. Backend/frontend services stayed healthy, backups succeeded before and after deploy, the current router stayed healthy, router agent/watchdog scripts were updated without changing router config/network/WAN/firewall, and token-in-body agent script usage is now absent on the live router scripts.

Phase 5D was not started.

## Pre-Deploy State

Pre-deploy timestamp: `2026-07-02T10:25:38Z`.

- Previous deploy marker: `dcabef4`
- Production git checkout: `no`
- backend: `running healthy`
- frontend: `running`
- postgres: `running healthy`
- redis: `running healthy`
- caddy: `running`
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Pre-deploy router DB state:

- health_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- consecutive failures: `0`
- sing-box status: `running`
- router status: `podkop_running`
- Podkop status: `podkop_running`
- last apply status: `success_verified`

Pre-deploy router read-only healthcheck:

- healthcheck status: `success_verified`
- backend health from router: `ok`
- listener `127.0.0.1:2080`: present
- sing-box running: yes
- vpn-agent enabled/running: yes/yes
- vpn-agent-watchdog enabled/running: yes/yes

Pre-deploy queue/incidents:

- queued commands: `0`
- running commands: `0`
- stale non-terminal commands: `0`
- open incidents: `0`
- warning incidents: `0`
- critical incidents: `0`

Pre-deploy guardrails:

- policy count: `1`
- mode=dry_run: yes
- dry_run_only=true: yes
- kill_switch_enabled=true: yes
- global_automation_enabled=false: yes
- auto_refresh_allowed=false: yes
- auto_push_allowed=false: yes
- active_enabled_at inactive/null: yes
- allowlist total: `0`
- active locks: `0`
- stuck locks: `0`

Pre-deploy safety counters for the recent window:

- provider refresh actions: `0`
- router apply commands: `0`
- new config versions greater than `4`: `0`

## Backup Before Deploy

Backup command:

```bash
/opt/vpn-control-panel/scripts/backup-now.sh
```

Backup result:

- timestamp: `20260702T103017Z`
- snapshot ID: `10b21c0a`
- backup DB row: `e52a7b0c-3ab4-42d4-9aa1-a33ffa1cd3da`
- backup DB status: `success`
- backup DB size_bytes: `40826829`
- backup started_at: `2026-07-02 10:30:18.099512+00`
- backup finished_at: `2026-07-02 10:31:53.492478+00`
- remote confirmed: yes
- restic locks after backup: `0`
- repository source: `BACKUP_RESTIC_REPOSITORY`
- repository kind: `rclone`

No rclone config, restic password, app master key, provider secrets, access URLs, router tokens, or decrypted values were printed.

## Deploy

Deployment actions:

- Copied `fbeb820` source to `/opt/vpn-control-panel` with `.env`, secrets, runtime data, backup directories, node_modules, caches, local archives, and logs excluded.
- Rebuilt/recreated backend and frontend containers.
- Left postgres and redis running.
- Caddy remained running.
- Updated `/opt/vpn-control-panel/.deploy-commit` only after service and public endpoint checks passed.

Deploy result:

- previous marker: `dcabef4`
- new marker: `fbeb820`
- backend: `running healthy`
- frontend: `running`
- postgres: `running healthy`
- redis: `running healthy`
- caddy: `running`
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

## Router Agent Script Deployment

The live current router still had `router_token=${ROUTER_TOKEN}` POST-body lines before script update.

To complete Phase 5C.5 auth hardening on the current production router, only existing agent scripts were updated from `fbeb820`:

- `/usr/bin/vpn-agent`
- `/usr/bin/vpn-agent-apply`
- `/usr/bin/vpn-agent-healthcheck`
- `/usr/bin/vpn-agent-watchdog`
- `/etc/init.d/vpn-agent`
- `/etc/init.d/vpn-agent-watchdog`

Safety boundaries:

- No router config was printed.
- No router token was printed.
- No new router install was performed.
- No OpenWrt installer was run.
- No provider refresh was run.
- No router apply command was queued.
- No Podkop profile/config was changed.
- No WAN/firewall/network setting was changed.

Router script backup:

- created: yes
- backup path: `/etc/vpn-agent/backups/phase5c51-scripts-20260702-103933`

Router agent services after update:

- vpn-agent enabled/running: yes/yes
- vpn-agent-watchdog enabled/running: yes/yes
- live script POST-body `router_token` hits: `0`

## Router And Agent Auth Verification

Post-deploy router DB state after agent script update:

- health_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- consecutive failures: `0`
- sing-box status: `running`
- last_seen age at check: `3` seconds
- router status: `podkop_running`
- Podkop status: `podkop_running`
- last apply status: `success_verified`

Post-deploy router read-only healthcheck:

- healthcheck status: `success_verified`
- backend health from router: `ok`
- listener `127.0.0.1:2080`: present
- sing-box running: yes
- vpn-agent enabled/running: yes/yes
- vpn-agent-watchdog enabled/running: yes/yes

Auth verification:

- Authorization-header command polling/report flow: pass
- Watchdog report flow after script update: pass
- Backend last_seen updated after script update: pass
- Backend auth error log hits in last 10 minutes: `0`
- command result token metadata hits since phase start: `0`
- incident token metadata hits since phase start: `0`
- audit metadata token hits since phase start: `0`
- auth regression observed: no

## Backup And Storage Verification After Deploy

Post-deploy backup command:

```bash
/opt/vpn-control-panel/scripts/backup-now.sh
```

Post-deploy backup result:

- timestamp: `20260702T104238Z`
- snapshot ID: `e1cb478f`
- backup DB row: `b3c90f6e-9a6f-4928-ab62-567961a298f0`
- backup DB status: `success`
- backup DB size_bytes: `40843859`
- backup started_at: `2026-07-02 10:42:39.035491+00`
- backup finished_at: `2026-07-02 10:44:34.695389+00`
- remote confirmed: yes
- restic locks after backup: `0`
- repository source: `BACKUP_RESTIC_REPOSITORY`
- repository kind: `rclone`

Backend backup status via new generalized logic:

- status: `ready`
- backup_remote_configured: `True`
- restic_repository_initialized: `True`
- restic_password_present: `True`
- last_snapshot_id: `e1cb478f`
- restore_test_status: `success`
- repository kind: `rclone`

No secret values were exposed by backup/status checks.

## Install Artifact Builder Validation

Command executed on production server in `/tmp`, without publishing or installing:

```bash
OUTPUT_DIR=/tmp/phase5c51-openwrt-artifacts INSTALL_BASE_URL=https://install.example-control.test CHANNEL=stable /opt/vpn-control-panel/scripts/build-openwrt-install-artifacts.sh
```

Artifact result:

- generated: yes
- openwrt.sh generated: yes
- manifest generated: yes
- checksums generated: yes
- agent files included: yes
- init scripts included: yes
- artifact directory: `/tmp/phase5c51-openwrt-artifacts/openwrt/stable`
- checksums file: `/tmp/phase5c51-openwrt-artifacts/checksums.stable.txt`
- publishable_execute: `false`
- reason: mirrored/pinned Podkop installer file was absent, so execute-mode publishing remains blocked
- artifact size: `35974` bytes

Artifact/deployed-file secret scan:

- raw access URL hits: `0`
- provider key value hits: `0`
- router token value hits: `0`
- APP_MASTER_KEY value hits: `0`
- rclone/restic secret value hits: `0`
- literal bearer secret hits: `0`
- private key block hits: `0`
- long token-like value hits: `0`

## Public Export And Tests

Production public export dry-run:

```text
technology_terms_allowed=true
secret_hits=0
private_hits=0
reconstruction_hits=0
source_map_hits=0
scan_status=passed
publish_status=not_published
```

Production shell syntax checks:

- backup scripts: passed
- restore script: passed
- public export script: passed
- artifact builder script: passed
- OpenWrt installer script: passed
- OpenWrt agent/watchdog/apply/healthcheck/init scripts: passed

Local backend tests after deploy:

```text
71 passed, 4 skipped, 2 warnings
```

Warnings were `httpx` deprecation warnings from TestClient raw text posts in the Phase 5C.5 regression tests.

`git diff --check` for the report change: to be run before report commit.

## Final Production State

Final server state:

- deploy marker: `fbeb820`
- backend: `running healthy`
- frontend: `running`
- postgres: `running healthy`
- redis: `running healthy`
- caddy: `running`
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Final router state:

- health_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- consecutive failures: `0`
- sing-box status: `running`
- listener `127.0.0.1:2080`: present
- backend reachable from router: yes
- vpn-agent enabled/running: yes/yes
- vpn-agent-watchdog enabled/running: yes/yes
- live script POST-body `router_token` hits: `0`

Final queue/incidents:

- queued commands: `0`
- running commands: `0`
- stale non-terminal commands: `0`
- open incidents: `0`
- warning incidents: `0`
- critical incidents: `0`

Final guardrails:

- policy count: `1`
- mode=dry_run: yes
- dry_run_only=true: yes
- kill_switch_enabled=true: yes
- global_automation_enabled=false: yes
- auto_refresh_allowed=false: yes
- auto_push_allowed=false: yes
- active_enabled_at inactive/null: yes
- allowlist total: `0`
- active locks: `0`
- stuck locks: `0`

Final safety counters since `2026-07-02T10:25:38Z`:

- provider refresh actions: `0`
- router apply commands: `0`
- new profile/config versions greater than `4`: `0`
- Phase 5D started: no
- scheduled refresh enabled: no
- mass push run: no
- active canary run: no
- simulated failure canary run: no
- DNS changed: no
- WAN/firewall/network changed: no
- incidents/audit logs deleted: no

## Caveats

- The OpenWrt install-domain artifacts were generated only in `/tmp`; nothing was published to the install domain.
- `publishable_execute=false` remains correct until a mirrored/pinned Podkop installer artifact and checksum are provided.
- Current-router agent scripts were updated, but this was not a new-router install and did not run the OpenWrt installer.
- Full disaster-recovery restore drill was not run in this phase.

## Blockers

Router installer production readiness remains NO-GO until:

- Install-domain artifact hosting is deployed.
- Mirrored/pinned Podkop installer artifact is selected and checksummed.
- Signature policy is implemented or explicitly deferred.
- Clean lab-router dry-run passes.
- Clean lab-router execute run passes.
- Registration endpoint flow is tested on a clean router.
- Reboot persistence is tested after installer execution.
- Observation window passes without queue/incident/auth regressions.

Full disaster recovery remains NO-GO until a full temporary-server restore drill passes.

Phase 5D remains NO-GO.

## Recommendations

- Lab-router installer validation: NO-GO for production; next step is a controlled lab-router dry-run with locally generated artifacts and a mirrored/pinned Podkop installer file.
- Full restore drill: NO-GO until a temporary-server restore is scheduled and executed.
- Phase 5D: NO-GO.
- Next exact task: prepare a mirrored/pinned Podkop installer artifact, regenerate install artifacts with `publishable_execute=true` in a temporary directory, and run a clean lab-router dry-run only. Do not execute install until the dry-run report is reviewed.
