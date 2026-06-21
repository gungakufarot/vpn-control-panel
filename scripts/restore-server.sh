#!/usr/bin/env bash
set -euo pipefail

cat <<'TEXT'
Restore remains manual in Phase 2.

Required inputs:
- New or existing server with Docker, rclone, restic.
- RESTIC_PASSWORD from secure external storage.
- Google account access for rclone gdrive:.
- GitHub access.
- Timeweb access/token if DNS needs to move.

Outline:
1. Clone repository to /opt/vpn-control-panel.
2. Configure rclone gdrive: on the server.
3. Export RESTIC_PASSWORD.
4. Run: restic -r rclone:gdrive:control-panel-backups snapshots
5. Restore selected snapshot into a temporary directory.
6. Copy .env and secrets/app_master_key into /opt/vpn-control-panel.
7. Start postgres/redis.
8. Restore postgres.sql with psql.
9. Start the full stack.
10. Verify /health and admin login.

No automated destructive restore is performed by this script.
TEXT
