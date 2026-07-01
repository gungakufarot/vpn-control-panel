# Architecture

## Components

- Caddy terminates HTTPS for service domains and routes traffic to containers.
- FastAPI backend exposes health, version, authenticated system status, setup-link, and mock-device endpoints.
- PostgreSQL stores relational control-plane data.
- Redis is reserved for command queues, locks, and future worker coordination.
- Static frontend provides the EdgeLink Manager interface.

## Domain Routing

- `health.example-control.test/health` -> backend `/health`
- `api.example-control.test/*` -> backend
- `install.example-control.test/*` -> setup links and OpenWrt install artifacts
- `update.example-control.test/*` -> optional update/version routing
- `panel.example-control.test/*` -> frontend
- `auto.example-control.test` -> optional DNS failover target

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
- Keep mock-device flows useful for development while real OpenWrt agent flows remain guarded by readiness checks.
- Keep provider and device internals behind adapter boundaries.
- Keep public health minimal and detailed status authenticated.
