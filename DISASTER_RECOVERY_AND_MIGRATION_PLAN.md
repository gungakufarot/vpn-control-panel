# Disaster Recovery And Migration Plan

Date: 2026-07-01

## What Must Be Backed Up

Required backup material:

- PostgreSQL database.
- Deployment environment secret material.
- App master key file.
- rclone config.
- Restic repository password.
- Caddy config.
- Docker Compose files.
- Backend migration files.
- Install scripts and router agent scripts.
- Documentation needed to restore operations.
- Upload/config data if added later.

Never commit any of the secret-bearing material above. Never print decrypted secret values in reports.

## New Server Restore

High-level restore flow:

- Provision a new server.
- Install Docker and Docker Compose.
- Install restic and rclone if host-level backup scripts need them.
- Clone the repository.
- Restore deployment secrets to the new server through a secure channel.
- Restore app master key file.
- Restore rclone config.
- Set restic repository password through private environment or secret storage.
- Confirm `RESTIC_REPOSITORY`, `BACKUP_RESTIC_REPOSITORY`, or `BACKUP_RCLONE_REMOTE` plus `BACKUP_RESTIC_PATH` points at the intended backup repository.
- Confirm backup storage connectivity.
- Restore latest restic snapshot into a temporary restore directory.
- Restore PostgreSQL dump into the database.
- Start postgres and redis.
- Run migrations.
- Start backend, frontend, and caddy.
- Verify `/health` and `/version`.
- Run decrypt probe without printing secret values.
- Verify backup status.
- Verify routers reconnect.
- Verify watchdog state and command queue.
- Keep automation in dry-run with kill switch enabled until observation passes.

## Domain/IP Migration

Recommended model:

- Routers should use domain names for backend/panel URL.
- Avoid hardcoded server IP addresses on routers.
- Lower DNS TTL before migration.
- Bring up the new server in parallel.
- Restore data and secrets.
- Verify health before DNS switch.
- Switch DNS to the new server.
- Observe router reconnects.
- Roll back DNS if migration fails.

## If Routers Use Old IP

If current routers are configured with an old IP instead of a domain:

- Prepare a safe command path to update agent backend URL.
- Confirm command queue is clean before any update.
- Use exact-scope rollout, not mass push.
- Keep a manual SSH fallback.
- Do not change WAN/firewall/network.
- Record all changes in audit/reporting.

Risks:

- Routers may stop polling if the old IP is removed too early.
- Manual recovery may be required for routers without reachable SSH.
- DNS migration is safer than per-router IP migration.

## Restore Drill

Recommended schedule:

- Monthly restore drill to a temporary environment.
- Weekly lightweight repository check.
- Monthly deeper repository check if repository size allows.
- Monthly decrypt probe without printing values.
- Optional single-router reconnect test only when safe and explicitly approved.

Restore drill success criteria:

- Snapshot visible.
- Required files present.
- PostgreSQL dump restores.
- Migrations pass.
- Backend starts.
- `/health` returns `ok`.
- `/version` returns neutral release metadata.
- Secret decrypt probe passes without printing values.
- Backup status is ready.

## Migration Checklist

- Run pre-migration backup.
- Confirm snapshot remotely.
- Freeze risky automation.
- Confirm kill switch enabled.
- Confirm no queued/running commands.
- Deploy new server.
- Restore data and secrets.
- Verify backend and frontend health.
- Verify backup status.
- Verify decrypt probes.
- Switch DNS.
- Observe routers.
- Confirm command queue stays clean.
- Confirm incidents remain controlled.
- Produce final migration report.

## Rollback Checklist

- Revert DNS to the previous server.
- Confirm previous server still has healthy services.
- Confirm routers reconnect.
- Keep new server intact for forensic comparison.
- Do not delete the old backup repository.
- Record rollback reason and timing.

## Current Readiness

Disaster recovery readiness: PARTIAL.

Ready:

- Backup script works.
- Fresh snapshots are visible remotely.
- Backup DB rows are recorded.
- Restore-test script exists and has hardened local permissions.
- Repeatable redeploy/bootstrap scripts exist and keep secrets out of source sync.
- Restore helper script documents the current manual-safe restore flow and configured repository without printing secrets.
- Public health/version endpoints are stable.

Remaining blockers:

- A full restore drill to a temporary server was not executed in Phase 5C.4.
- New-server bootstrap still requires private restoration of `.env`, app master key, rclone config, and restic password before stack start.
- Install-domain artifact hosting is staged but not finalized as a signed public release pipeline.
- Router reconnect on a restored server has not been tested in this phase.
