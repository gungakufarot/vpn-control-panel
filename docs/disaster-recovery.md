# Disaster Recovery

## DNS Strategy

The service hosts are CNAMEs to `auto.ulukman.top`. Disaster recovery should update only the `auto.ulukman.top` A record after a read-before-write check.

Phase 1 does not change DNS records.

## Backup Strategy

Use server-side rclone with Google Drive after manual OAuth authorization.

Recommended remote:

```text
gdrive:control-panel-backups/<hostname>/
```

Recommended contents:

- PostgreSQL dump.
- Project deployment files excluding `.env` and `.git`.
- Docker volume snapshots when needed.
- Checksums.

## rclone OAuth Steps

1. Install rclone on the server.
2. Run `rclone config`.
3. Create remote `gdrive`.
4. Select Google Drive.
5. Choose the desired Drive scope.
6. Select headless mode when asked for auto config.
7. Open the printed OAuth URL in your browser.
8. Paste the authorization code back into the server prompt.
9. Verify with `rclone lsd gdrive:`.

Config location for root:

```text
/root/.config/rclone/rclone.conf
```

Never commit `rclone.conf`.

## Restore Outline

1. Provision server and install Docker/rclone.
2. Pull the repository and create `.env` from secure storage.
3. Download backup artifacts with `rclone copy`.
4. Start PostgreSQL and Redis.
5. Restore PostgreSQL dump.
6. Start backend, frontend, and Caddy.
7. Verify `https://health.ulukman.top/health`.
