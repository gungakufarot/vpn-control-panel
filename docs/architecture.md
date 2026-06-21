# Architecture

## Phase 1 Components

- Caddy terminates HTTPS for service domains and routes traffic to containers.
- FastAPI backend exposes health, version, system status, installer placeholder, and router audit mock endpoints.
- PostgreSQL stores relational control-plane data.
- Redis is reserved for command queues, locks, and future worker coordination.
- Static frontend provides a non-production dashboard skeleton.

## Domain Routing

- `health.ulukman.top/health` -> backend `/health`
- `api.ulukman.top/*` -> backend
- `install.ulukman.top/*` -> backend `/install`
- `update.ulukman.top/*` -> backend placeholder routing
- `panel.ulukman.top/*` -> frontend
- `auto.ulukman.top` -> simple Caddy response

## Data Model

Initial schema tables:

- `clients`
- `sites`
- `internet_channels`
- `routers`
- `router_channel_bindings`
- `stealthsurf_accounts`
- `vpn_configs`
- `commands`
- `rotation_jobs`
- `audit_logs`
- `backups`

Secrets are referenced by secret-ref fields and must not be stored directly in git.

## Phase 2 Direction

- Add authentication and authorization.
- Add router enrollment token issuance.
- Replace mock router audit with persistent audit storage.
- Add read-only StealthSurf sync.
- Add manual Podkop config apply with rollback only after explicit approval.
