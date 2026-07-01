# Backup Storage And Retention Plan

Date: 2026-07-01

## Current Backend

The current backup stack uses:

- `restic` for encrypted snapshots.
- `rclone` for remote transport.
- A deployment-configured rclone remote. The current private production deployment may use Google Drive, but generic scripts must not assume Google Drive.
- An encrypted restic repository stored outside the application database.
- A production backup script at `/opt/vpn-control-panel/scripts/backup-now.sh`.
- Backup status records in the PostgreSQL `backups` table.

Secrets are not stored in this document. The restic password, rclone config, app master key, and deployment `.env` must remain private and must never be committed.

## Configuration Variables

Generic backup scripts resolve storage in this order:

- `RESTIC_REPOSITORY`.
- `BACKUP_RESTIC_REPOSITORY`.
- `BACKUP_RCLONE_REMOTE` plus `BACKUP_RESTIC_PATH`.

Example only:

```text
BACKUP_RCLONE_REMOTE=example-remote:
BACKUP_RESTIC_PATH=edgelink-backups
BACKUP_RESTIC_REPOSITORY=rclone:example-remote:edgelink-backups
RESTIC_PASSWORD=<private-secret-storage-only>
```

The backend backup status endpoint now derives the rclone remote and repository path from the configured repository instead of probing `gdrive:` directly.

## Current Measurements

Measured during Phase 5C.4 on 2026-07-01:

- Project directory `/opt/vpn-control-panel`: `2.6M`.
- PostgreSQL database size: `53 MB` (`55106583` bytes).
- Largest tables:
- `public.audit_logs`: `18 MB`.
- `public.automation_decisions`: `14 MB`.
- `public.commands`: `12 MB`.
- `public.incidents`: `168 kB`.
- Docker images: `2.96GB`, with `2.739GB` reclaimable.
- Docker containers: `147.5kB`.
- Docker local volumes: `112.5MB`.
- Docker build cache: `2.451GB`, with `1.249GB` reclaimable.
- PostgreSQL Docker volume: `112.5MB`.
- Restic snapshots count: `28`.
- Latest snapshot ID: `7cf584e2`.
- Latest snapshot restore-size: `37.397 MiB`.
- Latest snapshot raw-data size: `1.470 MiB`.
- Repository remote size from rclone: `12041273` bytes, about `11.48 MiB`.

The repository is currently small because restic deduplicates repeated project files, metadata, and database dumps aggressively.

## Supported Storage Providers

The backup destination should be configurable through a provider abstraction around restic repository URL and rclone configuration.

Recommended providers:

- Google Drive through rclone.
- Another Google Drive account through a separate rclone remote.
- S3-compatible storage.
- Backblaze B2.
- Wasabi.
- MinIO.
- SFTP/SSH target.
- Local disk or NAS mount.

## Storage Switching Feature

Configuration locations:

- Backup destination: deployment environment, currently equivalent to `RESTIC_REPOSITORY`, `BACKUP_RESTIC_REPOSITORY`, or `BACKUP_RCLONE_REMOTE` plus `BACKUP_RESTIC_PATH`.
- Encrypted repository password: deployment secret storage, not git.
- rclone config: host-level private config or encrypted app-managed secret, not git.
- Backup status: PostgreSQL `backups` table.

Safe switching flow:

- Add the new storage provider without deleting the old provider.
- Validate credentials with read-only remote listing.
- Initialize a new restic repository if needed.
- Run a test backup into the new repository.
- Confirm the new snapshot is visible remotely.
- Run a restore test into a temporary environment.
- Switch scheduled backup destination only after the restore test passes.
- Keep the old repository read-only for at least one full retention period.
- Document rollback instructions before the switch.

Rollback flow:

- Revert backup destination settings to the previous repository.
- Run `restic snapshots` against the old repository.
- Run one backup to confirm the old path still works.
- Do not delete the new repository until the next restore drill confirms the old path.

Avoid deleting old repositories early. The old repository is the rollback path if the new provider has quota, consistency, authentication, or regional availability issues.

## Testing New Storage

Test commands should be wrapped by scripts so secrets are not printed.

Minimum validation:

- Remote list succeeds.
- Restic repository probe succeeds or repository init succeeds.
- Test backup succeeds.
- Snapshot confirmation succeeds.
- Restore test finds PostgreSQL dump, `.env`, app master key, compose files, migrations, docs, and metadata.
- Temporary DB restore succeeds.
- Backup DB row records success.

## Retention Policy

Recommended retention if size remains acceptable:

```bash
restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 12 --prune
```

Alternative minimal retention for constrained storage:

- Daily backups: keep `7`.
- Monthly backups: keep `1`.

Recommended schedule:

- Backup: daily.
- Forget without prune: weekly, if prune runtime is a concern.
- Forget with prune: weekly or monthly during a quiet window.
- Repository check: weekly light check.
- Full repository check: monthly if repository size allows.
- Restore drill: monthly to a temporary environment.

## Storage Estimate

Target policy: daily `7`, weekly `4`, monthly `12`, approximately `23` retained snapshots before overlap.

Conservative worst-case estimate:

- If every retained backup were fully unique at the latest logical size, `37.397 MiB * 23 = about 860 MiB`.
- Add operational overhead and growth reserve: allocate at least `2 GiB` for the current workload.

Observed deduplicated estimate:

- Current repository size is about `11.48 MiB` for `28` snapshots.
- Current average physical repository size per snapshot is about `0.41 MiB`.
- A 23-snapshot policy at the current churn profile would likely remain below `25 MiB`.
- A safer deduplicated planning envelope is `50-250 MiB` until database churn increases.

The realistic estimate should be recalculated after real customer traffic, larger audit logs, and more provider/router state changes.

## Alerts

Required alerts:

- Backup script exits non-zero.
- Latest backup DB row is failed.
- No successful backup within the configured freshness window.
- Restic lock count is non-zero for too long.
- Repository size grows faster than expected.
- Restore-test status is failed or stale.
- Rclone remote is unavailable.
- Restic repository check fails.

## Implementation Notes

- Keep backup credentials out of git.
- Keep rclone config out of git.
- Keep repository password out of git.
- Keep DB dumps and restic repositories out of git.
- Prefer dry-run retention first.
- Record retention and prune activity in audit logs or an operator report.
- Keep `scripts/backup-cleanup-broken-gdrive.sh` as an explicitly provider-specific legacy repair helper; do not use it as the generic backup model.
