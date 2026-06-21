# Phase 1 Report - Minimal Server Bootstrap

Date: 2026-06-21

Workspace: `/home/musaev/UI-control-panel`

Server deployment path: `/opt/vpn-control-panel`

Git branch: `UI-control-panel-ulukman`

GitHub repository: `https://github.com/gungakufarot/vpn-control-panel`

## Safety Notes

- No `.env`, API tokens, SSH keys, rclone config, StealthSurf keys, or router tokens were committed.
- No StealthSurf PATCH requests were made.
- No Timeweb DNS records were changed.
- No Podkop installation was attempted.
- No OpenWrt network or firewall settings were changed.
- Production backup pipeline was not enabled.

## Summary

- GitHub repository `vpn-control-panel` was created as a private repository.
- Minimal Docker Compose stack is running on the management server.
- PostgreSQL and Redis are healthy.
- Backend `/health`, `/version`, `/api/system/status`, and mock router audit endpoint work.
- Caddy is routing public HTTPS domains and obtained Let's Encrypt certificates.
- Frontend skeleton is available on `https://panel.ulukman.top`.
- rclone is installed, but Google Drive OAuth remote is not configured yet.

## GitHub

- `gh auth status`: authenticated as `gungakufarot`.
- Repository: `gungakufarot/vpn-control-panel`.
- Visibility: private.
- Remote: `origin https://github.com/gungakufarot/vpn-control-panel.git`.
- Branch: `UI-control-panel-ulukman`.
- GitHub SSH auth is still not configured, but HTTPS push via `gh`/git credential helper is available.

## Files Created

Project skeleton:

```text
apps/backend
apps/frontend
apps/worker
deploy/caddy
deploy/docker-compose.yml
scripts/bootstrap-server.sh
scripts/backup-now.sh
scripts/restore-server.sh
docs/architecture.md
docs/openwrt-agent.md
docs/disaster-recovery.md
README.md
PHASE1_REPORT.md
```

Secret handling:

- `.env.example` is committed with placeholder values only.
- Real server `.env` was created at `/opt/vpn-control-panel/.env` with mode `600`.
- `.gitignore` excludes `.env`, `.env.*`, keys, `rclone.conf`, logs, backups, dumps, and local data directories.

## Server Packages Installed

Installed or confirmed on `root@185.244.163.242:22`:

- `docker.io`
- `docker-compose-v2`
- `rclone`
- `ufw`
- `curl`
- `wget`
- `jq`
- `git`
- `ca-certificates`
- `dnsutils`

Versions:

| Component | Version |
| --- | --- |
| Docker | `29.1.3` |
| Docker Compose | `2.40.3+ds1-0ubuntu1~24.04.1` |
| rclone | `1.60.1-DEV` |
| Caddy container | `v2.11.4` |
| PostgreSQL container | `16.14` |
| Redis container | `7.4.9` |
| Python backend runtime | `3.12.13` |
| nginx frontend runtime | `1.27.5` |
| curl | `8.5.0` |
| wget | `1.21.4` |
| git | `2.43.0` |
| jq | `1.7` |
| dig | `9.18.39-0ubuntu0.24.04.5` |
| ufw | `0.36.2` |

## Firewall

UFW is active.

Rules:

| Port | Status |
| --- | --- |
| `22/tcp` | allowed |
| `80/tcp` | allowed |
| `443/tcp` | allowed |

Defaults:

- Incoming: deny
- Outgoing: allow
- Routed: deny

SSH was checked after enabling UFW and still works.

## Docker Compose Stack

Compose command used:

```bash
docker compose --project-directory /opt/vpn-control-panel -f /opt/vpn-control-panel/deploy/docker-compose.yml up -d --build
```

Services:

| Service | Status |
| --- | --- |
| `postgres` | running, healthy |
| `redis` | running, healthy |
| `backend` | running, healthy |
| `frontend` | running |
| `caddy` | running, publishes 80/443 |

Docker volumes created:

- `vpn-control-panel_postgres_data`
- `vpn-control-panel_redis_data`
- `vpn-control-panel_caddy_data`
- `vpn-control-panel_caddy_config`

## Backend MVP

Backend stack:

- FastAPI
- psycopg
- redis-py
- pydantic-settings
- uvicorn

Endpoints implemented:

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Service, PostgreSQL, Redis health |
| GET | `/version` | Service version metadata |
| GET | `/api/system/status` | Minimal system status |
| GET | `/install` | Installer placeholder, no router changes |
| POST | `/api/router/enroll/audit` | Mock router audit acceptance |

Verified `/health` response:

