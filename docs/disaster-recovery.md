# Disaster Recovery

## DNS Strategy

Service hosts should point at a single failover target such as `auto.example-control.test`. Disaster recovery should update only that target after a read-before-write check.

DNS changes must remain explicitly approved and guarded.

## Backup Strategy

Use server-side rclone or another restic-supported backend with restic encryption. Provider details must be configured outside git.

Example restic repository:

```text
rclone:example-remote:edgelink-backups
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

## rclone Setup Notes

1. Install rclone on the server.
2. Run `rclone config`.
3. Create a provider-specific remote such as `example-remote`.
4. Choose the least-privileged scope supported by the provider.
5. Complete provider authorization without committing tokens.
6. Verify with `rclone lsd example-remote:`.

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
7. Verify `https://health.example-control.test/health`.

## Timeweb DNS Dry Run

Use the provider-specific DNS dry-run helper to compare the current server public IP with the failover target before any DNS change.

Dry-run only:

```bash
TIMEWEB_API_TOKEN=... scripts/timeweb-dns-dry-run.sh
```

The script does not change DNS by default. The `--apply` path is intentionally guarded and should only be completed in a confirmed maintenance window.

## Must Be Stored Outside The Server

- `RESTIC_PASSWORD`.
- Storage provider access for the configured rclone/restic repository.
- DNS provider API token, if DNS migration is approved.
- GitHub access.
- Server SSH key.
