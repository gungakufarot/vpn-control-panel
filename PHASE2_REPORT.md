# Phase 2 Report - Auth, Control Model, Enrollment, StealthSurf Sync

Date: 2026-06-21

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Deployment path: `/opt/vpn-control-panel`

## Safety Notes

- No `.env`, API keys, SSH keys, rclone config, router tokens, raw `vless://` URLs, DB dumps, or backup archives were committed.
- StealthSurf integration used only safe GET calls: `/locations` and `/configs`.
- No StealthSurf PATCH/rotate was implemented or executed.
- No Timeweb DNS records were changed.
- No Podkop installation was attempted.
- No OpenWrt network/firewall settings were changed.
- Router installer was audit/enrollment only.
- Full VPN connection URLs are encrypted in DB and shown masked by default.

## GitHub / Commits

Latest pushed commit: `52e7da3 Fix OpenWrt installer board parsing`

Notable Phase 2 commits:

- `03bd205 Add phase 2 backend foundations`
- `7754fce Add phase 2 React admin UI`
- `b90fc66 Prepare phase 2 backup and DR scripts`
- `1055631 Fix VPN config sync unique index`
- `f7dcd80 Add StealthSurf account notes migration`
- `854c705 Report restic repository initialization status`
- `d85c6ea Handle backup status command timeouts`
- `23102b3 Avoid printing router enrollment secrets`
- `a5856c8 Use line based OpenWrt enrollment payload`
- `afd9f97 Add router status migration`
- `eafe0cf Add router current external IP migration`
- `52e7da3 Fix OpenWrt installer board parsing`

Final git state during verification:

```text
## UI-control-panel-ulukman...origin/UI-control-panel-ulukman
```

## Server / Stack

Docker Compose stack is running.

| Service | Status |
| --- | --- |
| `postgres` | healthy |
| `redis` | healthy |
| `backend` | healthy |
| `frontend` | running |
| `caddy` | running, serving 80/443 |

Core public checks:

```json
GET https://health.ulukman.top/health
{"status":"ok","service":"vpn-control-panel","phase":"2","database":"ok","redis":"ok"}
```

```json
GET https://api.ulukman.top/version
{"service":"vpn-control-panel","version":"0.2.0-phase2","phase":"2"}
```

`https://panel.ulukman.top` returns HTTP 200 and serves the React/Vite frontend.

## Database Migrations

Before Phase 2 DB migration, a pre-migration dump was created on the server:

```text
/var/backups/vpn-control-panel/pre-phase2-20260621T083025Z.sql
```

Applied migrations:

```text
001_initial_schema.sql
002_phase2_schema.sql
003_vpn_config_unique_index.sql
004_stealthsurf_notes.sql
005_router_status.sql
006_router_current_external_ip.sql
```

## Authentication

Implemented:

- Admin user bootstrap from server-only `.env`.
- Password hashing with bcrypt.
- Server-side session table.
- Secure HTTP-only session cookie.
- Endpoints:
  - `POST /api/auth/login`
  - `POST /api/auth/logout`
  - `GET /api/auth/me`

Verified login proof:

```json
{"email":"ulukm***@gmail.com","role":"admin"}
```

## Secret Storage

Implemented:

- `APP_MASTER_KEY` generated on server at `/opt/vpn-control-panel/secrets/app_master_key`.
- File mode is managed as `600`.
- Fernet encryption for secret values.
- `system_settings` stores installation marker and master key fingerprint.
- `secrets` table stores encrypted values and masked values.
- Fingerprint mismatch puts backend into recovery/error mode instead of overwriting data.

Stored encrypted secret types used in Phase 2:

- `stealthsurf_api_key`
- `vpn_connection_url`

No raw secret is logged or returned by list endpoints.

## Backend API Implemented

System:

- `GET /health`
- `GET /version`
- `GET /api/system/status`
- `GET /api/system/config`

Auth:

- `POST /api/auth/login`
- `POST /api/auth/logout`
- `GET /api/auth/me`

