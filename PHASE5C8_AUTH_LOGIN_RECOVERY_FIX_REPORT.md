# Phase 5C.8 Auth Login Recovery Fix Report

## Status

- Implementation status: `PASS`
- Production runtime status: `PASS_NEEDS_DEPLOY`
- Branch: `UI-control-panel-ulukman`
- Production deploy marker observed before this fix: `fbeb820`
- Production deploy performed in this step: `no`

## Scope

This phase addresses only web panel authentication, login error handling, password recovery UX, and safe admin password reset documentation.

No production router, provider refresh, router apply, scheduled refresh, mass push, DNS, `.env`, app master key, provider credentials, access URLs, router tokens, database dumps, backup secrets, or SSH keys were read, printed, edited, or changed.

## Root Cause

The panel frontend was built with `VITE_API_BASE_URL` unset, so browser API calls used same-origin paths such as `/api/auth/login` on `panel.ulukman.top`.

Production Caddy routes `panel.ulukman.top` to the frontend container, and the frontend nginx config did not proxy `/api/*` to the backend. As a result, `POST https://panel.ulukman.top/api/auth/login` returned non-JSON nginx HTML (`405 text/html`) instead of backend JSON.

The frontend API helper then blindly ran `JSON.parse(text)` on that non-JSON response, producing the browser error:

```text
JSON.parse: unexpected character at line 1 column 1 of the JSON data
```

The deployed backend also still uses the older auth error shape for invalid login:

```json
{"detail":"invalid_credentials"}
```

That is JSON, but it is not the required `{ok,error,message}` auth contract and it does not by itself provide the Russian invalid-password message.

## Changes

Changed files:

- `apps/frontend/nginx.conf`
- `apps/frontend/src/App.jsx`
- `apps/backend/app/main.py`
- `apps/backend/tests/test_phase3e.py`

Frontend changes:

- Added an nginx `/api/` proxy from the frontend container to `backend:8000`.
- Used Docker DNS runtime resolution for the backend upstream so nginx can start even when the backend name is not resolvable at config-test time.
- Made the frontend `api()` helper check `Content-Type` before parsing JSON.
- Added safe frontend errors for non-JSON and malformed JSON responses:
  - `Сервер вернул не JSON. Проверьте API/backend.`
  - `Сервер вернул некорректный JSON. Проверьте API/backend.`
- Added frontend compatibility mapping for old deployed backend auth errors, including `invalid_credentials -> Неверный логин или пароль`.
- Improved forgot-password UX:
  - Requires an email before sending the request.
  - Shows a loading state.
  - Shows `Восстановление через email пока не настроено. Используйте серверный admin reset.` when SMTP is disabled or the old backend returns `smtp_configured: false`.

Backend changes:

- Added auth JSON helper responses for `/api/auth/*`.
- Added `/api/auth/*` validation handling so malformed auth requests return JSON:
  - HTTP `400`
  - `{"ok": false, "error": "invalid_request", "message": "Некорректный запрос"}`
- Added auth middleware fallback so unexpected `/api/auth/*` server errors return JSON:
  - HTTP `500`
  - `{"ok": false, "error": "server_error", "message": "Ошибка сервера"}`
- Updated invalid login response to:
  - HTTP `401`
  - `{"ok": false, "error": "invalid_credentials", "message": "Неверный логин или пароль"}`
- Updated successful login response to include the required shape while preserving cookie auth:
  - `{"ok": true, "status": "ok", "access_token": "...", "user": {...}}`
- Updated password-reset request/confirm endpoints to return JSON with `ok`, `status`, `error`, and/or `message` fields.
- SMTP delivery failures return generic JSON server errors without leaking SMTP details.

Tests added:

- Invalid credentials JSON contract.
- Successful login JSON contract and session cookie set.
- Malformed auth JSON request contract.
- Password reset request with SMTP disabled.
- Password reset confirm error contract.

## Admin Password Reset

Existing CLI command verified:

```bash
docker compose --project-directory /opt/vpn-control-panel -f /opt/vpn-control-panel/deploy/docker-compose.yml exec backend python -m app.cli reset-admin-password --email <admin-email>
```

Default behavior uses hidden interactive prompts:

- `New password:`
- `Repeat new password:`

