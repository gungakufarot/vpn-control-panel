# Bootstrap And Redeploy

This document keeps server bootstrap and repeatable redeploy safe without putting secrets in git, shell history, or reports.

## Secrets Boundary

Never pass these values in a public command, commit, screenshot, or ticket:

- `.env` production values.
- `secrets/app_master_key`.
- rclone config and OAuth tokens.
- `RESTIC_PASSWORD`.
- Telegram, SMTP, provider, router, and access-profile secrets.
- Database dumps and restic repository data.

Supply those files through a private channel after the base server is prepared.

## New Server Bootstrap

Run on the target server as root:

```bash
DEPLOY_DIR=/opt/vpn-control-panel \
REPO_URL=https://github.com/example/vpn-control-panel.git \
BRANCH=main \
bash scripts/bootstrap-server.sh
```

The bootstrap script installs Docker, Compose, rclone, restic, git, and basic tools. It creates root-owned deployment, runtime, secret, and backup directories. If `REPO_URL` is supplied, it clones/syncs the application source without copying local secrets.

It does not make a production system ready by itself. Before starting the stack, restore these privately on the target server:

- `${DEPLOY_DIR}/.env` with production values, mode `0600`.
- `${DEPLOY_DIR}/secrets/app_master_key`, mode `0600`.
- rclone config under the root account if restic uses rclone.
- restic repository password through private environment/secret storage.
- DNS records and firewall policy only after explicit migration approval.

When the secret files are in place, the stack can be started explicitly:

```bash
DEPLOY_DIR=/opt/vpn-control-panel START_STACK=true bash scripts/bootstrap-server.sh
```

## Repeatable Production Redeploy

Run from a clean local checkout:

```bash
DEPLOY_HOST=root@example.com \
DEPLOY_DIR=/opt/vpn-control-panel \
API_HEALTH_URL=https://api.example.com/health \
PANEL_URL=https://panel.example.com/ \
scripts/deploy-production.sh
```

The deploy script:

- Fails by default if tracked files are modified locally.
- Syncs a `git archive` of `HEAD`, so untracked local files are never deployed.
- Creates a remote predeploy tarball excluding secrets, runtime data, backups, build output, and local plans.
- Syncs source with the same exclusions.
- Rebuilds and restarts `backend frontend` by default.
- Updates `.deploy-commit` on the target server.
- Optionally verifies API/panel URLs.

Use `DEPLOY_SERVICES="backend frontend caddy"` only when routing changes require Caddy recreation. Use `ALLOW_DIRTY=true` only for an intentional emergency hotfix.

## Backup And Restore Validation

Before a risky migration or after a major deploy:

```bash
bash /opt/vpn-control-panel/scripts/backup-now.sh
bash /opt/vpn-control-panel/scripts/backup-restore-test.sh
```

Success means a fresh restic snapshot exists and the latest PostgreSQL dump restored into a temporary database. It is still not a full new-server restore drill.

Full disaster-recovery readiness requires a separate temporary server restore with private secrets restored out-of-band, service health verified, decrypt probes passing without printed values, and router reconnect behavior observed safely.
