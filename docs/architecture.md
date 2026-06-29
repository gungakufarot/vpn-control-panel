# Architecture

## Components

- Caddy terminates HTTPS for service domains and routes traffic to containers.
- FastAPI backend exposes health, version, authenticated system status, setup-link, and mock-device endpoints.
- PostgreSQL stores relational control-plane data.
- Redis is reserved for command queues, locks, and future worker coordination.
- Static frontend provides the EdgeLink Manager interface.

## Domain Routing

- `health.ulukman.top/health` -> backend `/health`
- `api.ulukman.top/*` -> backend
- `install.ulukman.top/*` -> backend setup-link routing
- `update.ulukman.top/*` -> backend update routing
- `panel.ulukman.top/*` -> frontend
- `auto.ulukman.top` -> simple Caddy response

## Data Model

Initial schema tables:

- `clients`
- `sites`
- `internet_channels`
- `devices`
- `router_channel_bindings`
- `provider_accounts`
- `access_profiles`
- `commands`
- `rotation_jobs`
- `audit_logs`
- `backups`

Secrets are referenced by secret-ref fields and must not be stored directly in git.

## Current Direction

- Add authentication and authorization.
- Add setup-link issuance.
- Keep mock-device flows useful while real device access is unavailable.
- Keep provider and device internals behind adapter boundaries.
- Keep public health minimal and detailed status authenticated.
