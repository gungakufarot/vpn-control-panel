# VPN Control Panel

Minimal Phase 1 server bootstrap for a centralized OpenWrt/Podkop and StealthSurf control panel.

## Current Scope

- Docker Compose stack with PostgreSQL, Redis, backend, frontend, and Caddy.
- Backend health/version/status endpoints.
- Frontend login/dashboard skeleton.
- Initial database schema for Phase 2 enrollment work.
- rclone preparation docs only; production backups are not enabled yet.
- restic+rclone backup scripts prepared; daily timer is not enabled yet.

## Safety

- Do not commit `.env`, API keys, SSH keys, rclone config, router tokens, or StealthSurf keys.
- Do not run StealthSurf PATCH requests in Phase 1.
- Do not install Podkop or change OpenWrt network/firewall settings in Phase 1.
- Do not change DNS without explicit approval.

## Local Structure

```text
apps/backend      FastAPI backend
apps/frontend     Static frontend skeleton
apps/worker       Placeholder for future jobs
deploy/caddy      Caddy reverse proxy config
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
curl -H 'Host: api.ulukman.top' http://localhost/api/system/status
```

For production, create a real `.env` directly on the server and never commit it.
