# Phase 3D Resume Report

Date: 2026-06-29

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Product name: `EdgeLink Manager`

Deployment path: `/opt/vpn-control-panel`

Router target used: `root@192.168.1.1:22`

## Status

Phase 3D-resume is blocked and not complete.

The router is reachable at `192.168.1.1`, server backup succeeded, the router agent was safely reinstalled with a rotated token, and backend/UI status was updated. Safe apply, rollback test, real apply test, and reboot test were not run because the router currently has no Podkop/sing-box installation or `/etc/config/podkop` to back up and restore.

No provider PATCH, manual provider rotation, auto-rotation, watchdog automation, WAN/PPPoE change, network/firewall change, old failover cron enablement, raw access URL reveal, or Phase 4 work was performed.

## Git And Runtime Baseline

- Local HEAD: `d2aad8f Add phase 3F completion report`.
- Local branch: `UI-control-panel-ulukman`.
- Server path `/opt/vpn-control-panel` is a deployed copy, not a git checkout.
- Existing server `.deploy-commit` marker is stale at `442ee33`; it was not changed during this resume attempt.
- Compose status before router work: backend healthy, frontend running, postgres healthy, redis healthy, caddy running.
- Public `/health`: `{"status":"ok"}`.
- Public `/version`: `{"name":"edgelink-manager","version":"0.3.0-phase3e"}`.

## Pre-Work Backup

- Command: `/opt/vpn-control-panel/scripts/backup-now.sh`.
- Result: success.
- Backup timestamp: `20260629T090558Z`.
- Latest snapshot ID: `438bb832`.
- Snapshot listing was verified after loading server-only backup environment variables. No backup secrets were printed.

## Router Audit Summary

- SSH target: `root@192.168.1.1:22`.
- SSH connectivity: passed.
- OpenWrt release: `24.10.4`.
- Model: `Xiaomi Mi Router AX3000T`.
- Kernel: `6.6.110`.
- LAN management IP: `192.168.1.1`.
- Default WAN interface: `pppoe-wan`.
- Router direct external IP during resume: `193.34.225.28`.
- Ping to `77.88.8.8`: passed.
- Backend health from router: passed, `{"status":"ok"}`.
- Overlay free space: about `55.5M`.
- Memory available: about `129872K`.
- Matching installed packages for `podkop`, `sing-box`, `luci-app-podkop`, and `jq`: none found.
- `uci show podkop`: entry not found.
- `/etc/config/podkop`: absent.
- `service podkop status`: service not found.
- `service sing-box status`: service not found.
- `pgrep sing-box`: no process found.
- Listener `2080` or `9090`: none found.
- Root crontab: absent; old failover cron remains disabled.
- Initial `/etc/vpn-agent`: absent.
- Initial `/usr/bin/vpn-agent*`: absent.
- Initial `/etc/init.d/vpn-agent`: absent.

Podkop URL summary:

```text
scheme=absent
length=0
connection_type=absent
proxy_config_type=absent
mixed_proxy_enabled=absent
mixed_proxy_port=absent_on_router_config
cache_path=absent
url_field=podkop.main.proxy_string_expected_but_missing
```

No raw access URL was printed or committed.

## Agent Repair

The backend still had the expected single router record:

```text
router_id=eea7432f-634e-4411-99bb-af433d35f8aa
internet_channel_id=87740697-1496-4ca1-a584-b35dda0b618a
assigned_config_version=1
assigned_profile_masked=vless://*** len=271
token_hash_present=true
```

Because the router config was missing and only the backend token hash existed, the raw router token could not be recovered. A new token was generated in backend code, stored only as a hash in the database, and written only to `/etc/vpn-agent/config` on the router. The raw token was not printed.

Agent files installed:

```text
/etc/vpn-agent/config
/usr/bin/vpn-agent
/usr/bin/vpn-agent-apply
/usr/bin/vpn-agent-healthcheck
/etc/init.d/vpn-agent
```

Permissions after repair:

```text
-rw------- /etc/vpn-agent/config
-rwxr-xr-x /usr/bin/vpn-agent
-rwxr-xr-x /usr/bin/vpn-agent-apply
-rwxr-xr-x /usr/bin/vpn-agent-healthcheck
-rwxr-xr-x /etc/init.d/vpn-agent
```

Config summary after repair:

```text
API_BASE=https://api.ulukman.top
ROUTER_ID=eea7432f-634e-4411-99bb-af433d35f8aa
ROUTER_TOKEN=***
PODKOP_URL_FIELD=podkop.main.proxy_string
MIXED_PROXY_PORT=2080
POLL_INTERVAL=20
```

Agent daemon state:

```text
enabled=false
status=inactive
```

The agent was not enabled or left running because Podkop is missing and apply is blocked.

Router-side backup paths created during agent repair:

```text
/etc/vpn-agent/backups/pre-resume-agent-20260629-092109
/etc/vpn-agent/backups/pre-resume-agent-install-20260629-092151
```

OpenWrt lacked `/usr/libexec/sftp-server`, so `scp` failed. File transfer was completed using plain SSH stdin writes. This did not expose secrets.

## Backend And Channel Status Update

Backend was updated to reflect the current router target and WAN state:

