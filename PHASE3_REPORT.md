# Phase 3 Report - Backup Repair and Router Preflight

Date: 2026-06-22

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Server deployment path: `/opt/vpn-control-panel`

Router SSH target used in this phase: `root@192.168.2.1:22`

## Safety Notes

- No `.env`, API keys, router tokens, rclone config, restic password, Timeweb token, SSH keys, DB dumps, backup archives, app master key, or raw VPN URLs were committed.
- No StealthSurf PATCH requests were made.
- No DNS records were changed.
- No OpenWrt network/firewall settings were changed.
- Podkop installation was not performed because a stop condition triggered during preflight.
- No VPN config was applied to Podkop.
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
```

HEAD before this report commit:

```text
4e1bf0d Harden backup database status updates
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

### Stop Condition

Stop condition triggered:

```text
full URL appeared in command output during preflight uci show podkop
```

The full URL is not written into this report or committed to git. Because it appeared in runtime command output, treat that router-side config URL as exposed and rotate/replace it later through the safe manual flow.

Actions stopped:

- Podkop was not installed.
- Router pre-install backup was not created because stop occurred before install step.
- No `/etc/vpn-agent` files were installed.
- No `/etc/config/network` or `/etc/config/firewall` changes were made.
- No `/etc/config/podkop` changes were made.
- No VPN apply/rollback was attempted.

## Router Files Changed

No persistent config files were intentionally changed by OpenCode.

The preflight command included `opkg update` as requested by the spec; this refreshes package lists under OpenWrt runtime package list locations. No network/firewall/Podkop config was modified.

## Blockers

1. Router already has Podkop UCI config containing a full VPN URL, but the Podkop service is missing.
2. The raw URL appeared in runtime command output, triggering the safety stop condition.
3. Podkop installation method should be chosen only after deciding how to handle the existing partial/stale Podkop config.
4. The existing router-side URL should be considered exposed and should be rotated/replaced later.

## Manual Actions Needed

1. Confirm whether to continue Phase 3B despite the pre-existing Podkop UCI config.
2. Confirm whether the existing `/etc/config/podkop` should be preserved, backed up, and used as mapping source, or reset/recreated by the official Podkop installer.
3. Confirm whether to rotate the exposed router-side VPN URL later in Phase 4 after safe apply/rollback is proven.
4. Confirm if OpenCode should proceed with official Podkop install on this router after creating router backups.

## Next Safe Step If Approved

If you approve continuing Phase 3B:

1. Create `/etc/vpn-agent/backups/pre-podkop-install-YYYYMMDD-HHMMSS` on router.
2. Backup network/firewall/dhcp/podkop and UCI outputs with all future terminal output masked.
3. Use official Podkop install documentation from `https://podkop.net/docs/install/`.
4. Stop if the installer asks to remove/change unrelated network packages.
5. Re-run masked Podkop audit and update backend status.

Do not proceed to Podkop install, Phase 3D, Phase 4, or Phase 5 without explicit confirmation after this stop condition.
