# Phase 3E Report

Date: 2026-06-23

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Deployment path: `/opt/vpn-control-panel`

Product name: `EdgeLink Manager`

## Scope

Phase 3E completed account recovery/security, neutral public naming, public endpoint sanitization, UX rework, public-export preparation, and mock-device simulation.

Phase 3E did not use router/OpenWrt access. No router SSH, router apply, rollback test, reboot, OpenWrt network/firewall change, Podkop change, or StealthSurf PATCH was performed.

## Commits

- `44a75e4 Add phase 3E recovery and rebrand`
- `631628a Sanitize frontend metadata`
- `ec40063 Fix mock audit datetime metadata`

## Backend Changes

- Rebranded backend metadata to `edgelink-manager` / `0.3.0-phase3e`.
- Changed public `/health` to minimal `{"status":"ok"}`.
- Changed public `/version` to neutral `{"name":"edgelink-manager","version":"0.3.0-phase3e"}`.
- Protected detailed `/api/system/status` with authenticated session requirement.
- Added password change endpoint with current-session retention and other-session invalidation.
- Added password-reset request/confirm endpoints with generic public response.
- Added email-change request/confirm endpoints.
- Added SMTP settings placeholders, disabled by default.
- Added emergency CLI:
  - `python -m app.cli reset-admin-password --email ulukm132@gmail.com`
  - `python -m app.cli change-admin-email --old-email <old> --new-email <new>`
- Added neutral route aliases for access profiles, providers, devices, channels, setup links, tasks, and incidents.
- Added mock-device endpoints for health, apply, rollback, and incident simulations.
- Added migration `008_phase3e_recovery_mock.sql` for reset tokens, email-change tokens, incidents, and mock router fields.
- Fixed audit metadata sanitization to serialize `datetime` values.

## Frontend Changes

- Rebranded UI to `EdgeLink Manager`.
- Removed public visible wording for legacy technical terms from the frontend source and generated bundle.
- Added forgot-password and reset-password UI.
- Added settings/security page for password change, email-change request, and SMTP availability status.
- Reworked navigation to neutral Russian labels.
- Migrated UI calls to neutral API aliases.
- Added tasks and incidents pages.
- Added mock-device UI controls.
- Updated frontend title and package metadata to `EdgeLink Manager` / `edgelink-manager-frontend`.

## Docs And Scripts

- Added `docs/smtp.md` with SMTP disabled/default behavior and CLI recovery commands.
- Added `docs/public-release-plan.md` documenting that the current private repository must stay private and any future public repository must be a clean sanitized export.
- Added `docs/adapters.md` for neutral ProviderAdapter and DeviceAdapter interfaces.
- Added `scripts/public-export-dry-run.sh`.
- Added neutral `install/openwrt-bootstrap.sh`.

## Account State

- Primary admin/login account was verified/set to `ulukm132@gmail.com`.
- The server DB has one admin account and the target admin email is present.
- The email update invalidated existing sessions as intended.
- Backup storage Google account is `ulukm1324@gmail.com`; this is private operational documentation only and must not be shown in public UI or public export material.

## Server Deployment

- Copied Phase 3E files to `/opt/vpn-control-panel` without touching `.env`, secrets, runtime data, backups, or router files.
- Rebuilt and recreated backend and frontend containers.
- Applied migration `008_phase3e_recovery_mock.sql`; `schema_migrations` recorded it.
- Updated non-secret server `.env` metadata keys only:
  - `APP_NAME=edgelink-manager`
  - `APP_VERSION=0.3.0-phase3e`
  - `PHASE=3E`
  - `ADMIN_EMAIL=ulukm132@gmail.com`
  - `PUBLIC_PANEL_URL=https://panel.ulukman.top`
- Created a restricted backup of `.env` before the metadata update.

Final compose status:

- backend: healthy
- frontend: running
- postgres: healthy
- redis: healthy
- caddy: running

## Verification

Local verification:

- `python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py`: passed
- `sh -n scripts/public-export-dry-run.sh install/openwrt-bootstrap.sh`: passed
- `npm run build`: passed
- `pytest apps/backend/tests/test_phase3e.py`: `7 passed, 4 skipped`
- `git diff --check`: passed

Public/runtime verification:

- `https://health.ulukman.top/health`: `{"status":"ok"}`
- `https://api.ulukman.top/version`: `{"name":"edgelink-manager","version":"0.3.0-phase3e"}`
- Unauthenticated `https://api.ulukman.top/api/system/status`: `401 not_authenticated`
- Password reset request for unknown email: `{"status":"ok","smtp_configured":false}`
- Authenticated internal `/api/system/status`: `200`
- Mock-device lifecycle over backend loopback:
  - create: `200`
  - health success: `200`
  - health fail: `200`
  - apply success: `200`
  - rollback success: `200`
  - incident link-down: `200`
  - cleanup: completed
- Deployed frontend panel loaded with one script asset.
- Deployed frontend prohibited-term scan result: empty.

## Sanitization Classification

Frontend source, local frontend build output, and deployed frontend bundle have zero matches for:

```text
vpn|vless|stealthsurf|podkop|sing-box|proxy|tunnel
```

Raw access URL / secret scan found no new raw access URLs or committed secrets in Phase 3E files. The only raw-URL-like match is a historical, already-masked Phase 2 report sentence mentioning `vless://` as an omitted/masked class of URL.

Broader repository terminology matches remain in historical reports, backend internal compatibility code, deployment paths/service names, and Phase 3D router-agent artifacts. They are not in the public frontend source or deployed frontend bundle.

## Remaining Limits

- SMTP is disabled, so email delivery for password reset and email-change confirmation is unavailable until SMTP is configured.
- Emergency CLI recovery is the active fallback while SMTP is disabled.
- Phase 3D real router apply/rollback/reboot remains blocked and was not resumed.
- Current private repository remains private; do not make it public. Use a future clean sanitized export for any public `edgelink-manager` repository.