```text
management_ip=192.168.1.1
current_wan_interface=pppoe-wan
current_external_ip=193.34.225.28
status=podkop_missing
podkop_status=podkop_missing
sing_box_status=stopped
direct_ip=193.34.225.28
proxy_ip=
last_healthcheck_status=podkop_missing
mixed_proxy_port=2080
```

The bound channel was updated to the same current external IP:

```text
internet_channel_id=87740697-1496-4ca1-a584-b35dda0b618a
channel_current_external_ip=193.34.225.28
ip_history_source=phase3d_resume_router_audit
```

## Healthcheck Diagnosis

Previous Phase 3D blocker was `vpn_proxy_failed` with sing-box running and a `127.0.0.1:2080` listener.

Current diagnosis is different:

```text
STATUS=podkop_missing
HEALTH_STATUS=podkop_missing
DIRECT_IP=193.34.225.28
PROXY_IP=
SING_BOX_STATUS=stopped
MIXED_PROXY_PORT=2080
BACKEND_OK=1
PING_OK=1
```

Proxy tests could not produce a proxy result because there is no sing-box listener and `curl` is not installed on the router. This is not the previous TLS EOF failure; the local proxy stack is absent.

A non-mutating router healthcheck command was queued and processed through the repaired agent:

```text
command_id=4a9a83d2-2027-4a72-a87d-f26a0ca9231c
command_type=run_healthcheck
status=failed
result_status=podkop_missing
```

## Apply Readiness

Apply readiness after agent repair:

```text
enabled=false
reasons=router_status_not_podkop_running,podkop_status_not_running,last_healthcheck_not_proxy_verified
backup_status=ready
last_snapshot_id=438bb832
podkop_field=podkop.main.proxy_string
mixed_proxy_port=2080
assigned_profile_masked=vless://*** len=271
config_version=1
```

The controlled apply exception was not used.

Reason:

```text
Podkop is missing, /etc/config/podkop is absent, sing-box is absent, and there is no router-side Podkop config to back up or roll back.
```

## Rollback, Real Apply, And Reboot Tests

Rollback test: not run.

Reason:

```text
No existing /etc/config/podkop backup source exists on the router, and health cannot return to a previous good Podkop state because Podkop is absent.
```

Real apply test: not run.

Reason:

```text
Safe apply preconditions failed and rollback test did not pass.
```

Reboot test: not run.

Reason:

```text
Reboot test is allowed only after rollback and real apply pass.
```

## Files Changed On Router

```text
/etc/vpn-agent/config
/usr/bin/vpn-agent
/usr/bin/vpn-agent-apply
/usr/bin/vpn-agent-healthcheck
/etc/init.d/vpn-agent
/etc/vpn-agent/backups/pre-resume-agent-20260629-092109
/etc/vpn-agent/backups/pre-resume-agent-install-20260629-092151
```

No `/etc/config/network` or `/etc/config/firewall` changes were made.

No Podkop package installation was attempted.

No old scripts or secrets were deleted.

No old failover cron was enabled.

## UI Verification

Backend data used by the EdgeLink Manager UI now reflects:

```text
Router status=podkop_missing
Router last healthcheck=podkop_missing
Router direct IP=193.34.225.28
Router proxy IP=
Router mixed port=2080
Router last apply status=
Router last backup path=
Router applied config version=
Channel current external IP=193.34.225.28
Channel assigned profile=vless://*** len=271
```

No normal/public UI terminology changes were made.

## Acceptance Criteria Status

- Server backup succeeds before router mutation: passed, snapshot `438bb832`.
- Router audit works at `192.168.1.1`: passed.
- Router agent config is valid: passed after safe token rotation and reinstall.
- Healthcheck repaired or controlled apply exception documented: blocked; current status is `podkop_missing`, not repairable without Podkop/sing-box installation or restore.
- `apply_connection_url` creates backup: not run.
- Rollback test passes: not run.
- Real apply test passes: not run.
- Reboot test passes: not run.
- UI shows current router/channel status: passed for current blocked state.
- No raw access URLs printed or committed: passed.
- Old failover cron remains disabled: passed, root crontab absent.
- No provider PATCH performed: passed.
- `PHASE3D_RESUME_REPORT.md` created: passed.
- Code pushed to GitHub: passed with this report commit.

## Blockers

1. Podkop is not installed or configured on the current router filesystem.
2. sing-box is not installed or running.
3. `/etc/config/podkop` is absent, so safe apply cannot create a meaningful Podkop backup and rollback cannot restore a previous config.
4. The previous `vpn_proxy_failed` condition cannot be repaired directly because the proxy stack that produced it is no longer present.
5. Installing Podkop/sing-box may modify router packages, services, and possibly network/firewall behavior; that is outside the explicitly allowed actions for this resume attempt.

## Recommendation

Do not proceed to Phase 4.

First run an explicitly approved maintenance step to restore or install the Podkop/sing-box environment on the router, including `/etc/config/podkop`, mixed proxy enablement on port `2080`, and `podkop.settings.cache_path=/tmp/sing-box-cache.db`. After that, resume Phase 3D from health repair and safe apply readiness.

Once Podkop exists again, rerun in order:

```text
1. non-mutating healthcheck
2. safe Podkop backup
3. controlled apply exception only if health is still blocked by current URL
4. forced rollback test
5. real apply test
6. reboot test
```