CRUD/control model:

- Clients CRUD.
- Sites CRUD.
- Internet Channels CRUD.
- Router list/detail/update/bind/commands/events foundations.
- VPN Configs list/manual/create/update/assign/unassign/reveal.
- Enrollment token create/list/revoke.
- Router enroll/audit/heartbeat/command-result foundations.
- StealthSurf account CRUD/test/sync/configs/locations.
- Backups list/status/run placeholder/test-restore placeholder.
- Audit logs list.

Current verified counts:

```json
{"clients":2,"sites":2,"internet_channels":1,"routers":1,"vpn_configs":11}
```

## Frontend UI

Migrated static skeleton to React + Vite.

UI language: Russian.

Implemented pages:

- Login.
- Dashboard.
- Clients.
- Sites.
- Internet Channels.
- Routers.
- StealthSurf Accounts.
- VPN Configs.
- Enrollment Tokens.
- Backups.
- Logs.

Frontend proof:

- `https://panel.ulukman.top` returns HTTP 200.
- React root is served by nginx through Caddy.
- Login uses `https://api.ulukman.top` with cookie credentials.

## Client / Site / Internet Channel Proof

Demo client/site/channel were created through authenticated API.

Client proof:

```json
{"name":"Phase2 Demo Client 083513","status":"active","sites_count":1,"internet_channels_count":1,"routers_count":1}
```

Internet channel proof:

```json
{"code":"phase2-wan-083513","vpn_config_masked":"vless://*** len=271","routers_count":1,"status":"active"}
```

Architecture rule is implemented:

- VPN config is assigned to `internet_channels.assigned_vpn_config_id`.
- Routers attach to internet channels through `router_channel_bindings`.
- Router inherits config through the internet channel relationship.

## StealthSurf Sync Proof

Configured one StealthSurf account through UI/API flow. API key is encrypted in DB.

Masked API key example:

```text
stlt***ae len=39
```

Safe GET test:

```json
{"status":"ok","status_code":200,"locations_count":29}
```

Safe GET sync:

```json
{"status":"ok","locations_count":29,"configs_count":11}
```

VPN configs proof:

```json
{"count":11,"sample":{"source_type":"stealthsurf_api","protocol":"vless-2410","connection_url_masked":"vless://*** len=266","status":"free"}}
```

No full `connection_url` was printed in verification output or report.

## Enrollment / OpenWrt Proof

Implemented:

- `POST /api/enrollment-tokens`
- `GET /api/enrollment-tokens`
- `DELETE /api/enrollment-tokens/{id}`
- `GET /i/{token}` dynamic BusyBox-compatible installer.
- `POST /api/router/enroll`
- `POST /api/router/enroll/audit`
- `POST /api/router/heartbeat`
- `POST /api/router/command-result`

Installer behavior:

- Uses `wget` by default.
- Does not require `curl` or `jq`.
- Checks OpenWrt release, model/board, architecture, version, overlay free space, `wget`, `uci`, Podkop status, external IP, DNS/backend reachability.
- Sends audit/enrollment to backend.
- If Podkop is missing, stops safely and prints the expected message.
- Does not install Podkop.
- Does not change network/firewall.
- Does not apply VPN config.
- Does not print router token or agent token.

Router run proof:

```text
=== VPN Control Panel OpenWrt enrollment audit ===
Sending audit to https://api.ulukman.top
Backend accepted enrollment.
Podkop not installed. Router enrolled as podkop_missing. Install Podkop manually and rerun audit/enrollment.
```

Router API proof:

```json
{"name":"OpenWrt","model":"Xiaomi Mi Router AX3000T","openwrt_version":"24.10.4","status":"podkop_missing","podkop_status":"podkop_missing","current_external_ip":"193.34.225.104","current_wan_interface":"pppoe-wan","internet_channel_code":"phase2-wan-083513"}
```

Enrollment token status proof:

```json
{"status":"used","router_id":"eea7432f-634e-4411-99bb-af433d35f8aa","used_at":"2026-06-21T08:51:59.198771Z"}
```

