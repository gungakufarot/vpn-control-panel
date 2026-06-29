# Phase 3F Report

Date: 2026-06-29

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Deployment path: `/opt/vpn-control-panel`

Product name: `EdgeLink Manager`

## Scope

Phase 3F completed public-clean export preparation, UX polish, non-destructive backup restore testing, mock-device flow V2, and account recovery/security verification.

Phase 3F did not use router/OpenWrt access. No router SSH, real device apply, rollback test, reboot, OpenWrt network/firewall change, Podkop change, or provider PATCH was performed.

The private `vpn-control-panel` repository remains private. No public GitHub repository was created or published.

## Commits

- `81d199d Add phase 3F UX restore and export flow`
- `3ca5ce3 Fix mock audit UUID metadata`

## Initial Runtime Checks

- Local branch at start: `UI-control-panel-ulukman`.
- Local baseline commit: `621be8a Add phase 3E completion report`.
- Server compose stack was healthy/running before Phase 3F changes.
- Public `/health` returned `{"status":"ok"}`.
- Public `/version` returned `{"name":"edgelink-manager","version":"0.3.0-phase3e"}`.
- Unauthenticated detailed status remained protected.

## Backend Changes

- Added migration `009_phase3f_incident_status.sql` for incident type/status timestamps and indexes.
- Added restore-test status fields to `/api/backups/status`.
- Added `/api/backups/test-restore` guidance for the manual host-side restore script.
- Enriched `/api/tasks` with device, channel, and client context.
- Enriched `/api/incidents` with device, channel, and client context.
- Added incident actions:
  - `POST /api/incidents/{incident_id}/acknowledge`
  - `POST /api/incidents/{incident_id}/resolve`
  - `POST /api/incidents/{incident_id}/ignore`
- Extended mock-device creation to accept an internet channel binding.
- Extended mock-device simulations to create task and incident records with channel context.
- Fixed audit metadata sanitization for `uuid.UUID` values after mock apply initially returned `500`.

## Frontend Changes

- Added clickable dashboard cards for channel, device, access-profile, backup, and incident drilldowns.
- Added client hierarchy tree: client, site, channel, devices, and access profile.
- Added channel detail panel with client/site/code/current external IP/provider label/profile/version/devices/last check/last task/incidents.
- Added device detail panel and moved technical fields under diagnostics/advanced UI.
- Updated tasks page with type, status, channel, device, created, started, completed, and error columns.
- Updated incidents page with type, severity, client, channel, device, status, created, updated, and action controls.
- Updated backup page to show restore-test status.
- Updated settings/security page to show SMTP disabled/reset unavailable state and CLI recovery guidance.
- Polished mock-device UI actions for create, health success/fail, apply, rollback, and incident simulation.

## Docs, Scripts, And Config

- Updated `.env.example` with neutral product metadata, Phase 3F marker, SMTP placeholders, and blank backup password placeholder.
- Updated `README.md` with neutral public-facing naming.
- Updated `docs/smtp.md` with Gmail App Password guidance, SMTP safety rules, and CLI fallback recovery steps.
- Neutralized public-export-facing architecture and device-agent documentation.
- Added Caddy header cleanup and neutral automatic-setup response text.
- Disabled nginx server tokens in the frontend container.
- Added `scripts/public-export.sh` for sanitized dry-run public export generation and scanning.
- Added `scripts/backup-restore-test.sh` for non-destructive restic restore testing into a temporary database.

## Public Export Dry Run

- Command: `scripts/public-export.sh --dry-run`.
- Export directory: `/tmp/edgelink-manager-public-export`.
- Restricted public-term hits: `0`.
- Secret-pattern hits: `0`.
- Scan status: `passed`.
- Publish status: `not_published`.

No public repository was created. The current private repository was not made public.

## Backup Restore Test

- Command: `PROJECT_DIR=/opt/vpn-control-panel /opt/vpn-control-panel/scripts/backup-restore-test.sh`.
- Result: `success`.
- Snapshot: `05a1811e`.
- Restore directory: `/var/backups/vpn-control-panel/restore-test/20260629-075610`.
- Status file: `/opt/vpn-control-panel/runtime/backup-restore-test-status.json`.
- The test restored into a temporary database only and dropped the temporary database after verification.
- Authenticated `/api/backups/status` reported `restore_test_status=success`.

## Server Deployment

- Copied Phase 3F files to `/opt/vpn-control-panel` without touching `.env`, secrets, runtime data, backup archives, or router files.
- Rebuilt and recreated backend and frontend containers.
- Restarted/recreated Caddy for header cleanup.
- Applied migration `009_phase3f_incident_status.sql`; `schema_migrations` recorded it.

Final compose status:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running

## Verification

Local verification:

- `python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py`: passed.
- `sh -n scripts/public-export.sh`: passed.
- `sh -n scripts/backup-restore-test.sh`: passed.
- `sh -n scripts/public-export-dry-run.sh`: passed.
- `sh -n install/openwrt-bootstrap.sh`: passed.
- `npm run build`: passed.
- Backend tests after UUID sanitizer fix: `12 passed, 4 skipped`.
- Frontend source/build restricted-term scan: empty.
- Frontend source-map check: no `.map` files.
- Public export scan: passed.

Runtime verification:

- `https://health.ulukman.top/health`: `{"status":"ok"}`.
- `https://api.ulukman.top/version`: `{"name":"edgelink-manager","version":"0.3.0-phase3e"}`.
- Unauthenticated `https://api.ulukman.top/api/system/status`: `401 not_authenticated`.
- Password reset request for unknown email: `{"status":"ok","smtp_configured":false}`.
- Deployed panel loaded with title `EdgeLink Manager`.
- Deployed panel assets: `/assets/index-Do5ZCFMd.js`, `/assets/index-1e2JkdNG.css`.
- Deployed panel source-map check: no `.map` assets.
- Deployed panel restricted public-term scan: empty.
- Public responses expose no application server header from Caddy/frontend cleanup.

Mock-device lifecycle V2 after UUID sanitizer fix:

- create: `200`.
- health success: `200`.
- health fail: `200`.
- apply success: `200`.
- rollback success: `200`.
- incident link-down: `200`.
- task records: `2`.
- incident records: `1`.
- cleanup: completed.

Account recovery/security verification:

- Emergency CLI help works for admin password reset and admin email change.
- Admin DB check: one admin account and target admin email present.
- Authenticated internal `/api/system/status`: `200`.
- SMTP status: `smtp_configured=false`.
- A loopback HTTP login-cookie diagnostic returned login `200` followed by `/api/auth/me` `401` because the app correctly sets the session cookie as `Secure`; the HTTP loopback client does not resend that cookie. This was diagnostic only and did not require a code change.

## Sanitization Classification

- Public `/health` remains minimal.
- Public `/version` remains neutral.
- Detailed system status remains authenticated only.
- Frontend source, local frontend build output, deployed frontend bundle, and public export are clean for the restricted public terminology list.
- Public export is clean for configured secret-pattern scans.
- Remaining broader repository matches are historical/private/internal: Phase reports, backend compatibility code, tests, migrations, deployment paths, and private device-agent scripts. These are not included in the public export.

## Remaining Limits

- SMTP is disabled, so email delivery for password reset and email-change confirmation is unavailable until SMTP is configured with server-only credentials.
- Emergency CLI recovery remains the active fallback while SMTP is disabled.
- Phase 3D real router apply/rollback/reboot remains blocked and was not resumed.
- The current private repository remains private; use only a future clean sanitized export for any public `edgelink-manager` repository.
