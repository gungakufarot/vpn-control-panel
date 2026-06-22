# Phase 3 Report - Backup Repair, Podkop Install, and Router Audit

Date: 2026-06-22

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Server deployment path: `/opt/vpn-control-panel`

Router SSH target used in this phase: `root@192.168.2.1:22`

## Safety Notes

- No `.env`, API keys, router tokens, rclone config, restic password, Timeweb token, SSH keys, DB dumps, backup archives, app master key, or raw VPN URLs were committed.
- No StealthSurf PATCH requests were made by OpenCode. A pre-existing router cron job made automatic StealthSurf PATCH attempts and was disabled after explicit user confirmation.
- No DNS records were changed.
- No OpenWrt `network` or `firewall` config was changed. Podkop startup changed `dhcp` and `podkop` config as part of service operation.
- Podkop was installed only after router backup and user confirmation to preserve the existing Podkop config.
- No new VPN config was applied by OpenCode. Existing router-side Podkop URL was preserved and then changed by the pre-existing failover cron before it was disabled.
- No Phase 4 or Phase 5 work was started.

## Git State

Initial HEAD at the start of this run:

```text
bde179f Add phase 2 completion report
```

Backup repair commits pushed during this run:

```text
29cfa2d Improve backup repair and status reporting
16e0fe4 Populate backup remote path
4e1bf0d Harden backup database status updates
89fe430 Add phase 3 backup and router preflight report
e0aaf7c Update phase 3 Podkop install report
981df47 Persist router podkop status
```

HEAD before this report update:

```text
981df47 Persist router podkop status
```

## Phase 3A - Backup Repair

### Google Drive Quota

Verified on server with `rclone about gdrive:`:

```text
Total:   5 TiB
Used:    0 B
Free:    5.000 TiB
Trashed: 0 B
Other:   50.965 MiB
```

This satisfies the previous stop condition where the remote showed only 15 GiB.

### Broken Restic Repository Cleanup

Previous broken path:

```text
gdrive:control-panel-backups
```

Dry-run result:

```text
remote=gdrive:control-panel-backups
has_config=no
contents:
data/
index/
keys/
locks/
snapshots/
DRY RUN: would rename broken repository
```

The broken repository was renamed, not deleted:

```text
gdrive:control-panel-backups-broken-20260622-103604
```

### Backup Scripts / UI Status

Implemented or updated:

- `scripts/backup-cleanup-broken-gdrive.sh`
- `scripts/backup-now.sh`
- `deploy/systemd/vpn-control-backup.service`
- `deploy/systemd/vpn-control-backup.timer`
- `GET /api/backups/status` quota and snapshot fields
- Backups page UI quota/snapshot/broken repo display

Systemd timer files were created but not enabled.

### Restic Backup Result

Clean restic repository was initialized:

```text
rclone:gdrive:control-panel-backups
```

Manual backup command run:

```bash
/opt/vpn-control-panel/scripts/backup-now.sh
```

Restic snapshots verified:

```text
1e3f0fc5  2026-06-22 10:38:57  entirely.mature.emu  /var/backups/vpn-control-panel/work/20260622T103800Z
aef93226  2026-06-22 10:41:58  entirely.mature.emu  /var/backups/vpn-control-panel/work/20260622T104100Z
```

Current backup API proof:

```json
{"status":"ready","quota_total":"5 TiB","quota_free":"5.000 TiB","restic_repository_initialized":true,"restic_broken_repository":false,"last_snapshot_id":"aef93226","last_backup":{"status":"success","file_name":"aef93226"}}
```

Note:

- Google Drive API returned temporary `rateLimitExceeded` retries during backup, but the final backup completed and snapshot `aef93226` was created.
- No daily timer was enabled.

## Server Status

Docker Compose stack was healthy during verification:

- `postgres`: healthy
- `redis`: healthy
- `backend`: healthy
- `frontend`: running
- `caddy`: running

Public health endpoint:

```json
{"status":"ok","service":"vpn-control-panel","phase":"2","database":"ok","redis":"ok"}
```

## Phase 3B - Router Preflight

Router target changed by user and verified:

```text
root@192.168.2.1:22
```

Preflight results:

- OpenWrt: `24.10.7 r29197-ab4c7d6af7`
- Kernel: `6.6.141`
- Target: `mediatek/filogic`
- Architecture: `aarch64_cortex-a53`
- Model: `Xiaomi Mi Router AX3000T`
- Board: `xiaomi,mi-router-ax3000t`
- Overlay free: `52.7M`
- RAM available: about `128764 KiB`
- `opkg update`: OK, signatures passed
- Tools present: `wget`, `curl`, `jq`, `uci`
- WAN ping to `77.88.8.8`: OK
- External IP from router: `92.62.70.24`
- DNS for `api.ulukman.top`: OK
- `https://api.ulukman.top/health`: OK

### Podkop Preflight Finding

Unexpected finding:

- `/etc/config/podkop` / UCI data already exists.
- `service podkop status` returns `Service "podkop" not found:`.
- Therefore the router is not in the expected clean `podkop_missing` state. It appears to have Podkop configuration present, but no Podkop service installed/registered.