Unused active enrollment tokens were revoked after test retries. Final token status counts:

```text
revoked|8
used|1
```

## Backup / rclone / restic

Current state:

- `rclone` installed on host and backend image.
- `restic` installed on host and backend image.
- `gdrive:` remote is configured and mounted by user at `/mnt/gdrive`.
- Server-side `/root/.config/rclone/rclone.conf` exists but is not committed.
- `RESTIC_PASSWORD` is present in server-only `.env`.
- Daily timer is not enabled.

Backup status API proof:

```json
{"rclone_installed":true,"restic_installed":true,"gdrive_remote_configured":true,"restic_password_present":true,"restic_repository_initialized":false,"status":"backup_repository_not_initialized","restic_error":"rclone:gdrive:control-panel-backups"}
```

Important blocker:

- Manual `scripts/backup-now.sh` attempted to initialize restic repository through `rclone:gdrive:control-panel-backups`.
- It failed with Google Drive API `403 rateLimitExceeded` while creating restic key/config objects.
- A partial `control-panel-backups` directory structure now exists on Google Drive: `data`, `index`, `keys`, `locks`, `snapshots`, but restic reports missing config.
- This partial repository should be cleaned up or repaired before retrying restic backup.

Google Drive quota mismatch:

```text
Total: 15 GiB
Free: 14.950 GiB
```

This does not match the expected 5 TB account and must be checked in Google account/rclone OAuth context.

## Scripts Added / Updated

- `scripts/backup-now.sh` - restic+rclone encrypted backup attempt.
- `scripts/backup-status.sh` - host-side backup readiness/status.
- `scripts/restore-server.sh` - manual restore outline, non-destructive.
- `scripts/test-restore.sh` - lists snapshots only, no destructive restore.
- `scripts/timeweb-dns-dry-run.sh` - read-only Timeweb DNS comparison, guarded `--apply` path.

## Known Issues / Blockers

- Restic repository initialization failed due Google Drive API rate limit/quota response.
- Google Drive remote reports 15 GiB, not 5 TB.
- Partial broken restic repo folder exists in `gdrive:control-panel-backups`.
- No production backup timer enabled.
- Frontend is functional MVP but not fully polished table/detail UX.
- Tests/CI are not implemented yet; verification was done through live API/curl and Docker health checks.
- Router agent is audit/enrollment only. No command polling script is installed on router yet.
- Actual `apply_connection_url` remains intentionally disabled/not implemented for OpenWrt.

## Manual Actions Required

1. Confirm whether to delete/recreate partial `gdrive:control-panel-backups` restic directory.
2. Verify why rclone Google Drive account reports only 15 GiB instead of expected 5 TB.
3. If using restic+rclone, retry manual backup after cleanup/quota cooldown.
4. Store `RESTIC_PASSWORD` outside the server.
5. Confirm Phase 3 only after Podkop is manually installed and `uci show podkop` output is available.

## Phase 2 Acceptance Criteria

| Criterion | Status |
| --- | --- |
| Real login works | OK |
| Admin user can log in | OK |
| UI pages exist: clients/sites/channels/routers/StealthSurf/VPN/enrollment/backups/logs | OK |
| Client/site/internet channel CRUD works | OK, create/list verified |
| StealthSurf account encrypted API key | OK |
| StealthSurf API test works | OK |
| StealthSurf configs sync into DB | OK, 11 configs |
| Full connection URL encrypted/masked | OK |
| VPN config assigned to internet channel | OK |
| Enrollment token generated | OK |
| Installer URL returns BusyBox-compatible script | OK |
| Test OpenWrt router ran installer | OK |
| Router appears in UI/API | OK |
| Router status shows `podkop_missing` | OK |
| No OpenWrt network/firewall/Podkop changes | OK |
| Backup status page shows readiness/blocker | OK |
| `PHASE2_REPORT.md` created and pushed | OK |
| No secrets committed | OK |

Do not proceed to Phase 3 without explicit confirmation.
