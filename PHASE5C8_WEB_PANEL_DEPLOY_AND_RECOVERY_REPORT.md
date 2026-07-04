# Phase 5C.8 Web Panel Deploy And Recovery Report

## Status

- Result: `PASS_WITH_CAVEATS`
- Branch: `UI-control-panel-ulukman`
- Runtime deployed from local safe tree based on `74affc2` plus operator-flow navigation and password-policy updates.
- Frontend deployed: `yes`
- Backend deployed: `yes`
- Nginx `/api/*` proxy fixed: `yes`
- Production marker before recovery: `fbeb820`
- Production marker after auth/password recovery: `856dbfb`
- Application code deployed for compact UI/status recovery: `2f18408`
- Application code deployed for backup/recovery/install-links controls: `ce8eb30`
- Later documentation-only syncs may update `.deploy-commit` without rebuilding app containers.
- Compact UI/status recovery pass: deployed and verified.
- Backup/recovery/install-links pass: deployed and verified.

## Pre-Deploy State

- Production path confirmed: `/opt/vpn-control-panel`
- Current marker before deploy: `fbeb820`
- Public health before deploy: `{"status":"ok"}`
- Public version before deploy: `{"name":"edgelink-manager","version":"0.5.1-observation"}`
- Frontend `/api/auth/login` before fix returned nginx HTML instead of backend JSON.
- Backend image before deploy: `vpn-control-panel-backend`, image id `4eb038252b7e`
- Frontend image before deploy: `vpn-control-panel-frontend`, image id `bfb08bc1d492`

## Backups

Pre web/auth deploy snapshot:

```text
/opt/vpn-control-panel/deploy-backups/web-auth-predeploy-20260703T215224Z.tar.gz
```

Pre password-policy deploy snapshot:

```text
/opt/vpn-control-panel/deploy-backups/password-policy-predeploy-20260704T161232Z.tar.gz
```

Pre compact UI/status deploy snapshot:

```text
/opt/vpn-control-panel/deploy-backups/compact-ui-predeploy-20260704T181152Z.tar.gz
```

Pre backup/recovery/install-links deploy snapshot:

```text
/opt/vpn-control-panel/deploy-backups/backup-recovery-predeploy-20260704T201049Z.tar.gz
```

All snapshots excluded `.env`, `secrets/`, `runtime/`, and deploy backup contents.

## Deployment

Source was copied to `/opt/vpn-control-panel` with these excluded paths:

- `.git/`
- `.env`
- `secrets/`
- `runtime/`
- `deploy-backups/`
- frontend `node_modules/` and `dist/`

Services rebuilt/recreated:

- `backend`
- `frontend`

Services not rebuilt/recreated:

- `postgres`
- `redis`
- `caddy`

## Auth Recovery

Root cause fixed:

- `panel.ulukman.top` same-origin `/api/*` now reaches backend through frontend nginx proxy.
- Frontend no longer blindly parses non-JSON responses.
- Invalid login now returns JSON and Russian message.

Verified production curl checks:

```text
POST https://panel.ulukman.top/api/auth/login
status=401
content-type=application/json
body={"ok":false,"error":"invalid_credentials","message":"Неверный логин или пароль"}
```

```text
POST https://api.ulukman.top/api/auth/login
status=401
content-type=application/json
body={"ok":false,"error":"invalid_credentials","message":"Неверный логин или пароль"}
```

```text
POST https://panel.ulukman.top/api/auth/login malformed JSON
status=400
content-type=application/json
body={"ok":false,"error":"invalid_request","message":"Некорректный запрос"}
```

Panel root:

```text
GET https://panel.ulukman.top/
status=200
content-type=text/html
```

## SMTP Password Reset

SMTP is configured and password reset email delivery works.

Verified production reset request:

```text
POST https://panel.ulukman.top/api/auth/password-reset/request
status=200
content-type=application/json
body={"ok":true,"status":"ok","smtp_configured":true,"message":"Если такой администратор есть, ссылка восстановления будет отправлена."}
```

The operator confirmed receipt of the Gmail reset email.

Security caveat: one Google App Password was pasted into chat during setup. It should be revoked and replaced in Google Account security settings, then updated in `/opt/vpn-control-panel/.env` and backend restarted. The value is not stored in git or this report.

## Password Policy

Password policy updated to operator requirement:

- Minimum 8 characters.
- Latin/ASCII characters only.
- At least one uppercase Latin letter.
- At least one lowercase Latin letter.
- At least one special character.
- Digits allowed but not required.

Production checks with fake reset token:

```text
Password! -> invalid_or_expired_token
```

This proves the password passes policy and reaches token validation.

```text
Password1 -> password_policy_failed
```

This proves a password without a special character is rejected.

```text
ПарольAa! -> password_policy_failed
```

This proves non-Latin characters are rejected.

## Admin Access Recovery

- Admin email: `ulukm132@gmail.com`
- Server-side admin reset performed: `yes`
- Password printed in chat/report: `no`
- Password hash printed: `no`
- Temporary password storage: `/root/edgelink-admin-temp-password.txt`
- Temporary password file mode: `600`
- Login verification after reset: HTTP `200`