```json
{"status":"ok","service":"vpn-control-panel","phase":"1","database":"ok","redis":"ok"}
```

Verified `/version` response:

```json
{"service":"vpn-control-panel","version":"0.1.0-phase1","phase":"1"}
```

Verified `/api/router/enroll/audit`:

- Accepts JSON.
- Returns `status: accepted` and `mode: mock`.
- Performs no router-side changes.

## Database Schema

Initial migration file:

```text
apps/backend/migrations/001_initial_schema.sql
```

Tables verified in PostgreSQL:

- `audit_logs`
- `backups`
- `clients`
- `commands`
- `internet_channels`
- `rotation_jobs`
- `router_channel_bindings`
- `routers`
- `sites`
- `stealthsurf_accounts`
- `vpn_configs`

## Caddy / HTTPS Routing

Caddy runs as a container, not as a host package.

Routes:

| Domain | Route | Result |
| --- | --- | --- |
| `https://health.ulukman.top/health` | backend `/health` | OK |
| `https://api.ulukman.top/health` | backend `/health` | OK |
| `https://api.ulukman.top/version` | backend `/version` | OK |
| `https://api.ulukman.top/api/system/status` | backend status | OK |
| `https://panel.ulukman.top` | frontend | OK |
| `https://install.ulukman.top` | backend `/install` | OK |
| `https://update.ulukman.top/version` | backend `/version` | OK |

TLS:

- Let's Encrypt certificates were obtained successfully for `auto`, `api`, `panel`, `health`, `install`, and `update` service hosts.
- HTTP-01 validation succeeded through Caddy.

## Frontend Skeleton

Frontend is a static nginx container.

Implemented placeholders:

- Login placeholder.
- Dashboard placeholder.
- System status card.
- Future section links: Clients, Sites, Internet Channels, Routers, StealthSurf Accounts, VPN Configs, Backups, Logs.

Auth note:

- Authentication is not production-ready in Phase 1.
- Real auth must be implemented in Phase 2 before operational use.

## rclone / Google Drive Backup

Current state:

- rclone is installed on the server.
- `/root/.config/rclone/rclone.conf` does not exist yet.
- No remote named `gdrive` is configured yet.
- Production backup timer/pipeline was not enabled.

Manual OAuth steps required:

1. SSH to the server: `ssh root@185.244.163.242`.
2. Run `rclone config`.
3. Choose `n` for new remote.
4. Name it `gdrive`.
5. Select Google Drive as storage.
6. Choose appropriate scope for backups.
7. When asked for auto config, choose `n` for headless server mode.
8. Open the printed OAuth URL in your browser.
9. Paste the returned authorization code back into the server prompt.
10. Verify with `rclone lsd gdrive:`.

Config path after authorization:

```text
/root/.config/rclone/rclone.conf
```

Do not commit or send `rclone.conf` through git.

## OpenWrt / Router Scope

- No SSH actions were performed against the router in Phase 1.
- No Podkop installation was attempted.
- No router network/firewall settings were changed.
- Backend mock endpoint is ready for future audit payloads: `POST /api/router/enroll/audit`.

## Acceptance Criteria Status

| Criterion | Status |
| --- | --- |
| GitHub repo/branch created and pushed, or blocker documented | OK |
| Docker Compose stack starts | OK |
| PostgreSQL and Redis work | OK |
| Backend `/health` works | OK |
| `https://health.ulukman.top/health` returns `status: ok` | OK |
| `https://api.ulukman.top/health` returns `status: ok` | OK |
| `https://panel.ulukman.top` opens frontend skeleton | OK |
| `.env` and secrets not in git | OK |
| rclone installed or blocker documented | OK, installed; OAuth pending |
| `PHASE1_REPORT.md` created | OK |

## Remaining Blockers / Gaps

- rclone Google Drive OAuth must be completed manually.
- Production backup timer is not configured yet.
- Frontend auth is only a placeholder.
- No persistent router enrollment storage yet; mock endpoint only.
- No StealthSurf sync/rotation logic yet.
- No Podkop apply/rollback implementation yet.
- GitHub SSH auth is not configured, but HTTPS push works.

## Required From User For Phase 2

1. Confirm Phase 2 start.
2. Complete rclone Google Drive OAuth if backups should be enabled in Phase 2.
3. Decide authentication approach for panel users.
4. Confirm whether router enrollment should use one-time tokens, static site tokens, or per-router tokens.
5. Confirm how StealthSurf API credentials should be stored on the server.
6. Confirm policy for any future Podkop installation or config changes on OpenWrt routers.

Do not proceed to Phase 2 without explicit confirmation.
