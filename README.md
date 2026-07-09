# EdgeLink Manager

Self-hosted control panel for clients, sites, channels, edge devices, access profiles, health checks, recovery, and backups.

## Current Scope

- Current version: `0.5.1-observation`.
- Current readiness phase: `5C.4` observation and production readiness packaging complete.
- Docker Compose stack with PostgreSQL, Redis, backend, frontend, and Caddy.
- Minimal public health and neutral version endpoints.
- Authenticated system status and audit log views.
- Frontend login, dashboard, hierarchy, device, task, incident, backup, and security settings views.
- Backup helper scripts and restore-test workflow.
- Repeatable deploy/bootstrap helper scripts that exclude secrets and runtime data.
- Real OpenWrt device integration path with vpn-agent/watchdog scripts and readiness gates.
- Mock device flow remains available for development and UI/backend testing.
- Production router installer is not yet GO; current scripts are lab-preview/skeleton pending hosted install artifacts and lab-router validation.

## Safety

- Do not commit `.env`, API keys, SSH keys, rclone config, device tokens, backup credentials, or DB dumps.
- Do not publish the private repository history.
- Do not change DNS without explicit approval.
- Do not start Phase 5D, provider refresh, router apply, scheduled refresh, mass push, or broader automation without explicit approval.
- Serve user-facing OpenWrt install scripts from your own install domain, not directly from GitHub raw.
- Do not install sing-box separately when the official Podkop installer already installs it; install or verify Podkop first, then verify sing-box.

## Local Structure

```text
apps/backend      FastAPI backend
apps/frontend     React frontend
apps/worker       Placeholder for future jobs
deploy/caddy      Caddy routing config
deploy            Docker Compose
scripts           Server and backup helper scripts
docs              Architecture and operations notes
```

## Production Readiness Docs

- `PHASE5C4_OBSERVATION_AND_PRODUCTION_READINESS_REPORT.md`
- `PHASE5C5_PUBLIC_INSTALLER_HARDENING_REPORT.md`
- `BACKUP_STORAGE_AND_RETENTION_PLAN.md`
- `ROUTER_PROVISIONING_PLAN.md`
- `DISASTER_RECOVERY_AND_MIGRATION_PLAN.md`
- `PUBLIC_RELEASE_AND_INSTALLATION_PLAN.md`
- `docs/bootstrap-and-redeploy.md`

## Development Smoke Test

```bash
cp .env.example .env
docker compose --project-directory . -f deploy/docker-compose.yml up --build
```

Then check:

```bash
curl -H 'Host: health.example-control.test' http://localhost/health
curl -H 'Host: api.example-control.test' http://localhost/version
```

For production, create a real `.env` directly on the server and never commit it.

For public review, use sanitized exports or a separately reviewed public-release branch. Do not copy private `.env`, tokens, raw access URLs, rclone/restic secrets, DB dumps, backup repositories, customer data, or private logs.