Masked UCI summary:

```text
podkop.settings=settings
podkop.main=section
podkop.main.connection_type='proxy'
podkop.main.proxy_config_type='url'
podkop.main.proxy_string='vless://*** masked; full URL omitted'
podkop.main.mixed_proxy_enabled='1'
podkop.main.mixed_proxy_port='2080'
service podkop status -> Service "podkop" not found
```

Candidate mapping detected from existing UCI data:

```text
url_field=podkop.main.proxy_string
connection_type_field=podkop.main.connection_type
config_type_field=podkop.main.proxy_config_type
mixed_proxy_enabled_field=podkop.main.mixed_proxy_enabled
mixed_proxy_port_field=podkop.main.mixed_proxy_port
mapping_status=detected_from_existing_config_but_service_missing
```

### Initial Stop Condition

Stop condition triggered:

```text
full URL appeared in command output during preflight uci show podkop
```

The full URL is not written into this report or committed to git. Because it appeared in runtime command output, treat that router-side config URL as exposed and rotate/replace it later through the safe manual flow.

Actions initially stopped:

- Podkop install was paused.
- No `/etc/config/network` or `/etc/config/firewall` changes were made.
- No VPN apply/rollback was attempted.

User then explicitly approved continuing with `Backup and preserve` for the existing `/etc/config/podkop`.

## Phase 3B Continuation - Backup and Install

### Official Podkop Install Source

Official docs used:

```text
https://podkop.net/docs/install/
https://github.com/itdoginfo/podkop
```

Docs requirement matched this router:

- OpenWrt `24.10.7`
- Overlay free before install: `52.7M`
- Architecture: `aarch64_cortex-a53`
- Router model: `Xiaomi Mi Router AX3000T`

Conflict package check before install:

```text
getdomains_packages=
https_dns_proxy_packages=
iptables_legacy_packages=
podkop_packages=jq=1.8.1-r1
```

### Pre-Install Backup

Pre-install backup created on the router:

```text
/etc/vpn-agent/backups/pre-podkop-install-20260622T105537Z
```

Saved 20 files including config copies and UCI exports. The backup includes the preserved existing `/etc/config/podkop`; do not print or commit it because it contains a raw VPN URL.

### Install Result

Official installer script used from:

```text
https://raw.githubusercontent.com/itdoginfo/podkop/refs/heads/main/install.sh
```

Installer result:

```text
installer_exit=0
podkop=v0.7.19-r1
luci-app-podkop=v0.7.19-r1
sing-box=1.12.22-r1
jq=1.8.1-r1
```

Russian LuCI translation was not installed.

Existing config was preserved by opkg:

```text
/etc/config/podkop preserved
/etc/config/podkop-opkg created as package default
/etc/config/sing-box preserved
/etc/config/sing-box-opkg created as package default
/etc/sing-box/config.json preserved/used
/etc/sing-box/config.json-opkg created as package default
```

No raw VPN URL was printed during install output.

### Runtime Fix

Initial after-install audit showed:

```text
service podkop status -> not running
sing-box process -> present
127.0.0.1:2080 listener -> missing
proxy health -> failed
```

Recent log showed `sing-box` failed to open `/tmp/sing-box/cache.db` because `/tmp/sing-box` did not exist.

Runtime-only fix applied:

```text
mkdir -p /tmp/sing-box
chmod 700 /tmp/sing-box
service podkop stop
service podkop start
```

After this fix:

```text
service podkop start rc=0
service sing-box status=running
listener 127.0.0.1:2080=active
listener 127.0.0.1:9090=active
```

Note: `service podkop status` later returns `not running` again because the Podkop init service starts the controller script through procd while the active runtime daemon is `sing-box`. Health should be judged by `sing-box`, listeners, DNS, and proxy checks.

### Persistent Cache Path Fix

To avoid requiring manual `/tmp/sing-box` creation after reboot, Podkop cache path was changed with backup, restart, healthcheck, and rollback logic:

```text
backup_dir=/etc/vpn-agent/backups/pre-cache-path-fix-20260622T120834Z
old_cache_path=/tmp/sing-box/cache.db
new_cache_path=/tmp/sing-box-cache.db
cache_path_fix=success
proxy_ip=77.90.61.174
listener_2080=1
```

Post-fix backup:

```text
/etc/vpn-agent/backups/post-cache-path-fix-20260622T120906Z
```

Post-fix summary:

```text
cache_path=/tmp/sing-box-cache.db
sing_box_status=running rc=0
dnsmasq_status=running rc=0
listener_2080=1
failover_cron_lines=0
podkop_list_update_cron_lines=1
proxy_ip=77.90.61.174
backend_health={"status":"ok","service":"vpn-control-panel","phase":"2","database":"ok","redis":"ok"}
```

### Runtime Health

Final masked health check:

```text
direct_ip=92.62.70.24
proxy_ip=77.90.61.174
backend_health={"status":"ok","service":"vpn-control-panel","phase":"2","database":"ok","redis":"ok"}
sing_box_status=running rc=0
dnsmasq_status=running rc=0
listener_2080=1
failover_cron_lines=0
```

