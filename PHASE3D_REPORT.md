# Phase 3D Report - Safe Apply Flow

Date: 2026-06-23

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Server deployment path: `/opt/vpn-control-panel`

Router: `root@192.168.2.1:22`

## Status

Phase 3D is blocked and not complete.

The safe command framework, router agent, backup timer, UI controls, and GET-only StealthSurf sync were implemented and deployed. Rollback test, real apply test, and reboot test were not run because the router's current mixed proxy healthcheck fails with `vpn_proxy_failed`.

No Phase 4/5 work was started.

## Safety

- No `.env`, `.env.*`, API keys, raw VPN URLs, router tokens, rclone config, Google OAuth tokens, restic password, Timeweb token, SSH keys, app master key, DB dumps, or backup archives were committed.
- No raw VPN URL is included in this report.
- StealthSurf PATCH was not performed by OpenCode.
- Old `/root/podkop-stealthsurf-failover` cron line remains disabled.
- No `/etc/config/network` or `/etc/config/firewall` changes were made.
- No Phase 3D `apply_connection_url` command was executed.

## Commits

Latest pushed commit:

```text
442ee33 Increase backup status restic timeout
```

Phase 3D commits pushed:

```text
cbf4744 Add phase 3D safe router apply flow
b027ce0 Fix phase 3D status updates
fd56b14 Require verified proxy health before router apply
442ee33 Increase backup status restic timeout
```

Deployment marker:

```text
/opt/vpn-control-panel/.deploy-commit = 442ee33
```

## Pre-Phase Backup

Manual backup was run before new deploy/router mutation:

```text
/opt/vpn-control-panel/scripts/backup-now.sh
```

Result:

```text
Backup finished: 20260623T065149Z
latest_snapshot_id=25512334
snapshot_count=3
```

Backup API after timeout fix:

```text
status=ready
restic_repository_initialized=True
restic_error=None
last_snapshot_id=25512334
```

## Backup Timer

The daily backup timer unit files existed in the repo but were not installed into systemd. They were installed to `/etc/systemd/system`, then enabled and started.

Result:

```text
vpn-control-backup.timer enabled
status=active
next_run=Wed 2026-06-24 03:32:52 UTC
```

UI/runtime status file:

```text
/opt/vpn-control-panel/runtime/backup-timer-status.json
timer_enabled=true
timer_status=active
timer_next_run=Wed 2026-06-24 03:32:52 UTC
```

Backend backup status now exposes:

- `daily_timer_enabled`
- `daily_timer_next_run`
- `daily_timer_last_run`
- `daily_timer_status`
- `last_snapshot_id`
- `last_backup`

## StealthSurf Safe Sync

Safe sync was run through the backend using GET-only calls:

- `GET /locations`
- `GET /configs`

No PATCH was made.

Result:

```json
{"status":"ok","locations_count":29,"configs_count":11,"changed_configs":1,"mode":"safe_get_only"}
```

The sync records external URL changes by incrementing `vpn_configs.config_version` and setting `synced_external_change=true`. Raw URLs are encrypted only and not printed.

Audit action added/used:

```text
stealthsurf_safe_sync_before_apply
```

## Backend/API Implemented

Added migration:

```text
apps/backend/migrations/007_phase3d_router_agent.sql
```

Added or updated backend behavior:

- `GET /api/router/next-command`
- `POST /api/router/command-result`
- `POST /api/router/heartbeat` retained and `podkop_status` persists from earlier fix
- `GET /api/routers/{router_id}/apply-readiness`
- `POST /api/routers/{router_id}/commands/run-healthcheck`
- `POST /api/routers/{router_id}/commands/podkop-audit`
- `POST /api/routers/{router_id}/commands/restart-podkop`
- `POST /api/routers/{router_id}/commands/rollback-test`
- `POST /api/routers/{router_id}/commands/apply-current-config`

Safe command allowlist:

```text
apply_connection_url
apply_connection_url_test_force_failure
run_healthcheck
podkop_audit
restart_podkop
```

No arbitrary shell command endpoint was added.

Raw VPN URL handling:

- Commands store `url_secret_id`, `config_version`, masked URL, and field metadata.
- Raw URL is decrypted only in authenticated `GET /api/router/next-command` for `apply_connection_url`, then delivered as `URL_B64` to the router.
- `URL_B64` is not shown in UI or reports.
- `POST /api/vpn-configs/{config_id}/reveal` now returns `403 raw_url_reveal_disabled_phase3d` instead of returning a raw URL.

Apply readiness now requires:

- `status=podkop_running`
- `podkop_status=podkop_running`
- `podkop_url_field=podkop.main.proxy_string`
- `mixed_proxy_port=2080`
- assigned internet channel
- assigned VPN config with encrypted URL
- backup status ready
- latest healthcheck in `success_verified` or `service_running_proxy_verified`

Current readiness result:

```text
enabled=false
reasons=last_healthcheck_not_proxy_verified
backup_status=ready
```

## UI Implemented

Backups page now shows:

- daily timer enabled
- next run
- last run
- timer status
- last snapshot id
- last backup status

Routers page now shows:

- router status
- Podkop status
- sing-box status
- mixed proxy port
- direct IP
- proxy IP
- last healthcheck
- last apply status
- last backup path
- applied config version
- assigned internet channel
- assigned VPN config masked

Router actions added:

- Run healthcheck
- Run Podkop audit
- Run rollback test
- Push current VPN config