Manual reset command:

```bash
docker compose --project-directory /opt/vpn-control-panel -f /opt/vpn-control-panel/deploy/docker-compose.yml exec backend python -m app.cli reset-admin-password --email ulukm132@gmail.com
```

## Manual UI Test Readiness

- Create client: `yes`
- Create site/object: `yes`
- Create channel: `yes`
- Generate install command: `yes`, reachable from sidebar as `Подключение`
- Add router through enrollment: `yes`
- Show router online/last_seen: `yes`
- Add VPN/profile URL from web panel: `yes`
- Store URL encrypted/masked: `yes`
- Bind channel/profile/router: `yes`
- Manual apply button for one router: `yes`, safety-gated
- Command status visible: `yes`, `Задачи`
- Health status visible: `yes`, `Устройства` and `Инциденты`

The main UI readiness gap found during recovery was that the enrollment/setup-link page existed but was not reachable from the sidebar. Added sidebar navigation item `Подключение`.

## Compact UI And Status Pass

The follow-up UI pass addresses operator feedback after auth recovery:

- Main tables are denser with narrower sidebar/content spacing.
- Create forms for populated sections are collapsible under `Новый ...` / `Ручной профиль доступа`.
- `ЛК админа` is visible from the sidebar and top bar.
- Top-right account entry is now a profile button that opens `ЛК админа`.
- `ЛК админа` status text was rewritten to show positive/clear states instead of inverted labels such as `нет, доступен`.
- Email change confirmation now uses a 6-digit code sent to the new email address and confirmed inside `ЛК админа`.
- Clients, objects, channels, devices, provider accounts, and access profiles show visible row actions.
- Row actions include `Редактировать`, `Пауза`, `Возобновить`, and safe `Удалить` where supported.
- Deletes are soft/status-based: clients become `blocked`; sites/channels/devices/profiles become `disabled`; access profiles are unassigned before disable.
- Router/device list now shows an effective visible status and the raw DB status as `БД:`.
- Routers with stale `last_seen_at` older than 5 minutes show `нет связи` / `offline` even if raw DB status is still active.
- Router lists ignore disabled channel bindings when showing the primary assigned channel.
- Frontend manual-apply readiness uses the same effective router status, so stale/offline devices are not presented as ready.

Neutral API aliases added or completed for UI actions:

- `PATCH /api/access-profiles/{config_id}`
- `DELETE /api/access-profiles/{config_id}`
- `PATCH /api/providers/accounts/{account_id}`
- `DELETE /api/providers/accounts/{account_id}`
- `PATCH /api/devices/{router_id}`
- `DELETE /api/devices/{router_id}`
- `PATCH /api/channels/{channel_id}`
- `DELETE /api/channels/{channel_id}`

Production deploy status for this compact/status pass: completed.

Production router status verification after deploy:

```text
287f951d-dd0e-4de9-8d30-9871e9380164 raw=waiting_config effective=offline seconds_since_seen=75025
6ae7ac37-3547-4d3f-89f4-1e6c4777d3f5 raw=waiting_config effective=offline seconds_since_seen=93060
eea7432f-634e-4411-99bb-af433d35f8aa raw=podkop_running effective=podkop_running seconds_since_seen=14
```

The lab router reported by the operator as disconnected is no longer shown as active/ready; it resolves to `offline` from stale `last_seen_at`.

## Backup Recovery And Install Links Pass

The follow-up backup/recovery/install-links pass deployed commit `ce8eb30` and added web-panel controls for operator-managed recovery readiness:

- Backend image now includes `postgresql-client` for `pg_dump` and `psql` inside safe backup/restore-test flows.
- Backend container now has read-only mounts for project `.env`, `deploy/`, `docs/`, and `scripts/` so encrypted backups include recovery-critical assets.
- `GET /api/system/links` returns panel/API/install URLs and operator recovery script references.
- `GET /api/backups/settings` and `PATCH /api/backups/settings` expose backup display/schedule/retention settings.
- `POST /api/backups/run` creates a full encrypted restic snapshot from DB dump plus recovery assets.
- `POST /api/backups/test-restore` restores the latest snapshot into a temporary DB and validates required files.
- Router setup link generation now supports explicit `dry_run` and `execute` modes.
- The `Подключение` page now shows installer links and defaults to dry-run command generation.
- The `Резервные копии` page now shows backup readiness, settings, history, safe backup/run actions, restore-test, and server-side recovery commands.
- Browser raw backup download remains intentionally unavailable because full backups include `.env` and the app master key.
- Full destructive restore remains a server-side guided recovery path, not a one-click live-panel action.

Production deployment steps completed:

```text
rsync source to /opt/vpn-control-panel with secret/runtime exclusions -> PASS
docker compose build backend frontend -> PASS
docker compose up -d --no-deps backend frontend -> PASS
```

Production verification after deploy:

```text
backend=healthy
frontend=running
postgres=healthy
redis=healthy
caddy=running
GET https://api.ulukman.top/health -> 200 application/json
GET https://panel.ulukman.top/ -> 200 text/html
POST https://api.ulukman.top/api/auth/login invalid credentials -> 401 application/json
POST https://panel.ulukman.top/api/auth/login invalid credentials -> 401 application/json
frontend nginx -t -> PASS
```