The command validates the same password policy as the web app, updates only an existing admin user, invalidates that admin's sessions, writes audit action `admin_password_reset_cli`, and prints no password or password hash.

Noninteractive mode also exists:

```bash
NEW_ADMIN_PASSWORD='<set-outside-shell-history>' docker compose --project-directory /opt/vpn-control-panel -f /opt/vpn-control-panel/deploy/docker-compose.yml exec backend python -m app.cli reset-admin-password --email <admin-email> --from-env
```

Interactive mode is preferred for operators because it avoids placing the new password in shell history.

## Production Observations

Pre-fix production checks with intentionally invalid credentials:

- `POST https://api.ulukman.top/api/auth/login`
- Status: `401`
- Content-Type: `application/json`
- Body shape: old deployed contract, `{"detail":"invalid_credentials"}`

Panel-origin check with intentionally invalid credentials:

- `POST https://panel.ulukman.top/api/auth/login`
- Status: `405`
- Content-Type: `text/html`

Malformed auth JSON against the deployed API:

- `POST https://api.ulukman.top/api/auth/login`
- Status: `422`
- Content-Type: `application/json`

These observations confirm the production browser error is caused by same-origin panel `/api/*` reaching frontend nginx instead of backend, plus the frontend blind JSON parsing.

## Validation

Frontend validation:

```bash
npm run build
```

Result: `PASS`

Frontend container and nginx validation:

```bash
docker build -t edgelink-frontend-auth-test apps/frontend && docker run --rm edgelink-frontend-auth-test nginx -t
```

Result: `PASS`

Backend targeted auth regression tests:

```bash
docker build -t edgelink-backend-auth-test apps/backend && docker run --rm -v "/home/musaev/UI-control-panel/apps/backend/tests:/app/tests:ro" -e PYTHONPATH="/app" -e DATABASE_URL="postgresql://test:test@127.0.0.1:5432/test" -e REDIS_URL="redis://127.0.0.1:6379/0" edgelink-backend-auth-test pytest tests/test_phase3e.py::test_password_reset_request_smtp_disabled_generic_ok tests/test_phase3e.py::test_login_invalid_credentials_json_contract tests/test_phase3e.py::test_login_success_json_contract_sets_cookie tests/test_phase3e.py::test_auth_malformed_json_uses_json_contract tests/test_phase3e.py::test_password_reset_confirm_error_contract -q
```

Result: `5 passed, 1 warning`

CLI reset command help:

```bash
docker run --rm -e DATABASE_URL="postgresql://test:test@127.0.0.1:5432/test" -e REDIS_URL="redis://127.0.0.1:6379/0" edgelink-backend-auth-test python -m app.cli reset-admin-password --help
```

Result: `PASS`; parser exposes `--email` and optional `--from-env`.

Public export dry-run and secret scan:

```bash
scripts/public-export.sh --dry-run
```

Result: `PASS`

- `secret_hits=0`
- `private_hits=0`
- `reconstruction_hits=0`
- `source_map_hits=0`
- `scan_status=passed`

Whitespace check:

```bash
git diff --check
```

Result: `PASS`

## Deployment Guidance

Production has not been changed by this implementation step. The production deploy marker remains `fbeb820` until a controlled web deploy is run.

Recommended deployment path:

- Take the normal server-side backup first.
- Deploy frontend and backend web-panel changes from this commit with Docker Compose rebuild/recreate.
- Verify `https://panel.ulukman.top/api/auth/login` returns `application/json` instead of `text/html`.
- Verify invalid login shows `Неверный логин или пароль`.
- Verify forgot-password shows either the SMTP email message or the clear admin-reset message.
- Verify `/health` and `/version` remain healthy.
- Do not run provider refresh, router apply, production router SSH, scheduled refresh, mass push, or Phase 5D as part of this web auth deploy.

If only the frontend is deployed before backend, the panel route and old backend error mapping should still fix the browser JSON parse failure and the Russian invalid-login message, but the new backend `{ok,error,message}` contract will not be live until backend deploy.

## Safety Result

- Production router touched: `no`
- Router apply queued: `no`
- Provider refresh/PATCH run: `no`
- Phase 5D started: `no`
- Secrets printed: `no`
- Passwords/hashes printed: `no`
- Auth disabled globally: `no`
- Hardcoded admin credentials added: `no`