Apply/rollback buttons are disabled while `last_healthcheck_not_proxy_verified` is present.

Internet Channels page now shows router apply status by channel:

- assigned VPN config
- assigned config version
- router applied version
- router last health status
- router last apply status

VPN config UI no longer reveals raw URLs.

## Router Agent Installed

Pre-agent backup:

```text
/etc/vpn-agent/backups/pre-agent-install-20260623-072744
```

Installed files:

```text
/etc/vpn-agent/config
/usr/bin/vpn-agent
/usr/bin/vpn-agent-apply
/usr/bin/vpn-agent-healthcheck
/etc/init.d/vpn-agent
```

Permissions proof:

```text
-rwxr-xr-x /etc/init.d/vpn-agent
-rw------- /etc/vpn-agent/config
-rwxr-xr-x /usr/bin/vpn-agent
-rwxr-xr-x /usr/bin/vpn-agent-apply
-rwxr-xr-x /usr/bin/vpn-agent-healthcheck
```

Config summary, with token masked:

```text
API_BASE=https://api.ulukman.top
ROUTER_ID=eea7432f-634e-4411-99bb-af433d35f8aa
ROUTER_TOKEN=***
PODKOP_URL_FIELD=podkop.main.proxy_string
MIXED_PROXY_PORT=2080
POLL_INTERVAL=20
```

Router token was rotated in the backend DB and written only to `/etc/vpn-agent/config`. It was not printed.

Agent init state:

```text
vpn_agent_enabled_rc=0
vpn_agent_status=inactive
```

The service is enabled but was not left running because apply is currently blocked by failed proxy health. Command polling was verified with one-shot `/usr/bin/vpn-agent`.

## Router Healthcheck

Healthcheck command:

```text
/usr/bin/vpn-agent-healthcheck
```

Current result:

```text
STATUS=vpn_proxy_failed
HEALTH_STATUS=vpn_proxy_failed
DIRECT_IP=92.62.70.24
PROXY_IP=
SING_BOX_STATUS=running
MIXED_PROXY_PORT=2080
BACKEND_OK=1
PING_OK=1
```

Runtime details:

```text
service sing-box=running
listener 127.0.0.1:2080=active
listener 127.0.0.1:9090=active
cache_path=/tmp/sing-box-cache.db
```

Proxy probe failure:

```text
curl via socks5h://127.0.0.1:2080 https://api.ipify.org -> SSL EOF
curl via http://127.0.0.1:2080 https://api.ipify.org -> SSL EOF
```

Podkop config mapping remains unambiguous:

```text
scheme=vless
length=272
connection_type=proxy
proxy_config_type=url
cache_path=/tmp/sing-box-cache.db
mixed_proxy_enabled=1
mixed_proxy_port=2080
url_field=podkop.main.proxy_string
```

No raw URL was printed.

## Command Polling Test

Queued non-mutating healthcheck command:

```text
command_id=33847c07-57a0-4288-9386-530400aba986
command_type=run_healthcheck
```

Router agent one-shot result:

```text
status=vpn_proxy_failed
```

Backend recorded:

```text
command_type=run_healthcheck
status=failed
result_status=vpn_proxy_failed
last_healthcheck_status=vpn_proxy_failed
sing_box_status=running
direct_ip=92.62.70.24
proxy_ip=
```

This proves command polling/auth/result reporting works, but the router health state blocks safe apply.

## Not Run

Rollback test was not run.

Reason:

```text
last_healthcheck_not_proxy_verified
```

Real apply was not run.

Reason:

```text
rollback test did not pass and current proxy health is vpn_proxy_failed
```

Reboot test was not run.

Reason:

```text
safe apply and rollback are not proven
```

## Blockers

1. Current router-side VPN URL is still exposed and appears broken or unusable: mixed proxy listener is active, but proxy requests fail with TLS EOF.
2. Safe apply readiness is disabled by `last_healthcheck_not_proxy_verified`.
3. Rollback test cannot meet acceptance because post-rollback health would return to the current failing proxy state.
4. Real apply cannot run until rollback test passes.
5. Reboot test cannot run until safe apply and rollback are proven.

## Acceptance Criteria Status

- New server backup snapshot exists: passed, `25512334`.
- Daily backup timer enabled or documented: passed, enabled and active.
- Safe StealthSurf GET sync completed: passed.
- Router command polling works: passed for `run_healthcheck`.
- Router agent scripts installed: passed.
- Healthcheck works through mixed proxy: failed, `vpn_proxy_failed`.
- Safe apply script creates backup: not tested.
- Rollback test passes: not run.
- Real apply test passes: not run.
- UI shows apply/health/backup status: implemented and deployed.
- No raw VPN URL appears in reports/logs/UI: maintained in OpenCode outputs and reports.
- Old failover cron remains disabled: passed, `failover_cron_lines=0`.
- Reboot test passes: not run.
- Code pushed to GitHub: passed.

## Recommendation For Next Step

Do not proceed to Phase 4.

First restore or replace the current router-side VPN URL through a controlled maintenance step. The safe path is:

1. Confirm whether to allow one controlled `apply_connection_url` using the already assigned and freshly synced DB config despite the current proxy health failing.
2. If approved, run it with the newly implemented backup/apply/rollback path, understanding that rollback returns to the current broken URL.
3. Only after a health-successful URL is installed, run the forced rollback test.
4. Then run real apply and reboot test.

Without that explicit exception, Phase 3D should remain stopped here.
