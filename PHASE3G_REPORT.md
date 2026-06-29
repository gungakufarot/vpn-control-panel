# Phase 3G Report

Date: 2026-06-29

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Product name: `EdgeLink Manager`

Deployment path: `/opt/vpn-control-panel`

Router target used: `root@192.168.1.1:22`

## Status

Phase 3G is complete.

Podkop/sing-box were reinstalled using the official Podkop installer, the assigned encrypted access profile was provisioned through the authenticated router command flow, health was verified through the mixed proxy, rollback test passed, real apply passed, and reboot test passed.

No provider PATCH, manual provider rotation, auto-rotation, watchdog automation, WAN/PPPoE change, `/etc/config/network` change, `/etc/config/firewall` change, old failover cron enablement, raw access URL reveal, or Phase 4 work was performed.

## Commits

- Phase 3G runtime code: `112b925 Add phase 3G initial provisioning flow`.
- Server deployment marker: `/opt/vpn-control-panel/.deploy-commit = 112b925`.

## Server Preflight

- Local starting HEAD: `a0fdf6e Add phase 3D resume report`.
- Server path `/opt/vpn-control-panel` is a deployed copy, not a git checkout.
- Compose status before work: backend healthy, frontend running, postgres healthy, redis healthy, caddy running.
- Public `/health`: `{"status":"ok"}`.
- Public `/version`: `{"name":"edgelink-manager","version":"0.3.0-phase3e"}`.

## Pre-Work Backup

- Command: `/opt/vpn-control-panel/scripts/backup-now.sh`.
- Result: success.
- Backup timestamp: `20260629T094137Z`.
- Latest snapshot ID: `276e6180`.
- Snapshot listing was verified after loading server-only backup environment variables. No backup secrets were printed.

## Router Preflight

- OpenWrt release: `24.10.4`.
- Model: `Xiaomi Mi Router AX3000T`.
- Kernel: `6.6.110`.
- LAN management IP: `192.168.1.1`.
- WAN interface: `pppoe-wan`.
- External IP before install: `193.34.225.28`.
- Overlay free before install: about `55.5 MB`.
- Memory available before install: about `117940 KB`.
- `opkg update`: passed.
- DNS check for `api.ulukman.top`: passed.
- Backend health from router: `{"status":"ok"}`.
- GitHub installer download check: passed.
- Pre-install relevant packages: Podkop/sing-box/jq/curl were absent.
- Pre-install `uci show podkop`: entry not found.
- Pre-install `service podkop status`: service not found.
- Pre-install `service sing-box status`: service not found.
- Conflict package check for `getdomains`, `https-dns-proxy`, `iptables-mod-extra`, `dnscrypt`, and `stubby`: empty.
- Root crontab before install: absent.

## Router Backup

Pre-install router backup path:

```text
/etc/vpn-agent/backups/pre-podkop-reinstall-20260629-094448
```

Backed up current router config files where present:

```text
/etc/config/network
/etc/config/firewall
/etc/config/dhcp
/etc/config/system
/etc/config/dropbear
/etc/config/podkop if present
uci-network.txt
uci-firewall.txt
uci-dhcp.txt
uci-podkop.before.txt
opkg-list-installed.before.txt
crontab.before.txt
```

No raw config contents were printed.

## Podkop Install

Installer source:

```text
https://raw.githubusercontent.com/itdoginfo/podkop/refs/heads/main/install.sh
```

Installer result: success.

The optional Russian interface language prompt was answered `n`. No conflicting package removal prompt was encountered.

Installed package versions:

```text
podkop - v0.7.20-r1
luci-app-podkop - v0.7.20-r1
sing-box - 1.12.22-r1
jq - 1.8.1-r1
curl - 8.19.0-r2
libcurl4 - 8.19.0-r2
```

Storage after install and final verification:

```text
overlay_available_after_install=about 31.9 MB
overlay_available_final=about 33.1 MB
memory_available_final=about 107776 KB
```

The official installer created a default `/etc/config/podkop` and installed dependencies. It also created the normal Podkop list update cron:

```text
13 9 * * * /usr/bin/podkop list_update
```

The old failover cron remained absent.

## Code Changes

Backend:

- Added `initial_provision_podkop_profile` to the router command allowlist.
- Extended `/api/router/next-command` to deliver `INITIAL_PROVISION=1` and `URL_B64` only to authenticated routers for this command.
- Included initial provisioning commands in router status/apply metadata updates.
- Added initial provisioning event names for audit history.

Router agent:

- Added `initial_provision_podkop_profile` handling.
- Added Podkop baseline enforcement before applying profile data:

```text
podkop.main.connection_type=proxy
podkop.main.proxy_config_type=url
podkop.main.mixed_proxy_enabled=1
podkop.main.mixed_proxy_port=2080
podkop.settings.service_listen_address=127.0.0.1
podkop.settings.cache_path=/tmp/sing-box-cache.db
```

- Initial provisioning creates `/etc/vpn-agent/backups/initial-provision-*` backups.
- Initial provisioning does not rollback on health failure because no previous known-good Podkop config exists.
- Normal apply and rollback behavior remains rollback-safe.

## Safe Sync And Assigned Profile

Safe provider GET sync before provisioning:

```text
status=ok
locations_count=29
configs_count=11
changed_configs=0
mode=safe_get_only
```

Assigned router/channel/profile metadata:

```text
router_id=eea7432f-634e-4411-99bb-af433d35f8aa
internet_channel_id=87740697-1496-4ca1-a584-b35dda0b618a
internet_channel_code=phase2-wan-083513
assigned_vpn_config_id=7bbfe260-6cd4-4e56-b31d-0da19c8661f9
assigned_config_version=1
assigned_masked_url=vless://*** len=271
encrypted_url_present=true
```

No provider PATCH was performed.

No raw profile URL was printed, committed, shown in UI, or written to reports.

## Initial Provisioning

First initial provisioning command:

```text
command_id=edc5a9ed-33c0-4000-b891-4089579678e7
backup_path=/etc/vpn-agent/backups/initial-provision-20260629-095352
result=failed
health_status=vpn_proxy_failed
```

Diagnosis:

```text
sing-box_running=true
listener=192.168.1.1:2080
expected_listener=127.0.0.1:2080
```

Podkop 0.7 defaulted the mixed proxy listener to the LAN IP. The agent baseline was updated to set `podkop.settings.service_listen_address=127.0.0.1`, which is a Podkop-only UCI change and does not touch `/etc/config/network` or `/etc/config/firewall`.

Successful initial provisioning command after listener correction:

```text
command_id=6539e68f-f417-4546-845c-e93a2130be2d
backup_path=/etc/vpn-agent/backups/initial-provision-20260629-100016
result=success
health_status=success_verified
config_version=1
```

Initial health result:

```text
direct_ip=193.34.225.28
proxy_ip=77.90.60.67
direct_proxy_distinct=true
sing_box_status=running
listener=127.0.0.1:2080
backend_health=ok
mixed_proxy_port=2080
cache_path=/tmp/sing-box-cache.db
```

## Rollback Test

Rollback test command:

```text
command_id=f9770ec9-d94e-43f1-aa35-ce770ce8978d
command_type=apply_connection_url_test_force_failure
backup_path=/etc/vpn-agent/backups/apply-20260629-100155
result_status=failed_rolled_back
post_rollback_health=success_verified
```

Acceptance checks:

```text
backup_path_exists=true
podkop_config_restored=true
post_rollback_direct_ip=193.34.225.28
post_rollback_proxy_ip=77.90.60.67
post_rollback_sing_box_status=running
post_rollback_listener=127.0.0.1:2080
post_rollback_mixed_proxy_port=2080
post_rollback_cache_path=/tmp/sing-box-cache.db
```

The backend command row status is `failed` with `result_status=failed_rolled_back`, which is the existing status model for a forced-failure rollback success.

## Real Apply Test

Safe provider GET sync before real apply:

```text
status=ok
changed_configs=0
mode=safe_get_only
```

Real apply command:

```text
command_id=d926b558-4c98-4ef5-a06a-a9553d1a43bc
command_type=apply_connection_url
backup_path=/etc/vpn-agent/backups/apply-20260629-100443
result_status=success_verified
config_version=1
```

Real apply health result:

```text
direct_ip=193.34.225.28
proxy_ip=77.90.60.67
direct_proxy_distinct=true
sing_box_status=running
listener=127.0.0.1:2080
backend_health=ok
```

Backend after real apply:

```text
router_status=podkop_running
podkop_status=podkop_running
sing_box_status=running
last_healthcheck_status=success_verified
last_apply_status=success_verified
last_backup_path=/etc/vpn-agent/backups/apply-20260629-100443
applied_config_version=1
```

## Reboot Test

Pre-reboot checks:

```text
cache_path=/tmp/sing-box-cache.db
service_listen_address=127.0.0.1
mixed_proxy_enabled=1
mixed_proxy_port=2080
old_failover_cron=absent
podkop_list_update_cron=present
```

Router reboot result:

```text
ssh_returned_after_seconds=85
```

Post-reboot health result:

```text
health_status=success_verified
direct_ip=94.143.197.214
proxy_ip=77.90.60.67
direct_proxy_distinct=true
sing_box_status=running
listener=127.0.0.1:2080
backend_health=ok
cache_path=/tmp/sing-box-cache.db
service_listen_address=127.0.0.1
mixed_proxy_enabled=1
mixed_proxy_port=2080
old_failover_cron=absent
```

The WAN external IP changed during reboot from `193.34.225.28` to `94.143.197.214`; backend router and channel state were updated after the post-reboot heartbeat and healthcheck.

## Backend And UI Status

Final backend router/channel state used by EdgeLink Manager UI:

```text
router_status=podkop_running
management_ip=192.168.1.1
current_wan_interface=pppoe-wan
current_external_ip=94.143.197.214
podkop_status=podkop_running
sing_box_status=running
direct_ip=94.143.197.214
proxy_ip=77.90.60.67
last_healthcheck_status=success_verified
last_apply_status=success_verified
last_backup_path=/etc/vpn-agent/backups/apply-20260629-100443
applied_config_version=1
channel_current_external_ip=94.143.197.214
assigned_config_version=1
assigned_masked_url=vless://*** len=271
```

Final post-reboot backend healthcheck command:

```text
command_id=86ead84c-c3a5-47ec-beb0-5d1e5d8f3918
command_type=run_healthcheck
result_status=success_verified
```

## Router Config Comparison

Compared final router config files against `/etc/vpn-agent/backups/pre-podkop-reinstall-20260629-094448`:

```text
/etc/config/network=unchanged
/etc/config/firewall=unchanged
/etc/config/dhcp=changed
/etc/config/system=unchanged
/etc/config/dropbear=unchanged
```

The DHCP change is from Podkop DNS integration. `/etc/config/network` and `/etc/config/firewall` were not changed.

## Files Changed On Router

Installed packages and dependencies from official Podkop installation:

```text
podkop
luci-app-podkop
sing-box
jq
curl
libcurl4
supporting OpenWrt dependencies installed by opkg
```

Router files changed or created:

```text
/etc/config/podkop
/etc/config/dhcp
/etc/sing-box/config.json
/usr/bin/vpn-agent
/usr/bin/vpn-agent-apply
/etc/vpn-agent/backups/pre-podkop-reinstall-20260629-094448
/etc/vpn-agent/backups/initial-provision-20260629-095352
/etc/vpn-agent/backups/initial-provision-20260629-095725
/etc/vpn-agent/backups/initial-provision-20260629-100016
/etc/vpn-agent/backups/apply-20260629-100155
/etc/vpn-agent/backups/apply-20260629-100443
root crontab containing Podkop list update only
```

No old scripts or secrets were deleted.

No old failover cron was enabled.

## Verification

Local verification:

```text
python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py: passed
sh -n scripts/openwrt/vpn-agent scripts/openwrt/vpn-agent-apply scripts/openwrt/vpn-agent-healthcheck: passed
PYTHONPATH=apps/backend pytest apps/backend/tests/test_phase3e.py: 12 passed, 4 skipped
```

Server/runtime verification:

```text
backend=healthy
frontend=running
postgres=healthy
redis=healthy
caddy=running
public_health={"status":"ok"}
public_version={"name":"edgelink-manager","version":"0.3.0-phase3e"}
```

## Acceptance Criteria Status

- Fresh server backup succeeds: passed, snapshot `276e6180`.
- Router preflight confirms OpenWrt 24.10+ and enough overlay: passed.
- Conflict package check passes or stops with clear blocker: passed, no blockers.
- Podkop/sing-box installed successfully: passed.
- `/etc/config/podkop` exists: passed.
- Mixed proxy configured on port `2080`: passed.
- Initial assigned profile provisioned from backend without provider PATCH: passed.
- Healthcheck succeeds through mixed proxy: passed.
- Backend/UI shows `podkop_running`: passed.
- Rollback test passes after initial health success: passed.
- Real apply test passes: passed.
- Reboot test passes: passed.
- No raw access URLs or secrets are printed/committed: passed for committed files and report.
- No `/etc/config/network`, `/etc/config/firewall`, WAN, or PPPoE changes are made: passed.
- `PHASE3G_REPORT.md` created and pushed: passed with this report commit.

## Blockers

No Phase 3G blockers remain.

## Recommendation For Phase 4

Do not proceed to Phase 4 without explicit confirmation.

Recommended next phase focus:

```text
1. observe post-reboot stability over normal traffic
2. keep provider PATCH/rotation disabled until explicitly approved
3. consider improving UI wording for rollback result_status=failed_rolled_back so it is shown as rollback success rather than generic failure
4. document Podkop 0.7 listener behavior and the required service_listen_address=127.0.0.1 baseline
```