Current masked mapping:

```text
connection_type=proxy
proxy_config_type=url
proxy_string_scheme=vless
proxy_string_length=272
mixed_proxy_enabled=1
mixed_proxy_port=2080
source_network_interfaces=br-lan
dns_server=77.88.8.8
url_field=podkop.main.proxy_string
```

No raw URL is included in this report.

### Post-Install Backup

Post-install-success backup created:

```text
/etc/vpn-agent/backups/post-podkop-install-success-20260622T115700Z
```

Saved current router config, UCI exports, crontab, package list, and masked health summary. Do not print or commit backup contents because they may include raw VPN URLs.

## Pre-Existing StealthSurf Failover Cron

Read-only audit discovered an existing router automation:

```text
/root/podkop-stealthsurf-failover/stealthsurf-podkop-failover.sh
```

It was not created by OpenCode in this run. It was active in crontab and made StealthSurf PATCH attempts before it was disabled, including:

```text
PATCH settings failed ... http=429
failover succeeded location_id=1
```

This explains why current `proxy_string_length` changed from the pre-install value. This also means the existing router-side URL should be considered exposed and externally mutated by previous automation.

User approved disabling the old cron line.

Crontab backup and disable record:

```text
/etc/vpn-agent/backups/disable-stealthsurf-failover-20260622T115622Z
removed_failover_lines=1
failover_lines_remaining=0
podkop_list_update_lines_remaining=1
```

Only the cron line was removed. The directory, script, config, and secret files under `/root/podkop-stealthsurf-failover` were not deleted or edited.

## Router Files Changed

Persistent file/config changes made or caused during Phase 3B:

- Installed packages: `podkop`, `luci-app-podkop`, `sing-box`.
- Created package default conffiles: `/etc/config/podkop-opkg`, `/etc/config/sing-box-opkg`, `/etc/sing-box/config.json-opkg`.
- Podkop startup changed `/etc/config/dhcp` and `/etc/config/podkop` compared with the pre-install backup.
- OpenCode created `/tmp/sing-box` as an initial runtime directory, then changed `podkop.settings.cache_path` to `/tmp/sing-box-cache.db` after backup and healthcheck.
- OpenCode removed only the old StealthSurf failover cron line after user approval.
- Podkop created its own daily list update cron line: `13 9 * * * /usr/bin/podkop list_update`.

Config comparison against pre-install backup:

```text
network_changed=no
firewall_changed=no
dhcp_changed=yes
podkop_changed=yes
system_changed=no
dropbear_changed=no
wireless_changed=no
```

No direct manual edits were made to `/etc/config/network` or `/etc/config/firewall`.

## Backend Status Update

Backend/router database was updated after successful masked runtime health:

```text
router_id=eea7432f-634e-4411-99bb-af433d35f8aa
status=podkop_running
podkop_status=podkop_running
current_external_ip=92.62.70.24
current_wan_interface=pppoe-wan
internet_channel_id=87740697-1496-4ca1-a584-b35dda0b618a
internet_channel_code=phase2-wan-083513
internet_channel.current_external_ip=92.62.70.24
```

Server verification:

```text
postgres=healthy
redis=healthy
backend=healthy
frontend=running
caddy=running
```

Backend gap fixed and deployed:

- Commit: `981df47 Persist router podkop status`.
- Deployment marker: `/opt/vpn-control-panel/.deploy-commit = 981df47`.
- `/api/router/heartbeat` now persists `podkop_status` when supplied.
- `/api/routers/{router_id}` PATCH now allows `podkop_status`.
- Deployed backend verification: `podkop_status_allowed=true`.
- The router status was initially updated directly in PostgreSQL before this backend fix was deployed.

## Blockers

1. The original router-side URL appeared in runtime command output before masking was added; treat it as exposed.
2. The pre-existing failover cron made automatic StealthSurf PATCH requests before it was disabled; review/rotate StealthSurf state before Phase 4.
3. Current Podkop config was changed by the old failover cron to `location_id=1` before disabling, so it is not the same URL seen in the initial preflight backup.
4. Phase 3D safe `apply_connection_url`/rollback flow has not been implemented or tested yet.
5. Reboot behavior has not been tested after the cache path fix.

## Not Done

- No Phase 3D safe apply/rollback implementation was run.
- No new StealthSurf config was selected or applied by OpenCode.
- No StealthSurf PATCH was made by OpenCode.
- No reboot test was performed.
- Backup timer was still not enabled.

## Next Safe Steps

1. Add a router-side safe apply script for `podkop.main.proxy_string` with backup, masked logs, restart, healthcheck, and rollback.
2. Test rollback using a harmless masked config transition before any StealthSurf PATCH automation.
3. Reboot-test the router after confirming a maintenance window.
4. Rotate/replace the exposed router-side VPN URL only after safe apply/rollback is proven.

Do not proceed to Phase 4/5 until Phase 3D safe apply/rollback is implemented and verified.