Protected endpoint verification used a temporary admin session created inside the backend container and deleted immediately after checks. No token, generated installer command, password, `.env`, or raw secret value was printed.

```text
GET /api/system/links -> PASS
GET /api/backups/settings -> PASS
GET /api/backups/status -> status=ready, restic_installed=True, remote_configured=True, repo_initialized=True
POST /api/setup-links dry_run -> PASS, generated --dry-run, smoke token revoked
POST /api/setup-links execute -> PASS, generated --execute, smoke token revoked
POST /api/backups/run -> status=success, encrypted snapshot created
POST /api/backups/test-restore -> status=success
GET /api/backups/status after run -> status=ready, last_snapshot_id_present=true, restore_test_status=success
GET /api/backups -> latest_status=success, latest_size_bytes_present=true, latest_file_name_present=true
```

The restore-test validates these latest-snapshot checks:

```text
postgres_dump=true
env_file=true
app_master_key=true
compose_file=true
metadata=true
temp_db_restore=true
```

## Production Safety Readback

Before deploy:

```text
router_count=3
router_status=podkop_running:1
router_status=waiting_config:2
active_command_count=0
open_incident_count=0
```

After deploy/password-policy checks:

```text
active_command_count=0
open_incident_count=0
```

After compact UI/status deploy:

```text
active_command_count=0
open_incident_count=0
```

After backup/recovery/install-links deploy:

```text
active_command_count=0
open_incident_count=0
```

Production router SSH/touch: `no`

Production apply queued: `no`

Provider refresh/PATCH: `no`

Scheduled refresh/mass push: `no`

Phase 5D: `no`

## Runtime Health

Post-deploy Compose state:

- `backend`: healthy
- `frontend`: running
- `postgres`: healthy
- `redis`: healthy
- `caddy`: running

Post compact UI/status deploy Compose state:

- `backend`: healthy
- `frontend`: running
- `postgres`: healthy
- `redis`: healthy
- `caddy`: running

Frontend nginx validation:

```text
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

Backend public health:

```text
https://api.ulukman.top/health -> {"status":"ok"}
```

Panel root after compact UI/status deploy:

```text
https://panel.ulukman.top/ -> 200 text/html
```

Auth JSON checks after compact UI/status deploy:

```text
POST https://panel.ulukman.top/api/auth/login invalid credentials -> 401 application/json
POST https://api.ulukman.top/api/auth/login invalid credentials -> 401 application/json
POST https://panel.ulukman.top/api/auth/login malformed JSON -> 400 application/json
```

## Tests And Scans

Local frontend build:

```text
npm run build -> PASS
```

Frontend Docker build and nginx config test:

```text
docker build apps/frontend && nginx -t -> PASS
```

Backend targeted auth/password tests:

```text
6 passed, 1 warning
```

Compact UI/status local validation:

```text
npm run build -> PASS
docker build apps/frontend -> PASS
docker run frontend nginx -t -> PASS
docker build apps/backend -> PASS
python3 -m py_compile app/main.py -> PASS
docker run backend python -m pytest -q -> 81 passed, 4 skipped, 6 warnings
git diff --check -> PASS
scripts/public-export.sh --dry-run -> secret_hits=0, scan_status=passed
```

Backup/recovery/install-links local validation:

```text
npm run build -> PASS
python3 -m py_compile app/main.py -> PASS
git diff --check -> PASS
scripts/public-export.sh --dry-run -> secret_hits=0, scan_status=passed
docker build apps/backend -> PASS
docker build apps/frontend -> PASS
docker run frontend nginx -t -> PASS
docker run backend python -m pytest -q -> 83 passed, 4 skipped, 6 warnings
```

Public export/secret scan:

```text
scripts/public-export.sh --dry-run
```

## Rollback Plan

If frontend/backend recovery must be rolled back:

1. Restore files from the relevant snapshot under `/opt/vpn-control-panel/deploy-backups/`.
2. Rebuild/recreate backend and frontend:

```bash
docker compose --project-directory /opt/vpn-control-panel -f /opt/vpn-control-panel/deploy/docker-compose.yml build backend frontend
docker compose --project-directory /opt/vpn-control-panel -f /opt/vpn-control-panel/deploy/docker-compose.yml up -d --no-deps backend frontend
```

3. Verify backend health and panel login route.

Preferred rollback snapshot for the latest password-policy-only change:

```text
/opt/vpn-control-panel/deploy-backups/password-policy-predeploy-20260704T161232Z.tar.gz
```

Preferred rollback snapshot for the latest backup/recovery/install-links change:

```text
/opt/vpn-control-panel/deploy-backups/backup-recovery-predeploy-20260704T201049Z.tar.gz
```

## Final Recommendation

Use the panel normally for password reset, 6-digit email-change confirmation, backup/restore-test operations, setup-link generation, and manual lab UI testing. Rotate the Google App Password because one value was exposed in chat. Keep production router apply, provider refresh/PATCH, and Phase 5D disabled unless explicitly approved.
