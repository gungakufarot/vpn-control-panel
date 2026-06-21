# Disaster Recovery

## DNS Strategy

The service hosts are CNAMEs to `auto.ulukman.top`. Disaster recovery should update only the `auto.ulukman.top` A record after a read-before-write check.

Phase 1 does not change DNS records.

## Backup Strategy

Use server-side rclone with Google Drive and restic encryption after manual OAuth authorization.

Recommended restic repository:

```text
rclone:gdrive:control-panel-backups
```

Recommended contents:

- PostgreSQL dump.
- `/opt/vpn-control-panel/.env`.
- `/opt/vpn-control-panel/secrets/app_master_key`.
- Docker Compose and Caddy config.
- Migration files and docs.
- Current git commit hash.
- Checksums.

Because restic encrypts the repository, `.env` and `app_master_key` may be included inside backups. They must still never be committed to git.

Required external secret:

```text
RESTIC_PASSWORD
```

The user must store this outside the server. Without it, encrypted backups cannot be restored.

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

## Timeweb DNS Dry Run

Use `scripts/timeweb-dns-dry-run.sh` to compare the current server public IP with `auto.ulukman.top` in Timeweb.

Dry-run only:

```bash
TIMEWEB_API_TOKEN=... scripts/timeweb-dns-dry-run.sh
```

The script does not change DNS by default. The `--apply` path is intentionally guarded and should only be completed in a confirmed maintenance window.

## Must Be Stored Outside The Server

- `RESTIC_PASSWORD`.
- Google account access for `gdrive:`.
- Timeweb API token.
- GitHub access.
- Server SSH key.
