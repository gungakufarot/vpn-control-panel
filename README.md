# EdgeLink Manager

Self-hosted control panel for clients, sites, channels, edge devices, access profiles, health checks, recovery, and backups.

## Current Scope

- Docker Compose stack with PostgreSQL, Redis, backend, frontend, and Caddy.
- Minimal public health and neutral version endpoints.
- Authenticated system status and audit log views.
- Frontend login, dashboard, hierarchy, device, task, incident, backup, and security settings views.
- Backup helper scripts and restore-test workflow.
- Mock device flow for development while real device access is unavailable.

## Safety

- Do not commit `.env`, API keys, SSH keys, rclone config, device tokens, backup credentials, or DB dumps.
- Do not publish the private repository history.
- Do not change DNS without explicit approval.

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

## Development Smoke Test

```bash
cp .env.example .env
docker compose --project-directory . -f deploy/docker-compose.yml up --build
```

Then check:

```bash
curl -H 'Host: health.ulukman.top' http://localhost/health
curl -H 'Host: api.ulukman.top' http://localhost/version
```

For production, create a real `.env` directly on the server and never commit it.
